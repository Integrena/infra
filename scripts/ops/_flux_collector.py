"""Read-only Flux CD v2 CRD collector and finding classifier for diag_bundle."""

from __future__ import annotations

from collections.abc import Sequence

from scripts.ops._collectors import collect_optional_crd_status
from scripts.ops._kubectl import (
    CONDITION_FALSE,
    CONDITION_READY,
    CONDITION_SOURCE_VERIFIED,
    CommandRunner,
    FindingCategory,
    FindingSeverity,
    as_dict_list,
    str_field,
)
from scripts.ops._scrubbing import scrub_text

FLUX_CRD_RESOURCES: tuple[tuple[str, str], ...] = (
    ("helmReleases", "helmreleases.helm.toolkit.fluxcd.io"),
    ("kustomizations", "kustomizations.kustomize.toolkit.fluxcd.io"),
    ("ociRepositories", "ocirepositories.source.toolkit.fluxcd.io"),
    ("gitRepositories", "gitrepositories.source.toolkit.fluxcd.io"),
)


def collect_flux_resources(
    runner: CommandRunner,
    namespaces: Sequence[str],
    *,
    context: str | None,
    findings: list[dict[str, str]],
) -> dict[str, list[dict[str, object]]]:
    """Collect Flux CD v2 reconciliation state and emit typed findings for failures, unverified artifacts, or suspends."""
    collected: dict[str, list[dict[str, object]]] = {}
    for bucket_key, crd_name in FLUX_CRD_RESOURCES:
        entries = collect_optional_crd_status(runner, crd_name, namespaces, context=context)
        collected[bucket_key] = entries
        for entry in entries:
            ns = str_field(entry, "namespace", "unknown")
            name = str_field(entry, "name", "unknown")
            resource_ref = f"{crd_name}/{ns}/{name}"
            if entry.get("suspended") is True:
                findings.append(
                    {
                        "severity": FindingSeverity.WARNING.value,
                        "category": FindingCategory.FLUX_SUSPENDED.value,
                        "resource": resource_ref,
                        "summary": f"Flux resource {resource_ref} is suspended.",
                    }
                )
            status = entry.get("status")
            if not isinstance(status, dict):
                continue
            for cond in as_dict_list(status.get("conditions")):
                ctype = str_field(cond, "type")
                cstatus = str_field(cond, "status")
                if ctype == CONDITION_SOURCE_VERIFIED and cstatus == CONDITION_FALSE:
                    findings.append(
                        {
                            "severity": FindingSeverity.CRITICAL.value,
                            "category": FindingCategory.FLUX_SOURCE_UNVERIFIED.value,
                            "resource": resource_ref,
                            "summary": scrub_text(
                                f"Flux source Cosign/digest verification failed on {resource_ref}: "
                                f"{str_field(cond, 'message')}"
                            ),
                        }
                    )
                elif ctype == CONDITION_READY and cstatus == CONDITION_FALSE:
                    findings.append(
                        {
                            "severity": FindingSeverity.CRITICAL.value,
                            "category": FindingCategory.FLUX_RECONCILE_FAILED.value,
                            "resource": resource_ref,
                            "summary": scrub_text(
                                f"Flux reconciliation Ready=False on {resource_ref} "
                                f"({str_field(cond, 'reason')}): {str_field(cond, 'message')}"
                            ),
                        }
                    )
    return collected
