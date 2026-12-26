"""Typed alert and retention policy specifications and JSON loaders for OpenObserve."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from observability.provisioner._spec_parsing import (
    load_json_object,
    require_non_empty_str,
    require_number,
    require_positive_int,
)
from observability.provisioner.openobserve_http import StreamType

_OBS_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ALERTS_FILE = _OBS_ROOT / "specs" / "alerts" / "cell_alerts.json"
DEFAULT_RETENTION_FILE = _OBS_ROOT / "specs" / "retention" / "stream_retention.json"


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
