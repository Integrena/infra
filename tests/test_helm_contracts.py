"""Helm chart values schema, runtime contract, NetworkPolicy, and observability tests."""

from __future__ import annotations

import json

import jsonschema
import pytest
import yaml
from _contract_helpers import CHART_DIR, PROFILES_DIR, deep_merge, load_base_values, load_schema


@pytest.mark.parametrize("profile_name", ["dev-values.yaml", "prod-values.yaml", "onprem-values.yaml"])
def test_helm_values_profiles_conform_to_strict_json_schema(profile_name: str) -> None:
    schema = load_schema()
    base = load_base_values()
    override: object = yaml.safe_load((CHART_DIR / "ci" / profile_name).read_text(encoding="utf-8"))
    assert isinstance(override, dict)
    jsonschema.validate(instance=deep_merge(base, override), schema=schema)


@pytest.mark.parametrize("tier_file", ["t1-small.yaml", "t2-mid.yaml", "t3-large.yaml", "t4-mega.yaml"])
def test_tshirt_sizing_profiles_conform_to_schema_pdb_bounds(tier_file: str) -> None:
    schema = load_schema()
    base = load_base_values()
    override: object = yaml.safe_load((PROFILES_DIR / tier_file).read_text(encoding="utf-8"))
    assert isinstance(override, dict)
    merged = deep_merge(base, override)
    jsonschema.validate(instance=merged, schema=schema)
    assert merged["gateway"]["enabled"] is True
    assert merged["ingress"]["enabled"] is False
    api_cfg = merged["api"]
    assert api_cfg["autoscalingEnabled"] is True
    assert api_cfg["minReplicas"] <= api_cfg["maxReplicas"]
    assert api_cfg["minAvailable"] < api_cfg["minReplicas"]
    for pool in ("stream", "critical", "default", "batch"):
        cfg = merged["workers"][pool]
        keda_enabled = isinstance(cfg.get("keda"), dict) and cfg["keda"].get("enabled") is True
        if cfg.get("autoscalingEnabled") is True or keda_enabled:
            assert cfg["minReplicas"] <= cfg["maxReplicas"]
            assert cfg["minAvailable"] < cfg["minReplicas"]
        else:
            assert cfg["minAvailable"] < cfg["replicaCount"]


def test_helm_schema_rejects_simultaneous_gateway_ingress() -> None:
    schema = load_schema()
    base = load_base_values()
    merged = deep_merge(base, {"gateway": {"enabled": True}, "ingress": {"enabled": True}})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=merged, schema=schema)


def test_helm_schema_requires_gateway_parent_refs_when_enabled() -> None:
    schema = load_schema()
    base = load_base_values()
    merged = deep_merge(base, {"gateway": {"enabled": True, "parentRefs": [], "hostnames": []}})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=merged, schema=schema)


def test_httproute_ingress_templates_enforce_symmetric_mutual_exclusion() -> None:
    httproute_tpl = (CHART_DIR / "templates" / "httproute.yaml").read_text(encoding="utf-8")
    ingress_tpl = (CHART_DIR / "templates" / "ingress.yaml").read_text(encoding="utf-8")
    api_tpl = (CHART_DIR / "templates" / "api-deployment.yaml").read_text(encoding="utf-8")
    assert "apiVersion: gateway.networking.k8s.io/v1" in httproute_tpl
    assert "kind: HTTPRoute" in httproute_tpl
    assert "mutually exclusive" in httproute_tpl
    assert "mutually exclusive" in ingress_tpl
    assert "kind: HorizontalPodAutoscaler" in api_tpl
    assert "autoscaling/v2" in api_tpl


@pytest.mark.parametrize(
    ("override",),
    [
        ({"security": {"runAsNonRoot": False}},),
        ({"security": {"runAsUser": 500}},),
        ({"api": {"image": {"tag": "latest"}}},),
        ({"api": {"image": {"digest": "sha256:not-hex"}}},),
        ({"global": {"enabledModules": "../escape"}},),
        ({"global": {"enabledModules": "energy,,foo"}},),
    ],
    ids=[
        "root-user",
        "low-uid",
        "mutable-latest-tag",
        "invalid-sha256-digest",
        "invalid-module-path-traversal",
        "invalid-module-empty-csv-entry",
    ],
)
def test_helm_schema_rejects_insecure_override(override: dict[str, object]) -> None:
    schema = load_schema()
    base = load_base_values()
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=deep_merge(base, override), schema=schema)


