"""Read-only kubectl execution, JSON field parsing, and shared forensic enums."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from scripts.ops._scrubbing import scrub_text

DEFAULT_LOG_TAIL_LINES = 50
DEFAULT_COMMAND_TIMEOUT_SECONDS = 15

KUBECTL_BIN = "kubectl"
PHASE_RUNNING = "Running"
PHASE_SUCCEEDED = "Succeeded"
PVC_PHASE_BOUND = "Bound"
CONDITION_READY = "Ready"
CONDITION_SOURCE_VERIFIED = "SourceVerified"
CONDITION_TRUE = "True"
CONDITION_FALSE = "False"
REASON_CRASH_LOOP = "CrashLoopBackOff"
REASON_OOM_KILLED = "OOMKilled"

UNHEALTHY_WAITING_REASONS: frozenset[str] = frozenset(
    {
        REASON_CRASH_LOOP,
        "ImagePullBackOff",
        "ErrImagePull",
        "CreateContainerConfigError",
    }
)
UNHEALTHY_TERMINATED_REASONS: frozenset[str] = frozenset({REASON_OOM_KILLED, "Error"})


class FindingSeverity(StrEnum):
    """Normalized severity levels for forensic diagnostic findings."""

    CRITICAL = "critical"
    WARNING = "warning"


class FindingCategory(StrEnum):
    """Stable machine-readable finding categories."""

    COLLECTION_ERROR = "collection-error"
    NODE_NOT_READY = "node-not-ready"
    POD_UNHEALTHY = "pod-unhealthy"
    PVC_UNBOUND = "pvc-unbound"
    FLUX_RECONCILE_FAILED = "flux-reconcile-failed"
    FLUX_SOURCE_UNVERIFIED = "flux-source-unverified"
    FLUX_SUSPENDED = "flux-suspended"


class NodePressureCondition(StrEnum):
    """Kubernetes node pressure condition types indicating imminent workload failure."""

    DISK_PRESSURE = "DiskPressure"
    MEMORY_PRESSURE = "MemoryPressure"
    PID_PRESSURE = "PIDPressure"


PRESSURE_CONDITION_VALUES: frozenset[str] = frozenset(item.value for item in NodePressureCondition)


@dataclass(frozen=True)
class CommandResult:
    """Captured stdout, stderr, and exit code from a read-only CLI invocation."""

    returncode: int
    stdout: str
    stderr: str


CommandRunner = Callable[[Sequence[str], int], CommandResult]


def default_command_runner(args: Sequence[str], timeout_seconds: int) -> CommandResult:
    """Execute a read-only subprocess safely without invoking a shell."""
    try:
        completed = subprocess.run(
            list(args),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except FileNotFoundError:
        return CommandResult(returncode=127, stdout="", stderr=f"binary not found: {args[0]}")
    except subprocess.TimeoutExpired:
        return CommandResult(returncode=124, stdout="", stderr=f"command timed out after {timeout_seconds}s")
    return CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def kubectl_json(
    runner: CommandRunner,
    kubectl_args: Sequence[str],
    *,
    context: str | None = None,
    timeout_seconds: int = DEFAULT_COMMAND_TIMEOUT_SECONDS,
) -> tuple[dict[str, object] | None, str | None]:
    """Run a read-only kubectl JSON query and return the parsed object or a scrubbed error."""
    cmd = [KUBECTL_BIN]
    if context:
        cmd.extend(["--context", context])
    cmd.extend(kubectl_args)
    cmd.extend(["-o", "json"])
    result = runner(cmd, timeout_seconds)
    if result.returncode != 0:
        return None, scrub_text(result.stderr.strip() or f"{KUBECTL_BIN} exited with {result.returncode}")
    try:
        parsed: object = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON from {KUBECTL_BIN}: {exc.msg}"
    if not isinstance(parsed, dict):
        return None, f"unexpected non-object JSON payload from {KUBECTL_BIN}"
    return parsed, None


def as_dict_list(value: object) -> list[dict[str, object]]:
    """Extract only dictionary elements from a list-like JSON value."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def str_field(mapping: dict[str, object], key: str, default: str = "") -> str:
    """Read a string field from a JSON mapping with a safe fallback."""
    val = mapping.get(key)
    return val if isinstance(val, str) else default


def int_field(mapping: dict[str, object], key: str, default: int = 0) -> int:
    """Read a non-boolean integer field from a JSON mapping with a safe fallback."""
    val = mapping.get(key)
    return val if isinstance(val, int) and not isinstance(val, bool) else default
