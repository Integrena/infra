"""Read-only Kubernetes forensic collectors with fail-closed error tracking."""

from __future__ import annotations

from collections.abc import Sequence

from scripts.ops._kubectl import (
    CONDITION_READY,
    CONDITION_TRUE,
    DEFAULT_COMMAND_TIMEOUT_SECONDS,
    KUBECTL_BIN,
    PHASE_RUNNING,
    PHASE_SUCCEEDED,
    PRESSURE_CONDITION_VALUES,
    PVC_PHASE_BOUND,
    REASON_CRASH_LOOP,
    REASON_OOM_KILLED,
    UNHEALTHY_TERMINATED_REASONS,
    UNHEALTHY_WAITING_REASONS,
    CommandRunner,
    FindingCategory,
    FindingSeverity,
    as_dict_list,
    int_field,
    kubectl_json,
    str_field,
)
from scripts.ops._scrubbing import scrub_text


def _record_collection_error(
    scope: str,
    resource: str,
    message: str,
    findings: list[dict[str, str]],
    collection_errors: list[str],
) -> None:
    collection_errors.append(f"{scope}: {message}")
    findings.append(
        {
            "severity": FindingSeverity.CRITICAL.value,
            "category": FindingCategory.COLLECTION_ERROR.value,
            "resource": resource,
            "summary": f"Failed to collect {scope}: {message}",
        }
    )


def collect_node_pressure(
    runner: CommandRunner,
    *,
    context: str | None,
    findings: list[dict[str, str]],
    collection_errors: list[str],
) -> dict[str, object]:
    """Inspect cluster node Ready state and Disk/Memory/PID pressure conditions."""
    raw, err = kubectl_json(runner, ["get", "nodes"], context=context)
    if err is not None or raw is None:
        msg = err or "failed to fetch nodes"
        _record_collection_error("nodes", "cluster/nodes", msg, findings, collection_errors)
        return {"error": msg, "nodes": []}

    nodes_summary: list[dict[str, object]] = []
    for item in as_dict_list(raw.get("items")):
        meta = item.get("metadata")
        status = item.get("status")
        if not isinstance(meta, dict) or not isinstance(status, dict):
            continue
        node_name = str_field(meta, "name", "unknown")
        pressure_flags: list[str] = []
        ready_status = "Unknown"
        for cond in as_dict_list(status.get("conditions")):
            ctype = str_field(cond, "type")
            cstatus = str_field(cond, "status")
            if ctype == CONDITION_READY:
                ready_status = cstatus
                if cstatus != CONDITION_TRUE:
                    findings.append(
                        {
                            "severity": FindingSeverity.CRITICAL.value,
                            "category": FindingCategory.NODE_NOT_READY.value,
                            "resource": f"node/{node_name}",
                            "summary": f"Node {node_name} Ready={cstatus} ({str_field(cond, 'reason')})",
                        }
                    )
            elif ctype in PRESSURE_CONDITION_VALUES and cstatus == CONDITION_TRUE:
                pressure_flags.append(ctype)
                findings.append(
                    {
                        "severity": FindingSeverity.CRITICAL.value,
                        "category": f"node-{ctype.lower()}",
                        "resource": f"node/{node_name}",
                        "summary": f"Node {node_name} reports {ctype}=True: {str_field(cond, 'message')}",
                    }
                )
        nodes_summary.append({"name": node_name, "ready": ready_status, "pressureConditions": pressure_flags})
    return {"nodes": nodes_summary}


