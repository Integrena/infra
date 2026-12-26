"""Idempotent OpenObserve v8 dashboard provisioner for Integrena Utility Cells."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from observability.provisioner.openobserve_dashboard_compiler import discover_and_compile_dashboards
from observability.provisioner.openobserve_http import (
    OpenObserveConnectionConfig,
    OpenObserveHttpTransport,
    ProvisionAction,
    UrllibOpenObserveTransport,
    encode_path_segment,
    raise_for_status,
)

_OBS_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DASHBOARDS_DIR = _OBS_ROOT / "specs" / "dashboards"
_DASHBOARD_VERSIONS = ("v8", "v7", "v6", "v5", "v4", "v3", "v2", "v1")


@dataclass(frozen=True)
class ProvisionOutcome:
    """Result of provisioning one compiled dashboard against OpenObserve."""

    title: str
    action: ProvisionAction
    dashboard_id: str


@dataclass(frozen=True)
class ExistingDashboardMeta:
    """Metadata preserved for optimistic-locking dashboard updates in OpenObserve."""

    dashboard_id: str
    hash_value: str | None = None
    owner: str | None = None
    created: str | None = None


def _extract_existing_dashboards(payload: object) -> dict[str, ExistingDashboardMeta]:
    """Map existing OpenObserve dashboard title -> ExistingDashboardMeta."""
    if not isinstance(payload, dict):
        return {}
    raw_list = payload.get("dashboards")
    if not isinstance(raw_list, list):
        return {}
    mapping: dict[str, ExistingDashboardMeta] = {}
    for entry in raw_list:
        if not isinstance(entry, dict):
            continue
        raw_hash = entry.get("hash")
        hash_value = str(raw_hash) if isinstance(raw_hash, str) and raw_hash else None
        for version_key in _DASHBOARD_VERSIONS:
            doc = entry.get(version_key)
            if isinstance(doc, dict):
                title = doc.get("title")
                dashboard_id = doc.get("dashboardId")
                owner = doc.get("owner")
                created = doc.get("created")
                if isinstance(title, str) and isinstance(dashboard_id, str) and title:
                    mapping[title] = ExistingDashboardMeta(
                        dashboard_id=dashboard_id,
                        hash_value=hash_value,
                        owner=owner if isinstance(owner, str) else None,
                        created=created if isinstance(created, str) else None,
                    )
                break
    return mapping


def _extract_created_dashboard_id(created_body: object) -> str:
    if not isinstance(created_body, dict):
        return ""
    v8 = created_body.get("v8")
    if isinstance(v8, dict) and isinstance(v8.get("dashboardId"), str):
        return str(v8["dashboardId"])
    if isinstance(created_body.get("dashboardId"), str):
        return str(created_body["dashboardId"])
    return ""


def provision_dashboards(
    config: OpenObserveConnectionConfig,
    *,
    dashboards_dir: Path = DEFAULT_DASHBOARDS_DIR,
    transport: OpenObserveHttpTransport | None = None,
) -> list[ProvisionOutcome]:
    """Create or update all compiled dashboards under ``dashboards_dir`` against OpenObserve."""
    dashboards = discover_and_compile_dashboards(dashboards_dir)
    headers = config.default_headers()
    base_endpoint = f"{config.base_url}/api/{config.encoded_org()}/dashboards"
    http = transport or UrllibOpenObserveTransport()

    list_resp = http.request("GET", base_endpoint, headers=headers)
    raise_for_status("GET", base_endpoint, list_resp)
    existing = _extract_existing_dashboards(list_resp.body)

    outcomes: list[ProvisionOutcome] = []
    for dashboard in dashboards:
        title = str(dashboard.get("title", "")).strip()
        if not title:
            raise ValueError("Compiled dashboard missing non-empty 'title'.")

        existing_meta = existing.get(title)
        if existing_meta is not None:
            payload: dict[str, object] = {**dashboard, "dashboardId": existing_meta.dashboard_id}
            if existing_meta.owner is not None:
                payload["owner"] = existing_meta.owner
            if existing_meta.created is not None:
                payload["created"] = existing_meta.created
            query_params = {"hash": existing_meta.hash_value} if existing_meta.hash_value is not None else None
            update_url = f"{base_endpoint}/{encode_path_segment(existing_meta.dashboard_id)}"
            resp = http.request("PUT", update_url, headers=headers, params=query_params, json_body=payload)
            raise_for_status("PUT", update_url, resp)
            outcomes.append(
                ProvisionOutcome(
                    title=title,
                    action=ProvisionAction.UPDATED,
                    dashboard_id=existing_meta.dashboard_id,
                )
            )
        else:
            resp = http.request("POST", base_endpoint, headers=headers, json_body=dashboard)
            raise_for_status("POST", base_endpoint, resp)
            outcomes.append(
                ProvisionOutcome(
                    title=title,
                    action=ProvisionAction.CREATED,
                    dashboard_id=_extract_created_dashboard_id(resp.body),
                )
            )
    return outcomes


def main() -> int:
    config = OpenObserveConnectionConfig.from_env()
    outcomes = provision_dashboards(config)
    for outcome in outcomes:
        sys.stdout.write(f"[openobserve] {outcome.action.value}: {outcome.title} (id={outcome.dashboard_id})\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
