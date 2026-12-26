"""Helm template helper, runtime env, rollout, NetworkPolicy, AuthZ, and alert contracts for charts/integrena-cell."""

from __future__ import annotations

import json

import pytest
from _contract_helpers import CHART_DIR, load_base_values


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
    eso_tpl = (CHART_DIR / "templates" / "external-secrets.yaml").read_text(encoding="utf-8")
    base = load_base_values()
    assert "INTEGRENA_INSTANCE_ID" in helpers_tpl
    assert "INTEGRENA_TENANCY_MODE" in helpers_tpl
    assert "INTEGRENA_MT_APP_SLUG" in helpers_tpl
    assert "INTEGRENA_CONTROL_PLANE_DATABASE_URL" in helpers_tpl
    assert "integrena.io/cell-id:" in helpers_tpl
    assert "integrena.io/tenancy-mode:" in helpers_tpl
    assert "utilityId" not in helpers_tpl
    assert "utility-id" not in helpers_tpl
    assert "single_tenant" not in helpers_tpl
    assert "INTEGRENA_UTILITY_ID" not in helpers_tpl
    assert "INTEGRENA_ENABLED_MODULES" in helpers_tpl
    assert 'include "integrena-cell.commonEnv"' in migrator_tpl
    assert "INTEGRENA_UTILITY_ID" not in migrator_tpl
    assert "control_plane_database_url" in eso_tpl
    assert base["externalSecrets"]["secretStoreRef"]["name"] == "cell-secret-store"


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


def test_observability_template_declares_worker_degraded_alerts() -> None:
    obs_tpl = (CHART_DIR / "templates" / "observability.yaml").read_text(encoding="utf-8")
    for label in ('"Stream"', '"Critical"', '"Default"', '"Batch"'):
        assert label in obs_tpl
    assert "Integrena{{ .label }}WorkerDegraded" in obs_tpl
    assert "IntegrenaEgressWorkerDegraded" in obs_tpl
    assert "tenancy_mode:" in obs_tpl
    assert "observability.prometheusRules.customRules" in obs_tpl
    assert "stormLatencySlaSeconds" not in obs_tpl
    assert "quarantineRatioThreshold" not in obs_tpl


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
        "bulkhead-db-maintenance",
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


def test_db_maintenance_cronjob_and_pool_env_contracts() -> None:
    helpers_tpl = (CHART_DIR / "templates" / "_helpers.tpl").read_text(encoding="utf-8")
    cron_tpl = (CHART_DIR / "templates" / "db-maintenance-cronjob.yaml").read_text(encoding="utf-8")
    sa_tpl = (CHART_DIR / "templates" / "serviceaccounts.yaml").read_text(encoding="utf-8")
    obs_tpl = (CHART_DIR / "templates" / "observability.yaml").read_text(encoding="utf-8")
    base = load_base_values()

    for env_key in (
        "INTEGRENA_DB_POOL_SIZE",
        "INTEGRENA_DB_MAX_OVERFLOW",
        "INTEGRENA_DB_POOL_RECYCLE_SECONDS",
        "INTEGRENA_DB_POOL_TIMEOUT_SECONDS",
        "INTEGRENA_DB_COMMAND_TIMEOUT_SECONDS",
        "INTEGRENA_DB_STATEMENT_CACHE_SIZE",
    ):
        assert env_key in helpers_tpl, f"_helpers.tpl missing {env_key}"

    assert "kind: CronJob" in cron_tpl
    assert "serviceAccountName: {{ .Release.Name }}-db-maintenance" in cron_tpl
    assert "automountServiceAccountToken: false" in cron_tpl
    assert 'include "integrena-cell.commonEnv"' in cron_tpl
    assert 'include "integrena-cell.podSecurityContext"' in cron_tpl
    assert 'include "integrena-cell.containerSecurityContext"' in cron_tpl
    assert '"db-maintenance"' in sa_tpl
    assert "IntegrenaDbMaintenanceJobFailed" in obs_tpl

    db_cfg = base["database"]
    assert isinstance(db_cfg, dict)
    assert db_cfg["maintenance"]["enabled"] is True
    assert db_cfg["maintenance"]["concurrencyPolicy"] == "Forbid"
    assert db_cfg["maintenance"]["command"] == ["python", "-m", "database.maintenance"]
    assert db_cfg["pool"]["size"] == 10
    assert db_cfg["pool"]["statementCacheSize"] is None
