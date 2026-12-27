"""Contract tests for the strictly non-production local-dev GridTwin Kubernetes overlay."""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCAL_GRIDTWIN_DIR = REPO_ROOT / "gitops" / "local-dev" / "gridtwin"


def _as_dict(value: object, context: str) -> dict[str, object]:
    assert isinstance(value, dict), f"Expected mapping for {context}"
    return {str(k): v for k, v in value.items()}


def _as_list(value: object, context: str) -> list[object]:
    assert isinstance(value, list), f"Expected list for {context}"
    return list(value)


def _load_yaml(path: Path) -> dict[str, object]:
    return _as_dict(yaml.safe_load(path.read_text(encoding="utf-8")), str(path))


def _load_gridtwin_pod_and_container() -> tuple[dict[str, object], dict[str, object]]:
    dep = _load_yaml(LOCAL_GRIDTWIN_DIR / "deployment.yaml")
    assert dep["kind"] == "Deployment"
    metadata = _as_dict(dep["metadata"], "deployment.metadata")
    assert metadata["namespace"] == "integrena-platform"
    spec = _as_dict(dep["spec"], "deployment.spec")
    template = _as_dict(spec["template"], "deployment.spec.template")
    pod_spec = _as_dict(template["spec"], "deployment.spec.template.spec")
    containers = _as_list(pod_spec["containers"], "pod.containers")
    return pod_spec, _as_dict(containers[0], "pod.containers[0]")


def test_local_gridtwin_kustomization_lists_expected_resources() -> None:
    kustomization = _load_yaml(LOCAL_GRIDTWIN_DIR / "kustomization.yaml")
    assert kustomization["kind"] == "Kustomization"
    resources = _as_list(kustomization["resources"], "kustomization.resources")
    assert set(resources) == {
        "deployment.yaml",
        "service.yaml",
        "networkpolicy-local-egress.yaml",
    }


def test_local_gridtwin_deployment_enforces_restricted_pss() -> None:
    pod_spec, container = _load_gridtwin_pod_and_container()
    assert pod_spec["automountServiceAccountToken"] is False
    pod_sec = _as_dict(pod_spec["securityContext"], "pod.securityContext")
    assert pod_sec["runAsNonRoot"] is True
    assert pod_sec["runAsUser"] == 10001
    seccomp = _as_dict(pod_sec["seccompProfile"], "pod.securityContext.seccompProfile")
    assert seccomp["type"] == "RuntimeDefault"

    c_sec = _as_dict(container["securityContext"], "container.securityContext")
    assert c_sec["allowPrivilegeEscalation"] is False
    assert c_sec["readOnlyRootFilesystem"] is True
    caps = _as_dict(c_sec["capabilities"], "container.securityContext.capabilities")
    assert "ALL" in _as_list(caps["drop"], "container.capabilities.drop")


def test_local_gridtwin_deployment_enforces_non_prod_env() -> None:
    _, container = _load_gridtwin_pod_and_container()
    env_items = [_as_dict(item, "container.env[]") for item in _as_list(container["env"], "container.env")]
    env_map = {str(item["name"]): str(item["value"]) for item in env_items}
    assert env_map["GRIDTWIN_ENV"] == "local"
    assert env_map["GRIDTWIN_SCALE"] in {"MINI", "STANDARD", "HIGH_VOLUME"}
    assert env_map["GRIDTWIN_OBJECT_STORE_ACCESS_KEY_FILE"].startswith("/run/secrets/")
    assert env_map["GRIDTWIN_OBJECT_STORE_SECRET_KEY_FILE"].startswith("/run/secrets/")
    assert "GRIDTWIN_OBJECT_STORE_ACCESS_KEY" not in env_map
    assert "GRIDTWIN_OBJECT_STORE_SECRET_KEY" not in env_map


def test_local_gridtwin_network_policy_is_strictly_scoped_to_port_9100() -> None:
    netpol = _load_yaml(LOCAL_GRIDTWIN_DIR / "networkpolicy-local-egress.yaml")
    assert netpol["kind"] == "NetworkPolicy"
    assert _as_dict(netpol["metadata"], "netpol.metadata")["namespace"] == "integrena-cell"
    spec = _as_dict(netpol["spec"], "netpol.spec")
    assert spec["policyTypes"] == ["Egress"]

    egress_rules = _as_list(spec["egress"], "netpol.spec.egress")
    assert len(egress_rules) == 1
    rule = _as_dict(egress_rules[0], "netpol.spec.egress[0]")
    assert rule["ports"] == [{"protocol": "TCP", "port": 9100}]
    peer = _as_dict(_as_list(rule["to"], "egress.to")[0], "egress.to[0]")
    ns_labels = _as_dict(_as_dict(peer["namespaceSelector"], "nsSelector")["matchLabels"], "nsSelector.matchLabels")
    pod_labels = _as_dict(_as_dict(peer["podSelector"], "podSelector")["matchLabels"], "podSelector.matchLabels")
    assert ns_labels["kubernetes.io/metadata.name"] == "integrena-platform"
    assert pod_labels["app"] == "gridtwin"


def test_local_gridtwin_never_leaks_into_production_charts_or_flux_overlays() -> None:
    for prod_root in (REPO_ROOT / "charts" / "integrena-cell", REPO_ROOT / "gitops" / "flux"):
        for path in prod_root.rglob("*"):
            if not path.is_file() or path.suffix not in {".yaml", ".yml", ".tpl", ".json"}:
                continue
            text = path.read_text(encoding="utf-8")
            assert "gridtwin" not in text.lower(), (
                f"Non-production GridTwin reference leaked into production path: {path.relative_to(REPO_ROOT)}"
            )


def test_local_gridtwin_service_is_clusterip_only() -> None:
    svc = _load_yaml(LOCAL_GRIDTWIN_DIR / "service.yaml")
    assert svc["kind"] == "Service"
    assert _as_dict(svc["metadata"], "svc.metadata")["namespace"] == "integrena-platform"
    spec = _as_dict(svc["spec"], "svc.spec")
    assert spec["type"] == "ClusterIP"
    first_port = _as_dict(_as_list(spec["ports"], "svc.ports")[0], "svc.ports[0]")
    assert first_port["port"] == 9100


def test_justfile_guards_local_gridtwin_recipes_to_kind_context() -> None:
    justfile = (REPO_ROOT / "Justfile").read_text(encoding="utf-8")
    assert "local-gridtwin-up:" in justfile
    assert "local-gridtwin-down:" in justfile
    assert 'test "$(kubectl config current-context)" = "kind-integrena-local"' in justfile
    assert "--server-side --force-conflicts" in justfile
    assert "delete secret gridtwin-object-store-credentials --ignore-not-found=true" in justfile


def test_ci_infra_validates_local_gridtwin_manifests_with_kubeconform() -> None:
    ci_workflow = (REPO_ROOT / ".github" / "workflows" / "ci-infra.yml").read_text(encoding="utf-8")
    for rel in (
        "gitops/local-dev/gridtwin/deployment.yaml",
        "gitops/local-dev/gridtwin/service.yaml",
        "gitops/local-dev/gridtwin/networkpolicy-local-egress.yaml",
    ):
        assert rel in ci_workflow, f"ci-infra.yml missing kubeconform validation for {rel}"
