"""Argo CD pull-only GitOps hardening contract tests."""

from __future__ import annotations

import pytest
import yaml
from _contract_helpers import ARGOCD_DIR


@pytest.mark.parametrize(
    "filename",
    [
        "appproject-cell.yaml",
        "application-cell.yaml",
        "applicationset-multi-env.yaml",
        "appproject-addons.yaml",
        "applicationset-addons.yaml",
    ],
)
def test_argocd_manifests_target_local_cluster_only(filename: str) -> None:
    raw = (ARGOCD_DIR / filename).read_text(encoding="utf-8")
    doc: object = yaml.safe_load(raw)
    assert isinstance(doc, dict)
    assert doc["apiVersion"] == "argoproj.io/v1alpha1"
    assert "https://kubernetes.default.svc" in raw


def test_argocd_application_scopes_replica_ignore_to_autoscaled_workers() -> None:
    app_raw = (ARGOCD_DIR / "application-cell.yaml").read_text(encoding="utf-8")
    appset_raw = (ARGOCD_DIR / "applicationset-multi-env.yaml").read_text(encoding="utf-8")
    for workload_name in ("api", "stream-worker", "critical-worker"):
        assert f"name: integrena-cell-{workload_name}" in app_raw
        assert f'name: "integrena-cell-{{{{.env}}}}-{workload_name}"' in appset_raw


def test_argocd_values_enforce_restricted_pss() -> None:
    argocd_values: object = yaml.safe_load((ARGOCD_DIR / "argocd-values.yaml").read_text(encoding="utf-8"))
    assert isinstance(argocd_values, dict)
    for component in ("server", "repoServer", "controller", "applicationSet", "redis", "notifications"):
        sec_ctx = argocd_values[component]["containerSecurityContext"]
        assert sec_ctx["allowPrivilegeEscalation"] is False
        assert sec_ctx["readOnlyRootFilesystem"] is True
        assert sec_ctx["capabilities"]["drop"] == ["ALL"]
    assert argocd_values["server"]["service"]["type"] == "ClusterIP"


def test_argocd_rbac_forbids_wildcard_application_delete() -> None:
    argocd_values: object = yaml.safe_load((ARGOCD_DIR / "argocd-values.yaml").read_text(encoding="utf-8"))
    assert isinstance(argocd_values, dict)
    configs = argocd_values["configs"]
    assert configs["cm"]["admin.enabled"] == "false"
    assert configs["cm"]["exec.enabled"] == "false"
    assert "applications, *," not in configs["rbac"]["policy.csv"]
    assert "role:cell-readonly" in configs["rbac"]["policy.csv"]
    assert "utility-readonly" not in configs["rbac"]["policy.csv"]


def test_argocd_appproject_allows_neutral_cell_repos() -> None:
    project_raw = (ARGOCD_DIR / "appproject-cell.yaml").read_text(encoding="utf-8")
    assert "https://github.com/Integrena/cell-*.git" in project_raw
    assert "utility-*.git" not in project_raw
    assert "cell-readonly" in project_raw
    assert "utility-readonly" not in project_raw
