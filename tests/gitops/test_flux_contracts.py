"""Flux CD v2 controller hardening, RBAC, Cosign, Kustomize, and zero-legacy-Argo contract tests."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import jsonschema
import yaml
from _contract_helpers import ADDONS_DIR, CHART_DIR, FLUX_DIR, OBS_CHART_DIR, REPO_ROOT, deep_merge


def _load_yaml_docs(path: Path) -> list[dict[str, object]]:
    docs = [doc for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")) if isinstance(doc, dict)]
    assert docs, f"Expected at least one YAML document in {path}"
    return docs


def test_zero_argocd_references_in_gitops_stack() -> None:
    assert not (REPO_ROOT / "gitops" / "argocd").exists(), (
        "Legacy gitops/argocd directory must be removed (zero dual stack)"
    )
    forbidden_tokens = ("argocd.argoproj.io/", "useArgoPreSyncHook", "useArgoPostSyncHook", "gitops/argocd")
    for root in (CHART_DIR, OBS_CHART_DIR, ADDONS_DIR, FLUX_DIR):
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix not in {".yaml", ".yml", ".json", ".tpl", ".md"}:
                continue
            content = path.read_text(encoding="utf-8")
            for token in forbidden_tokens:
                assert token not in content, f"Forbidden legacy Argo token '{token}' found in {path}"


def test_prod_oci_sources_require_offline_cosign_verification() -> None:
    prod_oci_files = [
        FLUX_DIR / "clusters" / "cell-template" / "kustomizations-dag.yaml",
        FLUX_DIR / "infrastructure" / "sources-addons.yaml",
        FLUX_DIR / "data-services" / "operators" / "sources-data.yaml",
        FLUX_DIR / "observability" / "oci-repository.yaml",
        FLUX_DIR / "apps" / "integrena-cell" / "base" / "oci-repository-cell.yaml",
        FLUX_DIR / "apps" / "integrena-cell" / "overlays" / "prod" / "patch-oci-repository.yaml",
    ]
    for path in prod_oci_files:
        for doc in _load_yaml_docs(path):
            if doc.get("kind") != "OCIRepository":
                continue
            assert doc["apiVersion"] == "source.toolkit.fluxcd.io/v1beta2", (
                f"OCIRepository in {path} must use v1beta2 matching flux2:2.15.0 CRDs"
            )
            spec = doc["spec"]
            assert isinstance(spec, dict)
            verify = spec.get("verify")
            assert isinstance(verify, dict), f"OCIRepository in {path} must define offline Cosign verify"
            assert verify["provider"] == "cosign"
            secret_ref = verify.get("secretRef")
            assert isinstance(secret_ref, dict) and secret_ref.get("name") == "integrena-cosign-pub"
            assert "matchOIDCIdentity" not in verify, f"Offline Cosign in {path} must omit keyless matchOIDCIdentity"

            ref = spec.get("ref")
            assert isinstance(ref, dict)
            assert "semver" not in ref, f"Prod/base OCIRepository in {path} must not float ref.semver"
            if path != FLUX_DIR / "apps" / "integrena-cell" / "base" / "oci-repository-cell.yaml":
                digest = ref.get("digest")
                assert isinstance(digest, str) and digest.startswith("sha256:"), (
                    f"Prod OCIRepository in {path} must pin immutable ref.digest"
                )


def test_helm_chart_oci_repositories_define_layer_selector() -> None:
    source_files = (
        FLUX_DIR / "infrastructure" / "sources-addons.yaml",
        FLUX_DIR / "data-services" / "operators" / "sources-data.yaml",
        FLUX_DIR / "observability" / "oci-repository.yaml",
        FLUX_DIR / "apps" / "integrena-cell" / "base" / "oci-repository-cell.yaml",
    )
    for path in source_files:
        for doc in _load_yaml_docs(path):
            if doc.get("kind") != "OCIRepository":
                continue
            spec = doc["spec"]
            assert isinstance(spec, dict)
            layer_selector = spec.get("layerSelector")
            assert isinstance(layer_selector, dict), f"Helm chart OCIRepository in {path} must define layerSelector"
            assert layer_selector["mediaType"] == "application/vnd.cncf.helm.chart.content.v1.tar+gzip"
            assert layer_selector["operation"] == "copy"


def test_flux_install_values_enforce_multitenancy_lockdown() -> None:
    install_vals = yaml.safe_load((FLUX_DIR / "install" / "flux-instance-values.yaml").read_text(encoding="utf-8"))
    assert isinstance(install_vals, dict)
    assert install_vals["multitenancy"]["enabled"] is True
    assert install_vals["multitenancy"]["defaultServiceAccount"] == "flux-restricted-noop"
    assert install_vals["multitenancy"]["privileged"] is False
    assert install_vals["policies"]["create"] is False
    for ctrl in ("sourceController", "kustomizeController", "helmController", "notificationController"):
        assert install_vals[ctrl]["create"] is True
        assert "--concurrent=4" in install_vals[ctrl]["container"]["additionalArgs"]
        res = install_vals[ctrl]["resources"]
        assert "requests" in res and "limits" in res
        assert "ephemeral-storage" in res["limits"]


def test_flux_reconcilers_enforce_scoped_sa_no_cross_ns_deps_crd_skip() -> None:
    for path in sorted(FLUX_DIR.rglob("*.yaml")):
        for doc in _load_yaml_docs(path):
            kind = doc.get("kind")
            if kind not in {"Kustomization", "HelmRelease"}:
                continue
            if str(doc.get("apiVersion", "")).startswith("kustomize.config.k8s.io"):
                continue
            if path.name.startswith("patch-"):
                continue
            spec = doc["spec"]
            assert isinstance(spec, dict)
            sa = spec.get("serviceAccountName")
            assert isinstance(sa, str) and sa and sa != "default", (
                f"{kind} in {path} must declare scoped serviceAccountName"
            )
            for dep in spec.get("dependsOn") or []:
                assert isinstance(dep, dict)
                assert "namespace" not in dep, (
                    f"{kind} in {path} must not use cross-namespace dependsOn under --no-cross-namespace-refs=true"
                )
            meta = doc.get("metadata")
            labels = meta.get("labels", {}) if isinstance(meta, dict) else {}
            if kind == "HelmRelease" and (
                labels.get("integrena.io/lifecycle-layer") == "L5-cell" or path.name == "helmrelease-observability.yaml"
            ):
                assert spec["install"]["crds"] == "Skip"
                assert spec["upgrade"]["crds"] == "Skip"


def test_flux_rbac_isolates_secrets_to_scoped_namespaces() -> None:
    rbac_docs = _load_yaml_docs(FLUX_DIR / "install" / "rbac-reconcilers.yaml")
    for doc in rbac_docs:
        if doc.get("kind") == "ClusterRoleBinding":
            for subj in doc.get("subjects") or []:
                assert isinstance(subj, dict)
                assert subj.get("name") != "flux-cell-reconciler", (
                    "L5 flux-cell-reconciler must never have ClusterRoleBinding"
                )
        if doc.get("kind") in {"ClusterRole", "Role"}:
            for rule in doc.get("rules") or []:
                assert isinstance(rule, dict)
                verbs = set(rule.get("verbs") or [])
                assert not (verbs & {"escalate", "bind"}), (
                    f"{doc['kind']} {doc['metadata']['name']} must never grant privilege-escalation verbs {verbs & {'escalate', 'bind'}}"
                )
        if doc.get("kind") == "ClusterRole":
            for rule in doc.get("rules") or []:
                assert isinstance(rule, dict)
                assert "secrets" not in (rule.get("resources") or []), (
                    f"ClusterRole {doc['metadata']['name']} must never grant cluster-wide secrets access"
                )

    storage_roles = [
        doc
        for doc in rbac_docs
        if doc.get("kind") == "Role"
        and doc.get("metadata", {}).get("name") == "flux-helm-storage-reconcilers"
        and doc.get("metadata", {}).get("namespace") == "flux-system"
    ]
    assert len(storage_roles) == 1
    assert "secrets" in storage_roles[0]["rules"][0]["resources"]


def test_flux_openshift_scc_patch_clears_fsgroup() -> None:
    openshift_docs = _load_yaml_docs(FLUX_DIR / "install" / "flux-openshift-scc-patch.yaml")
    patched_names = {
        doc["metadata"]["name"]
        for doc in openshift_docs
        if doc.get("kind") == "Deployment" and isinstance(doc.get("metadata"), dict)
    }
    assert patched_names == {"source-controller", "kustomize-controller"}
    for doc in openshift_docs:
        assert doc["spec"]["template"]["spec"]["securityContext"]["fsGroup"] is None


def test_flux_system_network_policy_enforces_default_deny() -> None:
    netpol_raw = (FLUX_DIR / "install" / "network-policy-flux-system.yaml").read_text(encoding="utf-8")
    assert "flux-default-deny-all" in netpol_raw
    assert "notification-controller" in netpol_raw
    assert "port: 9090" in netpol_raw
    assert "port: 8080" in netpol_raw


def test_prod_overlay_forbids_image_automation_controllers() -> None:
    install_vals = yaml.safe_load((FLUX_DIR / "install" / "flux-instance-values.yaml").read_text(encoding="utf-8"))
    assert isinstance(install_vals, dict)
    assert install_vals["imageReflectionController"]["create"] is False
    assert install_vals["imageAutomationController"]["create"] is False

    prod_dir = FLUX_DIR / "apps" / "integrena-cell" / "overlays" / "prod"
    for path in sorted(prod_dir.rglob("*.yaml")):
        raw = path.read_text(encoding="utf-8")
        assert "ImageRepository" not in raw
        assert "ImagePolicy" not in raw
        assert "ImageUpdateAutomation" not in raw


def test_cell_helmrelease_enforces_rollback_smoke_test_hpa_ignores() -> None:
    hr = _load_yaml_docs(FLUX_DIR / "apps" / "integrena-cell" / "base" / "helmrelease-cell.yaml")[0]
    assert hr["kind"] == "HelmRelease"
    spec = hr["spec"]
    assert isinstance(spec, dict)
    assert spec["upgrade"]["cleanupOnFail"] is True
    assert spec["upgrade"]["remediation"]["strategy"] == "rollback"
    assert spec["upgrade"]["remediation"]["remediateLastFailure"] is True
    assert spec["test"]["enable"] is True
    assert spec["test"]["ignoreFailures"] is False

    ignores = spec["driftDetection"]["ignore"]
    assert isinstance(ignores, list) and len(ignores) >= 1
    assert "/spec/replicas" in ignores[0]["paths"]
    target_name = str(ignores[0]["target"]["name"])
    for workload in ("api", "stream-worker", "critical-worker"):
        assert workload in target_name

    smoke_test = CHART_DIR / "templates" / "tests" / "api-readyz-test.yaml"
    assert smoke_test.is_file(), "HelmRelease test.enable=true requires templates/tests/api-readyz-test.yaml"
    smoke_raw = smoke_test.read_text(encoding="utf-8")
    assert '"helm.sh/hook": test' in smoke_raw
    assert "/readyz" in smoke_raw


def test_flux_kustomize_resolves_all_helmrelease_values_from() -> None:
    addon_pairs = (
        ("cert-manager.yaml", ADDONS_DIR / "security" / "cert-manager" / "values.yaml"),
        ("external-secrets.yaml", ADDONS_DIR / "security" / "external-secrets" / "values.yaml"),
        ("kyverno.yaml", ADDONS_DIR / "security" / "kyverno" / "values.yaml"),
        ("gateway-api.yaml", ADDONS_DIR / "networking" / "gateway-api" / "values.yaml"),
        ("headlamp.yaml", ADDONS_DIR / "operations" / "headlamp" / "values.yaml"),
        ("velero.yaml", ADDONS_DIR / "backup" / "velero" / "values.yaml"),
    )
    for staged_name, canonical_path in addon_pairs:
        staged = FLUX_DIR / "infrastructure" / "values" / staged_name
        assert staged.read_text(encoding="utf-8") == canonical_path.read_text(encoding="utf-8"), (
            f"{staged} drifted from canonical {canonical_path}"
        )

    kubectl = shutil.which("kubectl")
    if not kubectl:
        return
    kustomize_targets = (
        FLUX_DIR / "infrastructure",
        FLUX_DIR / "observability",
        FLUX_DIR / "apps" / "integrena-cell" / "overlays" / "dev",
        FLUX_DIR / "apps" / "integrena-cell" / "overlays" / "qa",
        FLUX_DIR / "apps" / "integrena-cell" / "overlays" / "prod",
    )
    for target in kustomize_targets:
        rendered = subprocess.check_output([kubectl, "kustomize", str(target)], text=True)
        docs = [d for d in yaml.safe_load_all(rendered) if isinstance(d, dict)]
        cm_names = {d["metadata"]["name"] for d in docs if d.get("kind") == "ConfigMap"}
        for doc in docs:
            if doc.get("kind") != "HelmRelease":
                continue
            for vf in doc["spec"].get("valuesFrom") or []:
                if vf.get("kind") == "ConfigMap":
                    assert vf["name"] in cm_names, (
                        f"HelmRelease {doc['metadata']['name']} in {target} references unresolved ConfigMap "
                        f"'{vf['name']}' (generated: {sorted(cm_names)})"
                    )


def test_flux_overlay_values_conform_to_chart_schemas() -> None:
    cell_schema = json.loads((CHART_DIR / "values.schema.json").read_text(encoding="utf-8"))
    cell_defaults = yaml.safe_load((CHART_DIR / "values.yaml").read_text(encoding="utf-8"))
    for env in ("dev", "qa", "prod"):
        overlay_dir = FLUX_DIR / "apps" / "integrena-cell" / "overlays" / env
        merged = cell_defaults
        for fname in ("values-profile.yaml", "values-base.yaml", "values-env.yaml"):
            merged = deep_merge(merged, yaml.safe_load((overlay_dir / fname).read_text(encoding="utf-8")))
        jsonschema.validate(instance=merged, schema=cell_schema)

    obs_schema = json.loads((OBS_CHART_DIR / "values.schema.json").read_text(encoding="utf-8"))
    obs_defaults = yaml.safe_load((OBS_CHART_DIR / "values.yaml").read_text(encoding="utf-8"))
    obs_override = yaml.safe_load((FLUX_DIR / "observability" / "values.yaml").read_text(encoding="utf-8"))
    merged_obs = deep_merge(obs_defaults, obs_override)
    jsonschema.validate(instance=merged_obs, schema=obs_schema)
    assert merged_obs["otelCollector"]["enableFluxMetrics"] is True
    assert merged_obs["kubeStateMetrics"]["enableFluxCustomResourceMetrics"] is True
