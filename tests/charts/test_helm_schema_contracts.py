"""Strict JSON Schema, T-shirt sizing profile, and PDB bound contract tests for charts/integrena-cell."""

from __future__ import annotations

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


def test_t0_starter_profile_conforms_to_schema_contracts() -> None:
    schema = load_schema()
    base = load_base_values()
    override: object = yaml.safe_load((PROFILES_DIR / "t0-starter.yaml").read_text(encoding="utf-8"))
    assert isinstance(override, dict)
    merged = deep_merge(base, override)
    jsonschema.validate(instance=merged, schema=schema)
    assert merged["global"]["tenancyMode"] == "dedicated"
    assert merged["endpoints"]["kafkaBootstrapServers"] == ""
    assert merged["gateway"]["enabled"] is True
    assert merged["ingress"]["enabled"] is False
    assert merged["api"]["replicaCount"] == 1
    assert merged["api"]["minAvailable"] == 0
    assert merged["web"]["replicaCount"] == 1
    assert merged["web"]["minAvailable"] == 0
    assert merged["workers"]["stream"]["enabled"] is False
    assert merged["workers"]["critical"]["enabled"] is False
    assert merged["workers"]["batch"]["enabled"] is False
    assert merged["workers"]["egress"] == []
    assert merged["workers"]["default"]["enabled"] is True
    assert merged["workers"]["default"]["tier"] == "all"
    assert merged["workers"]["default"]["replicaCount"] == 1
    assert merged["workers"]["default"]["minAvailable"] == 0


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


@pytest.mark.parametrize(
    ("override",),
    [
        ({"security": {"runAsNonRoot": False}},),
        ({"security": {"runAsUser": 500}},),
        ({"api": {"image": {"tag": "latest"}}},),
        ({"api": {"image": {"digest": "sha256:not-hex"}}},),
        ({"global": {"enabledModules": "../escape"}},),
        ({"global": {"enabledModules": "energy,,foo"}},),
        ({"global": {"tenancyMode": "hybrid"}},),
        ({"global": {"tenancyMode": "single_tenant"}},),
        ({"database": {"pool": {"size": 0}}},),
        ({"database": {"pool": {"statementCacheSize": -1}}},),
        ({"database": {"maintenance": {"concurrencyPolicy": "InvalidPolicy"}}},),
        ({"database": {"maintenance": {"schedule": "every day"}}},),
        ({"workers": {"default": {"tier": "invalid-tier"}}},),
    ],
    ids=[
        "root-user",
        "low-uid",
        "mutable-latest-tag",
        "invalid-sha256-digest",
        "invalid-module-path-traversal",
        "invalid-module-empty-csv-entry",
        "invalid-tenancy-mode",
        "deprecated-single-tenant-alias",
        "zero-db-pool-size",
        "negative-statement-cache-size",
        "invalid-cronjob-concurrency-policy",
        "invalid-cronjob-schedule",
        "invalid-default-worker-tier",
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
        {"global": {"utilityId": "legacy-utility"}},
        {"observability": {"prometheusRules": {"stormLatencySlaSeconds": 5}}},
        {"observability": {"prometheusRules": {"quarantineRatioThreshold": 0.05}}},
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
        "legacy-global-utilityId",
        "energy-storm-sla-in-core-chart",
        "energy-quarantine-ratio-in-core-chart",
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


def test_helm_schema_supports_multi_tenant_cell_with_multiple_hostnames() -> None:
    schema = load_schema()
    base = load_base_values()
    merged = deep_merge(
        base,
        {
            "global": {"cellId": "shared-na-pool-01", "tenancyMode": "multi_tenant", "mtAppSlug": "nova"},
            "gateway": {
                "enabled": True,
                "parentRefs": [{"name": "integrena-gateway", "namespace": "envoy-gateway-system"}],
                "hostnames": ["tenant-a.integrena.internal", "tenant-b.integrena.internal"],
            },
        },
    )
    jsonschema.validate(instance=merged, schema=schema)


def test_dev_values_avoids_single_replica_pdb_deadlock() -> None:
    dev_values: object = yaml.safe_load((CHART_DIR / "ci" / "dev-values.yaml").read_text(encoding="utf-8"))
    assert isinstance(dev_values, dict)
    assert dev_values["api"]["minAvailable"] == 0
    assert dev_values["web"]["minAvailable"] == 0
    for pool in ("stream", "critical", "default", "batch"):
        assert dev_values["workers"][pool]["minAvailable"] == 0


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


@pytest.mark.parametrize("tier_file", ["t3-large.yaml", "t4-mega.yaml"])
def test_large_tier_profiles_configure_pgbouncer_safe_pool_settings(tier_file: str) -> None:
    base = load_base_values()
    override: object = yaml.safe_load((PROFILES_DIR / tier_file).read_text(encoding="utf-8"))
    assert isinstance(override, dict)
    merged = deep_merge(base, override)
    db_cfg = merged["database"]
    assert isinstance(db_cfg, dict)
    pool = db_cfg["pool"]
    assert isinstance(pool, dict)
    assert pool["statementCacheSize"] == 0
    assert isinstance(pool["size"], int) and pool["size"] <= 5


def test_helm_schema_validates_kafka_security_and_multi_trigger_keda() -> None:
    schema = load_schema()
    base = load_base_values()

    valid_mtls = deep_merge(
        base,
        {
            "endpoints": {"kafkaSecurityProtocol": "SSL", "kafkaMtlsEnabled": True},
            "workers": {
                "stream": {
                    "keda": {
                        "enabled": True,
                        "triggers": [
                            {
                                "topic": "integrena.webhooks.data.ingress",
                                "consumerGroup": "integrena-webhook-data-ingress",
                                "lagThreshold": "500",
                            }
                        ],
                    }
                }
            },
        },
    )
    jsonschema.validate(instance=valid_mtls, schema=schema)

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            instance=deep_merge(
                base,
                {"endpoints": {"kafkaSecurityProtocol": "PLAINTEXT", "kafkaMtlsEnabled": True}},
            ),
            schema=schema,
        )

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            instance=deep_merge(
                base,
                {"endpoints": {"kafkaSecurityProtocol": "SASL_SSL", "kafkaSaslMechanism": ""}},
            ),
            schema=schema,
        )
