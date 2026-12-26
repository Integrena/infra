"""Flux CD v2 Pure-Kubernetes L2 data-services contract tests (prune: false & hardened CRs)."""

from __future__ import annotations

from pathlib import Path

import yaml
from _contract_helpers import FLUX_DIR


def _load_yaml_docs(path: Path) -> list[dict[str, object]]:
    docs = [doc for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")) if isinstance(doc, dict)]
    assert docs, f"Expected at least one YAML document in {path}"
    return docs


def test_flux_data_services_kustomizations_enforce_prune_false() -> None:
    dag_docs = _load_yaml_docs(FLUX_DIR / "clusters" / "cell-template" / "kustomizations-dag.yaml")
    data_kustomizations = {
        doc["metadata"]["name"]: doc
        for doc in dag_docs
        if doc.get("kind") == "Kustomization"
        and isinstance(doc.get("metadata"), dict)
        and doc["metadata"].get("name") in {"cell-data-operators", "cell-data-clusters"}
    }
    assert set(data_kustomizations) == {"cell-data-operators", "cell-data-clusters"}
    for name, ks in data_kustomizations.items():
        spec = ks["spec"]
        assert isinstance(spec, dict)
        assert spec["prune"] is False, f"{name} MUST set prune: false to protect stateful databases from Git deletion"
        assert spec["serviceAccountName"] == "flux-data-reconciler"


def test_flux_data_services_expose_four_independent_switches() -> None:
    clusters_dir = FLUX_DIR / "data-services" / "clusters"
    for switch in ("openbao", "postgres", "kafka", "object-store"):
        assert (clusters_dir / switch / "kustomization.yaml").is_file(), f"Missing modular data switch: {switch}"


def test_flux_data_services_postgres_pooler_enforces_restricted_pss() -> None:
    postgres_dir = FLUX_DIR / "data-services" / "clusters" / "postgres"
    assert "name: integrena-pg" in (postgres_dir / "postgres-cluster.yaml").read_text(encoding="utf-8")
    pooler_doc = _load_yaml_docs(postgres_dir / "postgres-pooler.yaml")[0]
    assert pooler_doc["kind"] == "Pooler"
    assert pooler_doc["metadata"]["name"] == "integrena-pg-pooler-rw"
    assert pooler_doc["spec"]["cluster"]["name"] == "integrena-pg"
    assert pooler_doc["spec"]["instances"] >= 2
    assert pooler_doc["spec"]["pgbouncer"]["poolMode"] == "transaction"
    pooler_pod_spec = pooler_doc["spec"]["template"]["spec"]
    assert pooler_pod_spec["automountServiceAccountToken"] is False
    assert pooler_pod_spec["securityContext"]["runAsNonRoot"] is True
    pooler_ctr = pooler_pod_spec["containers"][0]
    assert pooler_ctr["securityContext"]["allowPrivilegeEscalation"] is False
    assert pooler_ctr["securityContext"]["readOnlyRootFilesystem"] is True
    assert pooler_ctr["securityContext"]["capabilities"]["drop"] == ["ALL"]
    assert "ephemeral-storage" in pooler_ctr["resources"]["limits"]


def test_flux_data_services_kafka_minio_openbao_crs_match_contracts() -> None:
    clusters_dir = FLUX_DIR / "data-services" / "clusters"
    assert "name: integrena-kafka" in (clusters_dir / "kafka" / "kafka-cluster.yaml").read_text(encoding="utf-8")
    assert "integrena-worm-data" in (clusters_dir / "object-store" / "minio-tenant.yaml").read_text(encoding="utf-8")
    css_raw = (clusters_dir / "openbao" / "cluster-secret-store.yaml").read_text(encoding="utf-8")
    assert "name: cell-secret-store" in css_raw
    assert "namespace: external-secrets" in css_raw
