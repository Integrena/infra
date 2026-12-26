"""Contract tests for cluster-scoped L3 Add-Ons (addons/{security,autoscaling,backup,operations}/)."""

from __future__ import annotations

import pytest
import yaml
from _contract_helpers import ADDONS_DIR


def test_addons_catalog_defines_all_tiers_without_external_saas() -> None:
    raw = (ADDONS_DIR / "catalog.yaml").read_text(encoding="utf-8")
    doc: object = yaml.safe_load(raw)
    assert isinstance(doc, dict)
    assert doc["kind"] == "ConfigMap"
    catalog: object = yaml.safe_load(doc["data"]["catalog.yaml"])
    assert isinstance(catalog, dict)
    tiers = catalog["tiers"]
    assert isinstance(tiers, dict)
    for tier in ("t1-small", "t2-mid", "t3-large", "t4-mega"):
        assert tier in tiers
        assert tiers[tier]["flux"] is True
        assert "argocd" not in tiers[tier]
        assert tiers[tier]["externalSecretsOperator"] is True
        assert tiers[tier]["gatewayApi"] is True
        assert tiers[tier]["certManager"] is True
        assert tiers[tier]["kyverno"] is True
        assert tiers[tier]["observability"] is True
        assert tiers[tier]["headlamp"] is True
    assert doc["metadata"]["namespace"] == "flux-system"
    lowered = raw.lower()
    assert "robusta" not in lowered
    assert "holmesgpt" not in lowered


def test_addons_directory_has_full_parity_with_catalog() -> None:
    expected_values = (
        ADDONS_DIR / "security" / "cert-manager" / "values.yaml",
        ADDONS_DIR / "security" / "external-secrets" / "values.yaml",
        ADDONS_DIR / "security" / "kyverno" / "values.yaml",
        ADDONS_DIR / "security" / "trivy-operator" / "values.yaml",
        ADDONS_DIR / "networking" / "gateway-api" / "values.yaml",
        ADDONS_DIR / "autoscaling" / "keda" / "values.yaml",
        ADDONS_DIR / "backup" / "velero" / "values.yaml",
        ADDONS_DIR / "operations" / "headlamp" / "values.yaml",
    )
    for values_path in expected_values:
        assert values_path.is_file(), f"Missing hardened L3 add-on values: {values_path}"


def test_kyverno_cosign_policy_uses_offline_verification_in_audit_reference_mode() -> None:
    doc: object = yaml.safe_load(
        (ADDONS_DIR / "security" / "kyverno" / "verify-signed-images.yaml").read_text(encoding="utf-8")
    )
    assert isinstance(doc, dict)
    assert doc["apiVersion"] == "kyverno.io/v1"
    assert doc["kind"] == "ClusterPolicy"
    spec = doc["spec"]
    assert spec["validationFailureAction"] == "Audit"
    assert spec["failurePolicy"] == "Fail"

    rules = spec["rules"]
    assert len(rules) == 1
    verify_entry = rules[0]["verifyImages"][0]
    assert verify_entry["verifyDigest"] is True
    assert verify_entry["mutateDigest"] is True
    assert verify_entry["required"] is True
    keys_cfg = verify_entry["attestors"][0]["entries"][0]["keys"]
    assert keys_cfg["rekor"]["ignoreTlog"] is True
    assert keys_cfg["ctlog"]["ignoreSCT"] is True
    assert "rekor.sigstore.dev" not in yaml.safe_dump(doc)


def test_kyverno_restricted_pss_policy_hardens_all_container_types() -> None:
    doc: object = yaml.safe_load(
        (ADDONS_DIR / "security" / "kyverno" / "enforce-restricted-pss.yaml").read_text(encoding="utf-8")
    )
    assert isinstance(doc, dict)
    assert doc["kind"] == "ClusterPolicy"
    assert doc["spec"]["validationFailureAction"] == "Enforce"
    rules = {r["name"]: r for r in doc["spec"]["rules"]}

    latest_spec = rules["disallow-mutable-latest-tag"]["validate"]["pattern"]["spec"]
    for key in ("containers", "=(initContainers)", "=(ephemeralContainers)"):
        assert latest_spec[key][0]["image"] == "!*:latest"

    pod_sec = rules["require-pod-nonroot-seccomp"]["validate"]["pattern"]["spec"]["securityContext"]
    assert pod_sec["runAsNonRoot"] is True
    assert pod_sec["runAsUser"] == ">=10000"
    assert pod_sec["seccompProfile"]["type"] == "RuntimeDefault"

    ctr_spec = rules["require-container-hardening"]["validate"]["pattern"]["spec"]
    for key in ("containers", "=(initContainers)", "=(ephemeralContainers)"):
        ctr_sec = ctr_spec[key][0]["securityContext"]
        assert ctr_sec["allowPrivilegeEscalation"] is False
        assert ctr_sec["readOnlyRootFilesystem"] is True
        assert ctr_sec["capabilities"]["drop"] == ["ALL"]


