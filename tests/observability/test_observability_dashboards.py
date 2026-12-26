"""Layer-1 contract, 192-column layout, and idempotency tests for OpenObserve dashboards."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from _obs_test_helpers import FakeHttpTransport

from observability.provisioner.openobserve_dashboard_compiler import (
    CHART_PANEL_HEIGHT,
    KPI_PANEL_HEIGHT,
    OPENOBSERVE_CANVAS_COLUMNS,
    discover_and_compile_dashboards,
)
from observability.provisioner.openobserve_http import (
    HttpResponse,
    OpenObserveConnectionConfig,
    UrllibOpenObserveTransport,
)
from observability.provisioner.provision_openobserve_dashboards import (
    DEFAULT_DASHBOARDS_DIR,
    provision_dashboards,
)

EXPECTED_TABS = (
    "Overview",
    "Kafka & Redpanda",
    "PostgreSQL",
    "ClickHouse",
    "Temporal",
    "Storage & Ingress",
    "Keycloak & API",
    "K8s & Crash Forensics",
)
EXPECTED_VARIABLES = ("service_instance_id", "host_name", "topic")


def test_compiled_dashboard_declares_required_tabs_with_filters() -> None:
    dashboards = discover_and_compile_dashboards(DEFAULT_DASHBOARDS_DIR)
    assert len(dashboards) == 1

    cell_dashboard = dashboards[0]
    assert cell_dashboard.get("version") == 8
    raw_tabs = cell_dashboard.get("tabs")
    assert isinstance(raw_tabs, list)

    tab_names = [str(tab["name"]) for tab in raw_tabs if isinstance(tab, dict) and "name" in tab]
    assert tuple(tab_names) == EXPECTED_TABS

    variables_block = cell_dashboard.get("variables")
    assert isinstance(variables_block, dict)
    var_list = variables_block.get("list")
    assert isinstance(var_list, list)
    var_names = {str(v["name"]) for v in var_list if isinstance(v, dict) and "name" in v}
    assert set(EXPECTED_VARIABLES).issubset(var_names)


def test_compiled_dashboard_fills_192_column_rows_without_overlap() -> None:
    dashboards = discover_and_compile_dashboards(DEFAULT_DASHBOARDS_DIR)
    raw_tabs = dashboards[0]["tabs"]
    assert isinstance(raw_tabs, list)

    seen_ids: set[str] = set()
    for tab in raw_tabs:
        assert isinstance(tab, dict)
        panels = tab["panels"]
        assert isinstance(panels, list) and len(panels) >= 2
        row_widths: dict[int, int] = {}
        for panel in panels:
            assert isinstance(panel, dict)
            panel_id = str(panel["id"])
            assert panel_id not in seen_ids, f"Duplicate panel id: {panel_id}"
            seen_ids.add(panel_id)

            layout = panel["layout"]
            assert isinstance(layout, dict)
            x = int(layout["x"])
            y = int(layout["y"])
            w = int(layout["w"])
            h = int(layout["h"])
            assert x >= 0 and x + w <= OPENOBSERVE_CANVAS_COLUMNS
            expected_h = KPI_PANEL_HEIGHT if panel["type"] == "metric" else CHART_PANEL_HEIGHT
            assert h == expected_h
            row_widths[y] = row_widths.get(y, 0) + w

        for row_y, total_w in row_widths.items():
            assert total_w == OPENOBSERVE_CANVAS_COLUMNS, (
                f"Tab '{tab['name']}' row y={row_y} spans {total_w} cols "
                f"(expected full {OPENOBSERVE_CANVAS_COLUMNS} cols)"
            )


def test_provision_dashboards_creates_when_missing(tmp_path: Path) -> None:
    sample = {"version": 8, "title": "Test Infra", "tabs": []}
    (tmp_path / "test.json").write_text(json.dumps(sample), encoding="utf-8")

    requests_seen: list[tuple[str, str]] = []

    def _handler(
        method: str,
        path: str,
        _params: Mapping[str, str] | None,
        _body: object | None,
    ) -> HttpResponse:
        requests_seen.append((method, path))
        if method == "GET":
            return HttpResponse(200, {"dashboards": []})
        if method == "POST":
            return HttpResponse(200, {"v8": {"dashboardId": "dash_123"}})
        return HttpResponse(405, {})

    config = OpenObserveConnectionConfig(
        base_url="http://openobserve.test:5080",
        org="default",
        username="root@test.local",
        password="secret",
    )
    outcomes = provision_dashboards(config, dashboards_dir=tmp_path, transport=FakeHttpTransport(_handler))

    assert len(outcomes) == 1
    assert outcomes[0].action == "created"
    assert outcomes[0].dashboard_id == "dash_123"
    assert requests_seen == [
        ("GET", "/api/default/dashboards"),
        ("POST", "/api/default/dashboards"),
    ]


def test_provision_dashboards_updates_with_optimistic_hash(tmp_path: Path) -> None:
    sample = {"version": 8, "title": "Test Infra", "tabs": []}
    (tmp_path / "test.json").write_text(json.dumps(sample), encoding="utf-8")

    requests_seen: list[tuple[str, str, str | None]] = []
    put_bodies: list[dict[str, object]] = []

    def _handler(
        method: str,
        path: str,
        params: Mapping[str, str] | None,
        body: object | None,
    ) -> HttpResponse:
        requests_seen.append((method, path, None if params is None else params.get("hash")))
        if method == "GET":
            return HttpResponse(
                200,
                {
                    "dashboards": [
                        {
                            "hash": "abc123",
                            "v8": {
                                "title": "Test Infra",
                                "dashboardId": "dash_existing",
                                "owner": "root@test.local",
                                "created": "2026-12-22T00:00:00Z",
                            },
                        }
                    ]
                },
            )
        if method == "PUT":
            assert isinstance(body, dict)
            put_bodies.append(body)
            return HttpResponse(200, {"v8": {"dashboardId": "dash_existing"}})
        return HttpResponse(405, {})

    config = OpenObserveConnectionConfig(
        base_url="http://openobserve.test:5080",
        org="default",
        username="root@test.local",
        password="secret",
    )
    outcomes = provision_dashboards(config, dashboards_dir=tmp_path, transport=FakeHttpTransport(_handler))

    assert len(outcomes) == 1
    assert outcomes[0].action == "updated"
    assert outcomes[0].dashboard_id == "dash_existing"
    assert put_bodies[0]["owner"] == "root@test.local"
    assert requests_seen == [
        ("GET", "/api/default/dashboards", None),
        ("PUT", "/api/default/dashboards/dash_existing", "abc123"),
    ]


def test_urllib_transport_rejects_non_http_url_schemes() -> None:
    transport = UrllibOpenObserveTransport()
    with pytest.raises(ValueError, match="Unsupported OpenObserve URL scheme"):
        transport.request("GET", "file:///etc/passwd", headers={"Authorization": "Basic x"})


def test_connection_config_fails_closed_for_non_local_missing_credentials() -> None:
    with pytest.raises(ValueError, match="ZO_ROOT_USER_EMAIL and ZO_ROOT_USER_PASSWORD are required"):
        OpenObserveConnectionConfig.from_env({"OPENOBSERVE_URL": "https://obs.utility.internal:5080"})

    local_cfg = OpenObserveConnectionConfig.from_env({})
    assert local_cfg.base_url == "http://127.0.0.1:5080"
    assert local_cfg.username == "root@integrena.local"