def _inspect_container_status(
    runner: CommandRunner,
    namespace: str,
    pod_name: str,
    phase: str,
    cstatus: dict[str, object],
    *,
    context: str | None,
    tail_lines: int,
    findings: list[dict[str, str]],
) -> dict[str, object] | None:
    cname = str_field(cstatus, "name", "unknown")
    restarts = int_field(cstatus, "restartCount", 0)
    ready = bool(cstatus.get("ready", False))
    state = cstatus.get("state")
    last_state = cstatus.get("lastState")

    waiting_reason = (
        str_field(state["waiting"], "reason")
        if isinstance(state, dict) and isinstance(state.get("waiting"), dict)
        else ""
    )
    terminated_reason = ""
    exit_code: int | None = None
    if isinstance(last_state, dict) and isinstance(last_state.get("terminated"), dict):
        term = last_state["terminated"]
        terminated_reason = str_field(term, "reason")
        raw_code = term.get("exitCode")
        if isinstance(raw_code, int) and not isinstance(raw_code, bool):
            exit_code = raw_code

    is_unhealthy = (
        (phase != PHASE_SUCCEEDED and not ready)
        or restarts > 0
        or waiting_reason in UNHEALTHY_WAITING_REASONS
        or terminated_reason in UNHEALTHY_TERMINATED_REASONS
    )
    if not is_unhealthy:
        return None

    log_cmd = [KUBECTL_BIN]
    if context:
        log_cmd.extend(["--context", context])
    log_cmd.extend(["logs", "-n", namespace, pod_name, "-c", cname, f"--tail={tail_lines}"])
    if restarts > 0 or terminated_reason:
        log_cmd.append("--previous")
    log_res = runner(log_cmd, DEFAULT_COMMAND_TIMEOUT_SECONDS)
    log_tail = scrub_text(log_res.stdout.strip()) if log_res.returncode == 0 else ""

    severity = (
        FindingSeverity.CRITICAL
        if (waiting_reason == REASON_CRASH_LOOP or terminated_reason == REASON_OOM_KILLED)
        else FindingSeverity.WARNING
    )
    findings.append(
        {
            "severity": severity.value,
            "category": (waiting_reason or terminated_reason or FindingCategory.POD_UNHEALTHY.value).lower(),
            "resource": f"pod/{namespace}/{pod_name}:{cname}",
            "summary": (
                f"Pod {namespace}/{pod_name} container '{cname}' phase={phase} restarts={restarts} "
                f"waiting={waiting_reason or 'none'} lastTerminated={terminated_reason or 'none'}"
            ),
        }
    )
    return {
        "container": cname,
        "ready": ready,
        "restartCount": restarts,
        "waitingReason": waiting_reason,
        "lastTerminatedReason": terminated_reason,
        "lastExitCode": exit_code,
        "logTail": log_tail,
    }


def collect_unhealthy_pods(
    runner: CommandRunner,
    namespaces: Sequence[str],
    *,
    context: str | None,
    tail_lines: int,
    findings: list[dict[str, str]],
    collection_errors: list[str],
) -> dict[str, object]:
    """Capture non-ready, restarting, CrashLoopBackOff, and OOMKilled pods with previous log tails."""
    unhealthy_pods: list[dict[str, object]] = []
    errors: dict[str, str] = {}
    for ns in namespaces:
        raw, err = kubectl_json(runner, ["get", "pods", "-n", ns], context=context)
        if err is not None or raw is None:
            msg = err or "failed to fetch pods"
            errors[ns] = msg
            _record_collection_error(f"pods/{ns}", f"namespace/{ns}", msg, findings, collection_errors)
            continue

        for item in as_dict_list(raw.get("items")):
            meta = item.get("metadata")
            status = item.get("status")
            if not isinstance(meta, dict) or not isinstance(status, dict):
                continue
            pod_name = str_field(meta, "name", "unknown")
            phase = str_field(status, "phase", "Unknown")
            all_statuses = [
                *as_dict_list(status.get("initContainerStatuses")),
                *as_dict_list(status.get("containerStatuses")),
            ]
            problem_containers = [
                detail
                for cstatus in all_statuses
                if (
                    detail := _inspect_container_status(
                        runner,
                        ns,
                        pod_name,
                        phase,
                        cstatus,
                        context=context,
                        tail_lines=tail_lines,
                        findings=findings,
                    )
                )
                is not None
            ]
            if phase not in (PHASE_RUNNING, PHASE_SUCCEEDED) or problem_containers:
                unhealthy_pods.append(
                    {"namespace": ns, "pod": pod_name, "phase": phase, "containers": problem_containers}
                )

    result: dict[str, object] = {"unhealthyPods": unhealthy_pods}
    if errors:
        result["errors"] = errors
    return result