def test_cert_manager_issuers_use_internal_pki_without_public_acme() -> None:
    raw = (ADDONS_DIR / "security" / "cert-manager" / "cluster-issuers.yaml").read_text(encoding="utf-8")
    docs = list(yaml.safe_load_all(raw))
    assert len(docs) == 3
    kinds_and_names = {(d["kind"], d["metadata"]["name"]) for d in docs if isinstance(d, dict)}
    assert ("ClusterIssuer", "integrena-openbao-pki") in kinds_and_names
    assert ("ClusterIssuer", "integrena-cell-private-ca") in kinds_and_names
    assert ("Certificate", "integrena-ops-cockpit-tls") in kinds_and_names
    assert "letsencrypt" not in raw.lower()
    for doc in docs:
        if isinstance(doc, dict) and doc.get("kind") == "ClusterIssuer":
            spec = doc.get("spec")
            assert isinstance(spec, dict)
            assert "acme" not in spec


@pytest.mark.parametrize(
    ("addon_relpath", "pod_sec_path", "ctr_sec_path"),
    [
        ("security/trivy-operator/values.yaml", ("podSecurityContext",), ("securityContext",)),
        ("backup/velero/values.yaml", ("podSecurityContext",), ("containerSecurityContext",)),
        ("autoscaling/keda/values.yaml", ("podSecurityContext", "operator"), ("securityContext", "operator")),
        ("operations/headlamp/values.yaml", ("podSecurityContext",), ("securityContext",)),
    ],
)
def test_l3_addon_helm_values_enforce_restricted_pss(
    addon_relpath: str,
    pod_sec_path: tuple[str, ...],
    ctr_sec_path: tuple[str, ...],
) -> None:
    doc: object = yaml.safe_load((ADDONS_DIR / addon_relpath).read_text(encoding="utf-8"))
    assert isinstance(doc, dict)

    pod_sec: object = doc
    for key in pod_sec_path:
        assert isinstance(pod_sec, dict)
        pod_sec = pod_sec[key]
    assert isinstance(pod_sec, dict)
    assert pod_sec["runAsNonRoot"] is True
    assert pod_sec["seccompProfile"]["type"] == "RuntimeDefault"

    ctr_sec: object = doc
    for key in ctr_sec_path:
        assert isinstance(ctr_sec, dict)
        ctr_sec = ctr_sec[key]
    assert isinstance(ctr_sec, dict)
    assert ctr_sec["allowPrivilegeEscalation"] is False
    assert ctr_sec["readOnlyRootFilesystem"] is True
    assert ctr_sec["capabilities"]["drop"] == ["ALL"]


def test_velero_schedule_excludes_pitr_stateful_engines() -> None:
    doc: object = yaml.safe_load(
        (ADDONS_DIR / "backup" / "velero" / "schedule-cell-dr.yaml").read_text(encoding="utf-8")
    )
    assert isinstance(doc, dict)
    assert doc["apiVersion"] == "velero.io/v1"
    assert doc["kind"] == "Schedule"
    exprs = doc["spec"]["template"]["labelSelector"]["matchExpressions"]
    assert any(
        e["key"] == "integrena.io/dr-engine"
        and e["operator"] == "NotIn"
        and "postgresql-pitr" in e["values"]
        and "kafka-replicated" in e["values"]
        for e in exprs
    )
    included_ns = doc["spec"]["template"]["includedNamespaces"]
    assert "flux-system" in included_ns
    assert "argocd" not in included_ns


def test_headlamp_addon_enforces_oidc_rbac_passthrough_without_cluster_admin() -> None:
    doc: object = yaml.safe_load((ADDONS_DIR / "operations" / "headlamp" / "values.yaml").read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    assert doc["replicaCount"] >= 2
    assert doc["clusterRoleBinding"]["create"] is False
    assert doc["serviceAccount"]["automountServiceAccountToken"] is False
    assert doc["ingress"]["enabled"] is False
    assert doc["podSecurityContext"]["runAsUser"] >= 10000
    assert doc["config"]["pluginsDir"] == "/headlamp/plugins"
    init_containers = doc["initContainers"]
    assert isinstance(init_containers, list) and len(init_containers) == 1
    assert "headlamp-flux-plugin" in init_containers[0]["image"]
    assert init_containers[0]["securityContext"]["readOnlyRootFilesystem"] is True
    oidc = doc["config"]["oidc"]
    assert oidc["secret"]["create"] is False
    assert oidc["externalSecret"]["enabled"] is True
    assert oidc["externalSecret"]["name"] == "headlamp-oidc-credentials"
    assert "ephemeral-storage" in doc["resources"]["limits"]
