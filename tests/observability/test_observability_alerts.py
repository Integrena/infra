"""Layer-1 contract and idempotency tests for OpenObserve Alerting & Retention-as-Code."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from _obs_test_helpers import FakeHttpTransport

from observability.provisioner.openobserve_http import (
    HttpResponse,
    OpenObserveConnectionConfig,
    OpenObserveHttpError,
    ProvisionAction,
    StreamType,
)
from observability.provisioner.provision_all import provision_all
from observability.provisioner.provision_openobserve_alerts import (
    DEFAULT_ALERTS_FILE,
    DEFAULT_RETENTION_FILE,
    load_alert_specs,
    load_retention_specs,
    provision_alerts_and_retention,
)

EXPECTED_ALERT_NAMES = (
    "IntegrenaInfraNodeDown",
    "IntegrenaHttpProbeFailed",
    "IntegrenaKafkaConsumerLagHigh",
    "IntegrenaKafkaDlqDepthNonZero",
    "IntegrenaPostgresConnectionSaturation",
    "IntegrenaClickHousePartsHigh",
    "IntegrenaApiServerErrorRate",
    "IntegrenaNodeDiskPressureHigh",
    "IntegrenaPvcUsageCritical",
    "IntegrenaPodCrashLoopBackOff",
    "IntegrenaPodOomKilled",
    "IntegrenaCertExpiringSoon",
    "IntegrenaDbMaintenanceJobFailed",
    "FluxReconciliationFailed",
    "FluxHelmReleaseRollbackTriggered",
    "FluxSourceVerificationFailed",
    "FluxProdReconcilerSuspendedTooLong",
)


def test_alert_specs_cover_all_core_infra_slas() -> None:
    dest_name, specs = load_alert_specs(DEFAULT_ALERTS_FILE)
    assert dest_name == "integrena-devops-webhook"
    names = [spec.name for spec in specs]
    for expected in EXPECTED_ALERT_NAMES:
        assert expected in names
    for spec in specs:
        assert spec.remediation_hint
        assert spec.period_minutes > 0
    by_name = {spec.name: spec for spec in specs}
    assert "min(" in by_name["IntegrenaPvcUsageCritical"].promql
    assert "max(" not in by_name["IntegrenaPvcUsageCritical"].promql
    assert "kube_cronjob_status_last_successful_time" in by_name["IntegrenaDbMaintenanceJobFailed"].promql
    for flux_alert in (
        "FluxReconciliationFailed",
        "FluxHelmReleaseRollbackTriggered",
        "FluxSourceVerificationFailed",
        "FluxProdReconcilerSuspendedTooLong",
    ):
        assert by_name[flux_alert].stream_name == "gotk_resource_info"
        assert "gotk_resource_info" in by_name[flux_alert].promql
        assert "gotk_reconcile_condition" not in by_name[flux_alert].promql


def test_retention_specs_define_bounded_storage_windows() -> None:
    policies = load_retention_specs(DEFAULT_RETENTION_FILE)
    by_key = {(p.stream_name, p.stream_type): p.retention_days for p in policies}
    assert by_key[("_o2_dbm_server", StreamType.LOGS)] == 7
    assert by_key[("default", StreamType.LOGS)] == 30
    assert by_key[("default", StreamType.TRACES)] == 30
    assert by_key[("k8s_events", StreamType.LOGS)] == 30


def test_provision_alerts_reconciles_rules_with_retention(tmp_path: Path) -> None:
    alerts_file = tmp_path / "alerts.json"
    alerts_file.write_text(
        json.dumps(
            {
                "destinationName": "ops-hook",
                "alerts": [
                    {
                        "name": "ExistingAlert",
                        "component": "kafka",
                        "severity": "warning",
                        "streamName": "kafka_consumer_group_lag",
                        "promql": "sum(kafka_consumer_group_lag)",
                        "operator": ">",
                        "threshold": 100,
                        "periodMinutes": 5,
                        "silenceMinutes": 10,
                        "description": "Lag high",
                        "remediationHint": "Scale workers",
                    },
                    {
                        "name": "NewAlert",
                        "component": "api",
                        "severity": "critical",
                        "streamName": "integrena_http_requests_total",
                        "promql": "sum(rate(integrena_http_requests_total[5m]))",
                        "operator": ">",
                        "threshold": 0,
                        "periodMinutes": 2,
                        "silenceMinutes": 10,
                        "description": "5xx detected",
                        "remediationHint": "Inspect trace",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    retention_file = tmp_path / "retention.json"
    retention_file.write_text(
        json.dumps(
            {
                "policies": [
                    {"streamName": "_o2_dbm_server", "streamType": "logs", "retentionDays": 7},
                ]
            }
        ),
        encoding="utf-8",
    )

    calls: list[tuple[str, str]] = []

    def _handler(
        method: str,
        path: str,
        _params: Mapping[str, str] | None,
        _body: object | None,
    ) -> HttpResponse:
        calls.append((method, path))
        if method == "GET" and path.endswith("/destinations"):
            return HttpResponse(200, [])
        if method == "POST" and path.endswith("/destinations"):
            return HttpResponse(200, {"code": 200})
        if method == "GET" and path.endswith("/alerts"):
            return HttpResponse(200, {"list": [{"name": "ExistingAlert", "alert_id": "alrt_1"}]})
        if method in ("POST", "PUT"):
            return HttpResponse(200, {"code": 200})
        return HttpResponse(405, {})

    config = OpenObserveConnectionConfig(
        base_url="http://openobserve.test:5080",
        org="default",
        username="root@test.local",
        password="secret",
    )
    summary = provision_alerts_and_retention(
        config,
        alerts_file=alerts_file,
        retention_file=retention_file,
        webhook_url="https://hooks.slack.com/services/T00/B00/XXX",
        transport=FakeHttpTransport(_handler),
    )

    assert summary.destination_action is ProvisionAction.CREATED
    assert summary.alerts_created == 1
    assert summary.alerts_updated == 1
    assert summary.retention_applied == 1
    assert ("PUT", "/api/v2/default/alerts/alrt_1") in calls
    assert ("POST", "/api/v2/default/alerts") in calls
    assert ("PUT", "/api/default/streams/_o2_dbm_server/settings") in calls


def test_provision_all_orchestrates_dashboards_alerts_with_encoded_org() -> None:
    paths_seen: list[str] = []

    def _handler(
        method: str,
        path: str,
        _params: Mapping[str, str] | None,
        _body: object | None,
    ) -> HttpResponse:
        paths_seen.append(path)
        if method == "GET" and path.endswith("/dashboards"):
            return HttpResponse(200, {"dashboards": []})
        if method == "POST" and path.endswith("/dashboards"):
            return HttpResponse(200, {"v8": {"dashboardId": "dash_999"}})
        if method == "GET" and path.endswith("/alerts"):
            return HttpResponse(200, {"list": []})
        if method in ("POST", "PUT"):
            return HttpResponse(200, {"code": 200})
        return HttpResponse(405, {})

    config = OpenObserveConnectionConfig(
        base_url="http://openobserve.test:5080",
        org="acme utility/prod",
        username="root@test.local",
        password="secret",
    )
    report = provision_all(config, transport=FakeHttpTransport(_handler))

    assert len(report.dashboards) == 1
    assert report.dashboards[0].action is ProvisionAction.CREATED
    assert report.alerts.destination_action is ProvisionAction.SKIPPED
    assert report.alerts.alerts_created == len(EXPECTED_ALERT_NAMES)
    assert report.alerts.alerts_skipped == 0
    assert report.alerts.retention_applied == 4
    assert any("/api/acme%20utility%2Fprod/dashboards" in p for p in paths_seen)


def test_provision_alerts_defers_rules_when_day_zero_stream_missing() -> None:
    def _handler(
        method: str,
        path: str,
        _params: Mapping[str, str] | None,
        _body: object | None,
    ) -> HttpResponse:
        if method == "GET" and path.endswith("/alerts"):
            return HttpResponse(200, {"list": []})
        if method == "POST" and path.endswith("/alerts"):
            return HttpResponse(404, {"code": 404, "message": "Stream not found"})
        if method == "PUT" and "/streams/" in path:
            return HttpResponse(404, {"code": 404, "message": "Stream not found"})
        return HttpResponse(405, {})

    config = OpenObserveConnectionConfig(
        base_url="http://openobserve.test:5080",
        org="default",
        username="root@test.local",
        password="secret",
    )
    summary = provision_alerts_and_retention(config, transport=FakeHttpTransport(_handler))

    assert summary.alerts_created == 0
    assert summary.alerts_skipped == len(EXPECTED_ALERT_NAMES)
    assert summary.retention_applied == 0


def test_provision_alerts_fails_closed_on_non_stream_404() -> None:
    def _handler(
        method: str,
        path: str,
        _params: Mapping[str, str] | None,
        _body: object | None,
    ) -> HttpResponse:
        if method == "GET" and path.endswith("/alerts"):
            return HttpResponse(200, {"list": []})
        if method == "POST" and path.endswith("/alerts"):
            return HttpResponse(404, {"code": 404, "message": "Route not found"})
        return HttpResponse(405, {})

    config = OpenObserveConnectionConfig(
        base_url="http://openobserve.test:5080",
        org="default",
        username="root@test.local",
        password="secret",
    )
    with pytest.raises(OpenObserveHttpError):
        provision_alerts_and_retention(config, transport=FakeHttpTransport(_handler))
