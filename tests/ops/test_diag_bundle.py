"""Unit tests for the air-gap-native, secret-scrubbed forensic collector (scripts/ops/diag_bundle.py)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from scripts.ops.diag_bundle import (
    REDACTED_MARKER,
    CommandResult,
    collect_diagnostic_bundle,
    main,
    scrub_text,
)

FIXED_UTC = datetime(2026, 12, 24, 6, 30, 0, tzinfo=UTC)


def _fixed_clock() -> datetime:
    return FIXED_UTC


def test_scrub_text_redacts_all_sensitive_credential_patterns() -> None:
    raw = (
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload123456.signature123456\n"
        "dsn=postgresql://integrena:Sup3rSecretPass!@pg.internal:5432/integrena\n"
        "api_key=sk_live_1234567890abcdef AKIAIOSFODNN7EXAMPLE\n"
        "contact=operator@utility.example.com\n"
        "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC\n-----END PRIVATE KEY-----"
    )
    scrubbed = scrub_text(raw)
    for sensitive in (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
        "Sup3rSecretPass!",
        "sk_live_1234567890abcdef",
        "AKIAIOSFODNN7EXAMPLE",
        "operator@utility.example.com",
        "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC",
    ):
        assert sensitive not in scrubbed
    assert REDACTED_MARKER in scrubbed
    assert "postgresql://integrena:[REDACTED]@pg.internal:5432/integrena" in scrubbed


def test_collect_diagnostic_bundle_classifies_critical_cluster_failures() -> None:
    def _fake_runner(args: Sequence[str], _timeout: int) -> CommandResult:
        cmd = " ".join(args)
        if "get nodes" in cmd:
            return CommandResult(
                0,
                json.dumps(
                    {
                        "items": [
                            {
                                "metadata": {"name": "kind-control-plane"},
                                "status": {
                                    "conditions": [
                                        {"type": "Ready", "status": "True", "reason": "KubeletReady"},
                                        {
                                            "type": "DiskPressure",
                                            "status": "True",
                                            "message": "kubelet has disk pressure",
                                        },
                                    ]
                                },
                            }
                        ]
                    }
                ),
                "",
            )
        if "get pods -n integrena-platform" in cmd:
            return CommandResult(
                0,
                json.dumps(
                    {
                        "items": [
                            {
                                "metadata": {"name": "postgres-0"},
                                "status": {
                                    "phase": "Running",
                                    "containerStatuses": [
                                        {
                                            "name": "postgres",
                                            "ready": False,
                                            "restartCount": 5,
                                            "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                                            "lastState": {"terminated": {"reason": "OOMKilled", "exitCode": 137}},
                                        }
                                    ],
                                },
                            }
                        ]
                    }
                ),
                "",
            )
        if "logs -n integrena-platform postgres-0 -c postgres" in cmd:
            return CommandResult(0, "initdb: No space left on device\npassword=leaked_db_pwd_999\n", "")
        if "get events -n integrena-platform" in cmd:
            return CommandResult(
                0,
                json.dumps(
                    {
                        "items": [
                            {
                                "reason": "BackOff",
                                "involvedObject": {"kind": "Pod", "name": "postgres-0"},
                                "count": 12,
                                "lastTimestamp": "2026-12-24T06:00:00Z",
                                "message": "Back-off restarting failed container postgres",
                            }
                        ]
                    }
                ),
                "",
            )
        if "get pvc -n integrena-platform" in cmd:
            return CommandResult(
                0,
                json.dumps({"items": [{"metadata": {"name": "pg-data"}, "status": {"phase": "Pending"}}]}),
                "",
            )
        return CommandResult(0, json.dumps({"items": []}), "")

    bundle = collect_diagnostic_bundle(["integrena-platform"], runner=_fake_runner, clock=_fixed_clock)
    assert bundle["airgapSafe"] is True
    assert bundle["generatedAtUtc"] == FIXED_UTC.isoformat()

    summary = bundle["summary"]
    assert isinstance(summary, dict)
    assert summary["criticalFindings"] == 3
    assert summary["collectionErrors"] == 0

    findings = bundle["findings"]
    assert isinstance(findings, list)
    categories = {f["category"] for f in findings if isinstance(f, dict)}
    assert {"node-diskpressure", "crashloopbackoff", "pvc-unbound"} == categories

    serialized = json.dumps(bundle)
    assert "leaked_db_pwd_999" not in serialized
    assert "No space left on device" in serialized
    assert REDACTED_MARKER in serialized


def test_collect_diagnostic_bundle_tracks_pvc_query_failures_fail_closed() -> None:
    def _pvc_error_runner(args: Sequence[str], _timeout: int) -> CommandResult:
        if "get pvc" in " ".join(args):
            return CommandResult(1, "", "forbidden: cannot list persistentvolumeclaims")
        return CommandResult(0, json.dumps({"items": []}), "")

    bundle = collect_diagnostic_bundle(["integrena-cell"], runner=_pvc_error_runner, clock=_fixed_clock)
    summary = bundle["summary"]
    assert isinstance(summary, dict)
    assert summary["collectionErrors"] == 1
    findings = bundle["findings"]
    assert isinstance(findings, list)
    assert any(isinstance(f, dict) and f["category"] == "collection-error" for f in findings)


def test_diag_bundle_cli_writes_deterministic_json_file(tmp_path: Path) -> None:
    def _empty_runner(_args: Sequence[str], _timeout: int) -> CommandResult:
        return CommandResult(0, json.dumps({"items": []}), "")

    out_file = tmp_path / "diag.json"
    exit_code = main(
        ["--namespace", "integrena-cell", "--output", str(out_file)],
        runner=_empty_runner,
        clock=_fixed_clock,
    )
    assert exit_code == 0
    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    assert parsed["schemaVersion"] == "2.0.0"
    assert parsed["generatedAtUtc"] == FIXED_UTC.isoformat()
    assert parsed["airgapSafe"] is True
    assert parsed["summary"]["totalFindings"] == 0
    assert parsed["summary"]["collectionErrors"] == 0
    assert "fluxResources" in parsed
    assert "argocdApplications" not in parsed


def test_diag_bundle_cli_exits_2_when_cluster_unreachable(tmp_path: Path) -> None:
    def _failing_runner(_args: Sequence[str], _timeout: int) -> CommandResult:
        return CommandResult(1, "", "Unable to connect to the server: dial tcp 127.0.0.1:6443: connect refused")

    out_file = tmp_path / "diag-fail.json"
    exit_code = main(
        ["--namespace", "integrena-cell", "--output", str(out_file)],
        runner=_failing_runner,
        clock=_fixed_clock,
    )
    assert exit_code == 2
    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    assert parsed["summary"]["collectionErrors"] > 0
    assert any(f["category"] == "collection-error" for f in parsed["findings"])


def test_collect_diagnostic_bundle_ignores_clean_succeeded_job_pods_but_flags_retried_oom() -> None:
    def _job_runner(args: Sequence[str], _timeout: int) -> CommandResult:
        cmd = " ".join(args)
        if "get pods -n integrena-cell" in cmd:
            return CommandResult(
                0,
                json.dumps(
                    {
                        "items": [
                            {
                                "metadata": {"name": "cell-db-migrator-9-ok"},
                                "status": {
                                    "phase": "Succeeded",
                                    "containerStatuses": [
                                        {
                                            "name": "migrator",
                                            "ready": False,
                                            "restartCount": 0,
                                            "state": {"terminated": {"reason": "Completed", "exitCode": 0}},
                                        }
                                    ],
                                },
                            },
                            {
                                "metadata": {"name": "cell-db-maintenance-retried"},
                                "status": {
                                    "phase": "Succeeded",
                                    "containerStatuses": [
                                        {
                                            "name": "db-maintenance",
                                            "ready": False,
                                            "restartCount": 1,
                                            "state": {"terminated": {"reason": "Completed", "exitCode": 0}},
                                            "lastState": {"terminated": {"reason": "OOMKilled", "exitCode": 137}},
                                        }
                                    ],
                                },
                            },
                        ]
                    }
                ),
                "",
            )
        return CommandResult(0, json.dumps({"items": []}), "")

    bundle = collect_diagnostic_bundle(["integrena-cell"], runner=_job_runner, clock=_fixed_clock)
    summary = bundle["summary"]
    assert isinstance(summary, dict)
    assert summary["totalFindings"] == 1
    assert summary["criticalFindings"] == 1
    findings = bundle["findings"]
    assert isinstance(findings, list)
    assert findings[0]["resource"] == "pod/integrena-cell/cell-db-maintenance-retried:db-maintenance"
    assert findings[0]["category"] == "oomkilled"


def test_collect_diagnostic_bundle_classifies_flux_crd_findings() -> None:
    def _flux_runner(args: Sequence[str], _timeout: int) -> CommandResult:
        cmd = " ".join(args)
        if "get ocirepositories.source.toolkit.fluxcd.io -n flux-system" in cmd:
            return CommandResult(
                0,
                json.dumps(
                    {
                        "items": [
                            {
                                "metadata": {"name": "cell-prod-config"},
                                "spec": {"suspend": False},
                                "status": {
                                    "conditions": [
                                        {
                                            "type": "SourceVerified",
                                            "status": "False",
                                            "reason": "VerificationError",
                                            "message": "cosign signature mismatch",
                                        }
                                    ]
                                },
                            }
                        ]
                    }
                ),
                "",
            )
        if "get helmreleases.helm.toolkit.fluxcd.io -n integrena-cell" in cmd:
            return CommandResult(
                0,
                json.dumps(
                    {
                        "items": [
                            {
                                "metadata": {"name": "integrena-cell"},
                                "spec": {"suspend": True},
                                "status": {
                                    "conditions": [
                                        {
                                            "type": "Ready",
                                            "status": "False",
                                            "reason": "UpgradeFailed",
                                            "message": "Helm upgrade rolled back",
                                        }
                                    ]
                                },
                            }
                        ]
                    }
                ),
                "",
            )
        return CommandResult(0, json.dumps({"items": []}), "")

    bundle = collect_diagnostic_bundle(["integrena-cell"], runner=_flux_runner, clock=_fixed_clock)
    findings = bundle["findings"]
    assert isinstance(findings, list)
    categories = {f["category"] for f in findings if isinstance(f, dict)}
    assert {"flux-source-unverified", "flux-reconcile-failed", "flux-suspended"} == categories
