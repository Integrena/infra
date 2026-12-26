"""Unified idempotent OpenObserve provisioner (dashboards, alerts, and retention)."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from observability.provisioner.openobserve_http import OpenObserveConnectionConfig, OpenObserveHttpTransport
from observability.provisioner.provision_openobserve_alerts import (
    DEFAULT_ALERTS_FILE,
    DEFAULT_RETENTION_FILE,
    ENV_ALERT_WEBHOOK_URL,
    AlertProvisionSummary,
    provision_alerts_and_retention,
)
from observability.provisioner.provision_openobserve_dashboards import (
    DEFAULT_DASHBOARDS_DIR,
    ProvisionOutcome,
    provision_dashboards,
)


@dataclass(frozen=True)
class FullProvisionReport:
    """Combined result of provisioning dashboards, alerts, and stream retention."""

    dashboards: tuple[ProvisionOutcome, ...]
    alerts: AlertProvisionSummary


def provision_all(
    config: OpenObserveConnectionConfig,
    *,
    dashboards_dir: Path = DEFAULT_DASHBOARDS_DIR,
    alerts_file: Path = DEFAULT_ALERTS_FILE,
    retention_file: Path = DEFAULT_RETENTION_FILE,
    webhook_url: str | None = None,
    transport: OpenObserveHttpTransport | None = None,
) -> FullProvisionReport:
    """Reconcile all dashboards, alerts, and stream retention policies in one pass."""
    outcomes = provision_dashboards(config, dashboards_dir=dashboards_dir, transport=transport)
    alert_summary = provision_alerts_and_retention(
        config,
        alerts_file=alerts_file,
        retention_file=retention_file,
        webhook_url=webhook_url,
        transport=transport,
    )
    return FullProvisionReport(dashboards=tuple(outcomes), alerts=alert_summary)


def main(environ: Mapping[str, str] | None = None) -> int:
    env = os.environ if environ is None else environ
    config = OpenObserveConnectionConfig.from_env(env)
    report = provision_all(config, webhook_url=env.get(ENV_ALERT_WEBHOOK_URL))
    for outcome in report.dashboards:
        sys.stdout.write(
            f"[openobserve] dashboard {outcome.action.value}: {outcome.title} (id={outcome.dashboard_id})\n"
        )
    summary = report.alerts
    sys.stdout.write(
        "[openobserve] alerts provisioned: "
        f"created={summary.alerts_created} updated={summary.alerts_updated} "
        f"skipped={summary.alerts_skipped} "
        f"destination={summary.destination_action.value} retention_applied={summary.retention_applied}\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