@pytest.mark.parametrize(
    "override",
    [
        {"workers": {"stormOutage": {"enabled": True}}},
        {"workers": {"amiBulk": {"enabled": True}}},
        {"workers": {"commandErp": {"enabled": True}}},
        {"workers": {"hesVendors": []}},
        {"security": {"commandErpExternalCidrs": ["10.0.0.0/8"]}},
        {"security": {"omsExternalCidrs": ["10.0.0.0/8"]}},
        {"endpoints": {"kafkaOutageTopic": "energy.outages.realtime"}},
        {"endpoints": {"kafkaConsumerGroup": "legacy-group"}},
        {"externalSecrets": {"hesMtlsSecretName": "legacy-secret"}},
        {"externalSecrets": {"remoteKeys": {"hesMtlsCert": "legacy/key"}}},
        {"workers": {"stream": {"args": ["worker", "stream"]}}},
        {"workers": {"stream": {"keda": {"authenticationRef": {"extra": "bad"}}}}},
    ],
    ids=[
        "stormOutage",
        "amiBulk",
        "commandErp",
        "hesVendors",
        "commandErpExternalCidrs",
        "omsExternalCidrs",
        "kafkaOutageTopic",
        "kafkaConsumerGroup",
        "hesMtlsSecretName",
        "remoteKeys-hesMtlsCert",
        "stream-duplicate-args",
        "keda-authRef-extra",
    ],
)
def test_helm_schema_rejects_legacy_or_unknown_keys(override: dict[str, object]) -> None:
    schema = load_schema()
    base = load_base_values()
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=deep_merge(base, override), schema=schema)


def test_helm_schema_rejects_keda_without_required_kafka_metadata() -> None:
    schema = load_schema()
    base = load_base_values()
    merged = deep_merge(base, {"workers": {"stream": {"keda": {"enabled": True}}}})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=merged, schema=schema)


@pytest.mark.parametrize("override_key", ["topic", "consumerGroup", "connection"])
def test_helm_schema_requires_stream_trigger_for_filter_overrides(override_key: str) -> None:
    schema = load_schema()
    base = load_base_values()
    merged = deep_merge(base, {"workers": {"stream": {override_key: "custom-value"}}})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=merged, schema=schema)


def test_helm_schema_rejects_egress_duplicate_args_override() -> None:
    schema = load_schema()
    base = load_base_values()
    entry = {
        "slug": "itron",
        "replicaCount": 1,
        "args": ["worker", "temporal", "--egress", "other"],
        "resources": {"requests": {"cpu": "250m", "memory": "512Mi"}, "limits": {"cpu": "500m", "memory": "1Gi"}},
    }
    merged = deep_merge(base, {"workers": {"egress": [entry]}})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=merged, schema=schema)


def test_dev_values_avoids_single_replica_pdb_deadlock() -> None:
    dev_values: object = yaml.safe_load((CHART_DIR / "ci" / "dev-values.yaml").read_text(encoding="utf-8"))
    assert isinstance(dev_values, dict)
    assert dev_values["api"]["minAvailable"] == 0
    assert dev_values["web"]["minAvailable"] == 0
    for pool in ("stream", "critical", "default", "batch"):
        assert dev_values["workers"][pool]["minAvailable"] == 0


def test_chart_runtime_contract_uses_generic_worker_cli() -> None:
    base = load_base_values()
    migrations_cfg = base["migrations"]
    workers_cfg = base["workers"]
    assert isinstance(migrations_cfg, dict)
    assert migrations_cfg["command"] == [
        "python",
        "-m",
        "runtime.migrate",
        "-c",
        "/app/migrations/alembic.ini",
        "upgrade",
        "heads",
    ]
    assert isinstance(workers_cfg, dict)
    assert workers_cfg["critical"]["args"] == ["worker", "temporal", "--tier", "critical"]
    assert workers_cfg["default"]["args"] == ["worker", "temporal", "--tier", "default"]
    assert workers_cfg["batch"]["args"] == ["worker", "temporal", "--tier", "batch"]
    keda = workers_cfg["stream"]["keda"]
    assert keda["topic"] == ""
    assert keda["consumerGroup"] == ""
    assert keda["tls"] == "enable"


def test_chart_templates_use_instance_id_env_var() -> None:
    helpers_tpl = (CHART_DIR / "templates" / "_helpers.tpl").read_text(encoding="utf-8")
    migrator_tpl = (CHART_DIR / "templates" / "db-migrator-job.yaml").read_text(encoding="utf-8")
    assert "INTEGRENA_INSTANCE_ID" in helpers_tpl
    assert "INTEGRENA_UTILITY_ID" not in helpers_tpl
    assert "INTEGRENA_ENABLED_MODULES" in helpers_tpl
    assert 'include "integrena-cell.commonEnv"' in migrator_tpl
    assert "INTEGRENA_UTILITY_ID" not in migrator_tpl


def test_cell_rolling_update_helper_defines_zero_downtime_policy() -> None:
    helpers_tpl = (CHART_DIR / "templates" / "_helpers.tpl").read_text(encoding="utf-8")
    assert 'define "integrena-cell.rollingUpdateSpec"' in helpers_tpl
    assert "type: RollingUpdate" in helpers_tpl
    assert "maxUnavailable: 0" in helpers_tpl
    assert "maxSurge: 1" in helpers_tpl
    assert "revisionHistoryLimit: 5" in helpers_tpl