def collect_warning_events(
    runner: CommandRunner,
    namespaces: Sequence[str],
    *,
    context: str | None,
    findings: list[dict[str, str]],
    collection_errors: list[str],
) -> dict[str, object]:
    """Collect Kubernetes Warning events across target namespaces."""
    events: list[dict[str, object]] = []
    errors: dict[str, str] = {}
    for ns in namespaces:
        raw, err = kubectl_json(
            runner,
            ["get", "events", "-n", ns, "--field-selector", "type=Warning"],
            context=context,
        )
        if err is not None or raw is None:
            msg = err or "failed to fetch warning events"
            errors[ns] = msg
            _record_collection_error(f"events/{ns}", f"namespace/{ns}", msg, findings, collection_errors)
            continue
        for item in as_dict_list(raw.get("items")):
            involved = item.get("involvedObject")
            inv_kind = str_field(involved, "kind") if isinstance(involved, dict) else ""
            inv_name = str_field(involved, "name") if isinstance(involved, dict) else ""
            events.append(
                {
                    "namespace": ns,
                    "reason": str_field(item, "reason"),
                    "object": f"{inv_kind}/{inv_name}" if inv_kind else inv_name,
                    "count": int_field(item, "count", 1),
                    "lastTimestamp": str_field(item, "lastTimestamp") or str_field(item, "eventTime"),
                    "message": scrub_text(str_field(item, "message")),
                }
            )
    result: dict[str, object] = {"warningEvents": events}
    if errors:
        result["errors"] = errors
    return result


def collect_pvcs(
    runner: CommandRunner,
    namespaces: Sequence[str],
    *,
    context: str | None,
    findings: list[dict[str, str]],
    collection_errors: list[str],
) -> dict[str, object]:
    """Collect PersistentVolumeClaim status and flag any non-Bound claims or query errors."""
    pvcs: list[dict[str, object]] = []
    errors: dict[str, str] = {}
    for ns in namespaces:
        raw, err = kubectl_json(runner, ["get", "pvc", "-n", ns], context=context)
        if err is not None or raw is None:
            msg = err or "failed to fetch pvcs"
            errors[ns] = msg
            _record_collection_error(f"pvcs/{ns}", f"namespace/{ns}", msg, findings, collection_errors)
            continue
        for item in as_dict_list(raw.get("items")):
            meta = item.get("metadata")
            status = item.get("status")
            if not isinstance(meta, dict) or not isinstance(status, dict):
                continue
            name = str_field(meta, "name", "unknown")
            phase = str_field(status, "phase", "Unknown")
            capacity = status.get("capacity")
            storage = str_field(capacity, "storage") if isinstance(capacity, dict) else ""
            pvcs.append({"namespace": ns, "name": name, "phase": phase, "capacity": storage})
            if phase != PVC_PHASE_BOUND:
                findings.append(
                    {
                        "severity": FindingSeverity.CRITICAL.value,
                        "category": FindingCategory.PVC_UNBOUND.value,
                        "resource": f"pvc/{ns}/{name}",
                        "summary": f"PVC {ns}/{name} is in phase={phase} (expected {PVC_PHASE_BOUND})",
                    }
                )
    result: dict[str, object] = {"pvcs": pvcs}
    if errors:
        result["errors"] = errors
    return result


def collect_optional_crd_status(
    runner: CommandRunner,
    resource: str,
    namespaces: Sequence[str],
    *,
    context: str | None,
) -> list[dict[str, object]]:
    """Best-effort collection for optional L3 CRDs (cert-manager, Flux CD) that may be disabled on T1 cells."""
    items_out: list[dict[str, object]] = []
    for ns in namespaces:
        raw, err = kubectl_json(runner, ["get", resource, "-n", ns], context=context)
        if err is not None or raw is None:
            continue
        for item in as_dict_list(raw.get("items")):
            meta = item.get("metadata")
            spec = item.get("spec")
            status = item.get("status")
            if not isinstance(meta, dict):
                continue
            items_out.append(
                {
                    "namespace": ns,
                    "name": str_field(meta, "name", "unknown"),
                    "suspended": bool(spec.get("suspend", False)) if isinstance(spec, dict) else False,
                    "status": status if isinstance(status, dict) else {},
                }
            )
    return items_out
