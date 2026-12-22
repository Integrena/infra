"""Idempotent OpenObserve Alerting-as-Code & Stream Retention provisioner."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from observability.scripts._spec_parsing import (
    load_json_object,
    require_non_empty_str,
    require_number,
    require_positive_int,
)
from observability.scripts.openobserve_http import (
    OpenObserveConnectionConfig,
    OpenObserveHttpTransport,
    ProvisionAction,
    StreamType,
    UrllibOpenObserveTransport,
    encode_path_segment,
    raise_for_status,
)

_OBS_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ALERTS_FILE = _OBS_ROOT / "alerts" / "utility_cell_alerts.json"
DEFAULT_RETENTION_FILE = _OBS_ROOT / "retention" / "stream_retention.json"

ENV_ALERT_WEBHOOK_URL = "OPENOBSERVE_ALERT_WEBHOOK_URL"
_DEFAULT_TEMPLATE_NAME = "o2_default_content"
_HTTP_NOT_FOUND = 404


class AlertOperator(StrEnum):
    """Supported OpenObserve PromQL alert comparison operators."""

    GT = ">"
    GTE = ">="
    LT = "<"
    LTE = "<="
    EQ = "="
    NEQ = "!="


class AlertSeverity(StrEnum):
    """Supported operational alert severity tiers."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass(frozen=True)
class AlertRuleSpec:
    """Typed declarative OpenObserve scheduled PromQL alert rule."""

    name: str
    component: str
    severity: AlertSeverity
    stream_name: str
    promql: str
    operator: AlertOperator
    threshold: float
    period_minutes: int
    silence_minutes: int
    description: str
    remediation_hint: str


@dataclass(frozen=True)
class RetentionPolicySpec:
    """Typed OpenObserve per-stream retention policy."""

    stream_name: str
    stream_type: StreamType
    retention_days: int


@dataclass(frozen=True)
class AlertProvisionSummary:
    """Structured summary of provisioned alerts, destination, and retention policies."""

    destination_action: ProvisionAction
    alerts_created: int
    alerts_updated: int
    retention_applied: int


def load_alert_specs(alerts_file: Path = DEFAULT_ALERTS_FILE) -> tuple[str, tuple[AlertRuleSpec, ...]]:
    """Parse and validate declarative alert rules from ``alerts_file``."""
    raw = load_json_object(alerts_file)
    dest_name = require_non_empty_str(raw, "destinationName", str(alerts_file))
    raw_alerts = raw.get("alerts")
    if not isinstance(raw_alerts, list) or not raw_alerts:
        raise ValueError(f"{alerts_file} must declare a non-empty 'alerts' list.")

    specs: list[AlertRuleSpec] = []
    for idx, entry in enumerate(raw_alerts):
        ctx = f"{alerts_file}.alerts[{idx}]"
        if not isinstance(entry, dict):
            raise TypeError(f"{ctx} must be an object.")
        specs.append(
            AlertRuleSpec(
                name=require_non_empty_str(entry, "name", ctx),
                component=require_non_empty_str(entry, "component", ctx),
                severity=AlertSeverity(require_non_empty_str(entry, "severity", ctx)),
                stream_name=require_non_empty_str(entry, "streamName", ctx),
                promql=require_non_empty_str(entry, "promql", ctx),
                operator=AlertOperator(require_non_empty_str(entry, "operator", ctx)),
                threshold=require_number(entry, "threshold", ctx),
                period_minutes=require_positive_int(entry, "periodMinutes", ctx),
                silence_minutes=require_positive_int(entry, "silenceMinutes", ctx),
                description=require_non_empty_str(entry, "description", ctx),
                remediation_hint=require_non_empty_str(entry, "remediationHint", ctx),
            )
        )
    return dest_name, tuple(specs)


def load_retention_specs(retention_file: Path = DEFAULT_RETENTION_FILE) -> tuple[RetentionPolicySpec, ...]:
    """Parse and validate per-stream retention policies."""
    raw = load_json_object(retention_file)
    raw_policies = raw.get("policies")
    if not isinstance(raw_policies, list) or not raw_policies:
        raise ValueError(f"{retention_file} must declare a non-empty 'policies' list.")

    policies: list[RetentionPolicySpec] = []
    for idx, entry in enumerate(raw_policies):
        ctx = f"{retention_file}.policies[{idx}]"
        if not isinstance(entry, dict):
            raise TypeError(f"{ctx} must be an object.")
        policies.append(
            RetentionPolicySpec(
                stream_name=require_non_empty_str(entry, "streamName", ctx),
                stream_type=StreamType(require_non_empty_str(entry, "streamType", ctx)),
                retention_days=require_positive_int(entry, "retentionDays", ctx),
            )
        )
    return tuple(policies)


def _compile_alert_payload(spec: AlertRuleSpec, *, destinations: list[str]) -> dict[str, object]:
    return {
        "name": spec.name,
        "stream_name": spec.stream_name,
        "stream_type": StreamType.METRICS.value,
        "is_real_time": False,
        "enabled": True,
        "query_condition": {
            "type": "promql",
            "promql": spec.promql,
            "promql_condition": {
                "column": "value",
                "operator": spec.operator.value,
                "value": spec.threshold,
                "ignore_case": False,
            },
            "vrl_function": None,
        },
        "trigger_condition": {
            "period": spec.period_minutes,
            "operator": spec.operator.value,
            "threshold": int(spec.threshold),
            "frequency": 1,
            "cron": "",
            "frequency_type": "minutes",
            "silence": spec.silence_minutes,
            "timezone": "UTC",
            "align_time": False,
        },
        "destinations": destinations,
        "context_attributes": {
            "severity": spec.severity.value,
            "component": spec.component,
            "remediation_hint": spec.remediation_hint,
        },
        "description": f"{spec.description} Remediation: {spec.remediation_hint}",
    }