@pytest.mark.parametrize(
    ("template_name", "expected_uses"),
    [
        ("api-deployment.yaml", 1),
        ("web-deployment.yaml", 1),
        ("worker-stream.yaml", 1),
        ("worker-critical.yaml", 1),
        ("worker-default.yaml", 1),
        ("worker-batch.yaml", 1),
        ("worker-egress.yaml", 1),
        ("optional-components.yaml", 2),
    ],
)
def test_cell_deployments_reuse_rolling_update_helper(template_name: str, expected_uses: int) -> None:
    raw = (CHART_DIR / "templates" / template_name).read_text(encoding="utf-8")
    assert raw.count('include "integrena-cell.rollingUpdateSpec"') == expected_uses
    assert "maxUnavailable:" not in raw
    assert "maxSurge:" not in raw


@pytest.mark.parametrize("profile_name", ["dev-values.yaml", "prod-values.yaml", "onprem-values.yaml"])
def test_helm_profiles_enforce_autoscaling_pdb_bounds(profile_name: str) -> None:
    base = load_base_values()
    override: object = yaml.safe_load((CHART_DIR / "ci" / profile_name).read_text(encoding="utf-8"))
    assert isinstance(override, dict)
    merged = deep_merge(base, override)
    for pool in ("stream", "critical", "default", "batch"):
        cfg = merged["workers"][pool]
        keda_enabled = isinstance(cfg.get("keda"), dict) and cfg["keda"].get("enabled") is True
        autoscaled = cfg.get("autoscalingEnabled") is True or keda_enabled
        if autoscaled:
            assert cfg["minReplicas"] <= cfg["maxReplicas"], f"{profile_name} {pool}: minReplicas > maxReplicas"
            if cfg["minAvailable"] > 0:
                assert cfg["minAvailable"] < cfg["minReplicas"], (
                    f"{profile_name} {pool}: minAvailable ({cfg['minAvailable']}) blocks drains at minReplicas ({cfg['minReplicas']})"
                )
        elif cfg["minAvailable"] > 0:
            assert cfg["minAvailable"] < cfg["replicaCount"], (
                f"{profile_name} {pool}: minAvailable ({cfg['minAvailable']}) blocks drains at replicaCount ({cfg['replicaCount']})"
            )


def test_observability_template_declares_worker_degraded_alerts() -> None:
    obs_tpl = (CHART_DIR / "templates" / "observability.yaml").read_text(encoding="utf-8")
    for label in ('"Stream"', '"Critical"', '"Default"', '"Batch"'):
        assert label in obs_tpl
    assert "Integrena{{ .label }}WorkerDegraded" in obs_tpl
    assert "IntegrenaEgressWorkerDegraded" in obs_tpl


def test_default_authz_manifest_matches_core_json_loader() -> None:
    base = load_base_values()
    parsed: object = json.loads(base["authzManifest"]["content"])
    assert isinstance(parsed, dict)
    first = parsed["org_units"][0]
    assert first["org_unit_id"] == "opco_root"
    assert first["level"] == "OPERATING_COMPANY"
    assert first["hierarchy_path"] == "opco_root"
    cm_tpl = (CHART_DIR / "templates" / "authz-manifest-configmap.yaml").read_text(encoding="utf-8")
    helpers_tpl = (CHART_DIR / "templates" / "_helpers.tpl").read_text(encoding="utf-8")
    assert "manifest.json:" in cm_tpl
    assert "/etc/integrena/authz/manifest.json" in helpers_tpl


def test_optional_components_bind_dedicated_service_accounts() -> None:
    opt_tpl = (CHART_DIR / "templates" / "optional-components.yaml").read_text(encoding="utf-8")
    sa_tpl = (CHART_DIR / "templates" / "serviceaccounts.yaml").read_text(encoding="utf-8")
    assert "serviceAccountName: {{ .Release.Name }}-sftpgo" in opt_tpl
    assert "serviceAccountName: {{ .Release.Name }}-polaris" in opt_tpl
    assert '"sftpgo"' in sa_tpl
    assert '"polaris"' in sa_tpl


def test_network_policy_templates_have_zero_peerless_egress_rules() -> None:
    netpol_tpl = (CHART_DIR / "templates" / "network-policy-bulkhead.yaml").read_text(encoding="utf-8")
    helpers_tpl = (CHART_DIR / "templates" / "_helpers_netpol.tpl").read_text(encoding="utf-8")
    for raw in (netpol_tpl, helpers_tpl):
        assert "\n    - ports:\n" not in raw, "Peerless egress rule ('- ports:' without 'to:') is prohibited"
    for policy in (
        "bulkhead-sftpgo",
        "bulkhead-polaris",
        "bulkhead-stream",
        "bulkhead-critical",
        "bulkhead-default",
        "bulkhead-batch",
        "bulkhead-egress",
    ):
        assert policy in netpol_tpl
    assert ".Values.observability.serviceMonitor.enabled" in netpol_tpl
    assert "port: 9098" in helpers_tpl
