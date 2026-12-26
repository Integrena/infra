"""Air-gap-native, zero-PII forensic diagnostic snapshot CLI for Integrena Utility Cells.

Captures structured root-cause context (Warning Kubernetes events, CrashLoopBackOff / OOMKilled
pods with previous container tail logs, Node DiskPressure/MemoryPressure conditions, PVC status,
cert-manager Certificate readiness, and Flux CD v2 HelmRelease/Kustomization/OCI health) into a
single secret-scrubbed JSON bundle that never phones home to any external SaaS or public LLM API.

Usage:
    uv run --no-sync python -m scripts.ops.diag_bundle \
        --namespace integrena-cell \
        --platform-namespace integrena-platform \
        --output /tmp/integrena-diag-bundle.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from scripts.ops._collectors import (
    collect_node_pressure,
    collect_optional_crd_status,
    collect_pvcs,
    collect_unhealthy_pods,
    collect_warning_events,
)
from scripts.ops._flux_collector import collect_flux_resources
from scripts.ops._kubectl import (
    DEFAULT_LOG_TAIL_LINES,
    CommandResult,
    CommandRunner,
    FindingSeverity,
    default_command_runner,
    int_field,
)
from scripts.ops._scrubbing import REDACTED_MARKER, scrub_mapping, scrub_text

SCHEMA_VERSION = "2.0.0"
CERT_MANAGER_CRD = "certificates.cert-manager.io"
FLUX_NAMESPACE = "flux-system"
EXIT_COLLECTION_ERROR = 2

UtcClock = Callable[[], datetime]

__all__ = [
    "REDACTED_MARKER",
    "SCHEMA_VERSION",
    "CommandResult",
    "CommandRunner",
    "UtcClock",
    "collect_diagnostic_bundle",
    "main",
    "scrub_text",
]


def default_utc_clock() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(tz=UTC)


def collect_diagnostic_bundle(
    namespaces: Sequence[str],
    *,
    context: str | None = None,
    tail_lines: int = DEFAULT_LOG_TAIL_LINES,
    runner: CommandRunner | None = None,
    clock: UtcClock = default_utc_clock,
) -> dict[str, object]:
    """Collect a complete, secret-scrubbed JSON diagnostic bundle for the target namespaces."""
    effective_runner = runner if runner is not None else default_command_runner
    unique_namespaces = list(dict.fromkeys(ns for ns in namespaces if ns.strip()))
    findings: list[dict[str, str]] = []
    collection_errors: list[str] = []

    nodes = collect_node_pressure(
        effective_runner,
        context=context,
        findings=findings,
        collection_errors=collection_errors,
    )
    pods = collect_unhealthy_pods(
        effective_runner,
        unique_namespaces,
        context=context,
        tail_lines=tail_lines,
        findings=findings,
        collection_errors=collection_errors,
    )
    events = collect_warning_events(
        effective_runner,
        unique_namespaces,
        context=context,
        findings=findings,
        collection_errors=collection_errors,
    )
    pvcs = collect_pvcs(
        effective_runner,
        unique_namespaces,
        context=context,
        findings=findings,
        collection_errors=collection_errors,
    )
    certificates = collect_optional_crd_status(effective_runner, CERT_MANAGER_CRD, unique_namespaces, context=context)
    flux_namespaces = list(dict.fromkeys([FLUX_NAMESPACE, *unique_namespaces]))
    flux_resources = collect_flux_resources(
        effective_runner,
        flux_namespaces,
        context=context,
        findings=findings,
    )

    raw_bundle: dict[str, object] = {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAtUtc": clock().isoformat(),
        "airgapSafe": True,
        "namespaces": unique_namespaces,
        "summary": {
            "totalFindings": len(findings),
            "criticalFindings": sum(1 for f in findings if f["severity"] == FindingSeverity.CRITICAL.value),
            "warningFindings": sum(1 for f in findings if f["severity"] == FindingSeverity.WARNING.value),
            "collectionErrors": len(collection_errors),
        },
        "collectionErrorDetails": collection_errors,
        "findings": findings,
        "nodes": nodes,
        "pods": pods,
        "events": events,
        "pvcs": pvcs,
        "certificates": certificates,
        "fluxResources": flux_resources,
    }
    return scrub_mapping(raw_bundle)


def main(
    argv: Sequence[str] | None = None,
    *,
    runner: CommandRunner | None = None,
    clock: UtcClock = default_utc_clock,
) -> int:
    """CLI entrypoint for capturing an offline air-gap diagnostic bundle."""
    parser = argparse.ArgumentParser(
        description="Collect a secret-scrubbed, air-gap-safe JSON forensic bundle for an Integrena Utility Cell."
    )
    parser.add_argument(
        "--namespace",
        default="integrena-cell",
        help="Primary Utility Cell Kubernetes namespace (default: integrena-cell).",
    )
    parser.add_argument(
        "--platform-namespace",
        default="integrena-platform",
        help="Platform stateful/operator namespace (default: integrena-platform).",
    )
    parser.add_argument(
        "--observability-namespace",
        default="observability",
        help="Observability stack namespace (default: observability).",
    )
    parser.add_argument("--context", default=None, help="Optional kubeconfig context name.")
    parser.add_argument(
        "--tail-lines",
        type=int,
        default=DEFAULT_LOG_TAIL_LINES,
        help=f"Previous/current container log tail lines per unhealthy pod (default: {DEFAULT_LOG_TAIL_LINES}).",
    )
    parser.add_argument(
        "--output",
        default="-",
        help="Output JSON file path, or '-' to print to stdout (default: '-').",
    )
    args = parser.parse_args(argv)

    bundle = collect_diagnostic_bundle(
        [args.namespace, args.platform_namespace, args.observability_namespace],
        context=args.context,
        tail_lines=args.tail_lines,
        runner=runner,
        clock=clock,
    )
    serialized = json.dumps(bundle, indent=2, sort_keys=False) + "\n"
    if args.output == "-":
        sys.stdout.write(serialized)
    else:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(serialized, encoding="utf-8")
    summary = bundle.get("summary")
    if isinstance(summary, dict) and int_field(summary, "collectionErrors", 0) > 0:
        return EXIT_COLLECTION_ERROR
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