def _extract_existing_alert_ids(payload: object) -> dict[str, str]:
    if not isinstance(payload, dict):
        return {}
    raw_list = payload.get("list")
    if not isinstance(raw_list, list):
        return {}
    mapping: dict[str, str] = {}
    for entry in raw_list:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name")
        alert_id = entry.get("alert_id")
        if isinstance(name, str) and isinstance(alert_id, str) and name:
            mapping[name] = alert_id
    return mapping


def _extract_existing_destinations(payload: object) -> set[str]:
    if not isinstance(payload, list):
        return set()
    return {str(entry["name"]) for entry in payload if isinstance(entry, dict) and isinstance(entry.get("name"), str)}


def _reconcile_destination(
    http: OpenObserveHttpTransport,
    config: OpenObserveConnectionConfig,
    headers: Mapping[str, str],
    *,
    dest_name: str,
    webhook_url: str | None,
) -> tuple[ProvisionAction, list[str]]:
    if not webhook_url or not webhook_url.strip():
        return ProvisionAction.SKIPPED, []
    dest_url = f"{config.base_url}/api/{config.encoded_org()}/alerts/destinations"
    list_resp = http.request("GET", dest_url, headers=headers)
    raise_for_status("GET", dest_url, list_resp)
    existing = _extract_existing_destinations(list_resp.body)
    dest_body = {
        "name": dest_name,
        "url": webhook_url.strip(),
        "method": "post",
        "type": "http",
        "template": _DEFAULT_TEMPLATE_NAME,
        "headers": {},
        "skip_tls_verify": False,
    }
    if dest_name in existing:
        update_url = f"{dest_url}/{encode_path_segment(dest_name)}"
        resp = http.request("PUT", update_url, headers=headers, json_body=dest_body)
        raise_for_status("PUT", update_url, resp)
        return ProvisionAction.UPDATED, [dest_name]
    resp = http.request("POST", dest_url, headers=headers, json_body=dest_body)
    raise_for_status("POST", dest_url, resp)
    return ProvisionAction.CREATED, [dest_name]


def _reconcile_alert_rules(
    http: OpenObserveHttpTransport,
    config: OpenObserveConnectionConfig,
    headers: Mapping[str, str],
    *,
    alert_specs: Sequence[AlertRuleSpec],
    destinations: list[str],
) -> tuple[int, int]:
    alerts_base = f"{config.base_url}/api/v2/{config.encoded_org()}/alerts"
    list_resp = http.request("GET", alerts_base, headers=headers)
    raise_for_status("GET", alerts_base, list_resp)
    existing = _extract_existing_alert_ids(list_resp.body)

    created = 0
    updated = 0
    for spec in alert_specs:
        payload = _compile_alert_payload(spec, destinations=destinations)
        existing_id = existing.get(spec.name)
        if existing_id is not None:
            update_url = f"{alerts_base}/{encode_path_segment(existing_id)}"
            resp = http.request("PUT", update_url, headers=headers, json_body=payload)
            raise_for_status("PUT", update_url, resp)
            updated += 1
        else:
            resp = http.request("POST", alerts_base, headers=headers, json_body=payload)
            raise_for_status("POST", alerts_base, resp)
            created += 1
    return created, updated


def _reconcile_stream_retention(
    http: OpenObserveHttpTransport,
    config: OpenObserveConnectionConfig,
    headers: Mapping[str, str],
    *,
    retention_specs: Sequence[RetentionPolicySpec],
) -> int:
    applied = 0
    org = config.encoded_org()
    for policy in retention_specs:
        stream = encode_path_segment(policy.stream_name)
        settings_url = f"{config.base_url}/api/{org}/streams/{stream}/settings"
        resp = http.request(
            "PUT",
            settings_url,
            headers=headers,
            params={"type": policy.stream_type.value},
            json_body={"data_retention": policy.retention_days},
        )
        if resp.status_code == _HTTP_NOT_FOUND:
            continue
        raise_for_status("PUT", settings_url, resp)
        applied += 1
    return applied


def provision_alerts_and_retention(
    config: OpenObserveConnectionConfig,
    *,
    alerts_file: Path = DEFAULT_ALERTS_FILE,
    retention_file: Path = DEFAULT_RETENTION_FILE,
    webhook_url: str | None = None,
    transport: OpenObserveHttpTransport | None = None,
) -> AlertProvisionSummary:
    """Provision optional alert destination, scheduled alerts, and stream retention policies."""
    dest_name, alert_specs = load_alert_specs(alerts_file)
    retention_specs = load_retention_specs(retention_file)
    headers = config.default_headers()
    http = transport or UrllibOpenObserveTransport()

    dest_action, active_destinations = _reconcile_destination(
        http, config, headers, dest_name=dest_name, webhook_url=webhook_url
    )
    created, updated = _reconcile_alert_rules(
        http, config, headers, alert_specs=alert_specs, destinations=active_destinations
    )
    retention_applied = _reconcile_stream_retention(http, config, headers, retention_specs=retention_specs)
    return AlertProvisionSummary(
        destination_action=dest_action,
        alerts_created=created,
        alerts_updated=updated,
        retention_applied=retention_applied,
    )


def main(environ: Mapping[str, str] | None = None) -> int:
    env = os.environ if environ is None else environ
    config = OpenObserveConnectionConfig.from_env(env)
    summary = provision_alerts_and_retention(config, webhook_url=env.get(ENV_ALERT_WEBHOOK_URL))
    sys.stdout.write(
        "[openobserve] alerts provisioned: "
        f"created={summary.alerts_created} updated={summary.alerts_updated} "
        f"destination={summary.destination_action.value} retention_applied={summary.retention_applied}\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
