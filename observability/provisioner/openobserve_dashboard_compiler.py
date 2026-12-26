"""Pure compiler turning modular per-component dashboard specs into OpenObserve v8 JSON.

Enforces OpenObserve's native 192-column full-width grid and standard chart heights
so every tab renders edge-to-edge with zero manual x/y coordinate boilerplate.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType

from observability.provisioner._spec_parsing import load_json_object, require_non_empty_str
from observability.provisioner.openobserve_http import StreamType

OPENOBSERVE_DASHBOARD_VERSION = 8
OPENOBSERVE_CANVAS_COLUMNS = 192
KPI_PANEL_HEIGHT = 7
CHART_PANEL_HEIGHT = 16

_MANIFEST_FILENAME = "manifest.json"
_TABS_DIRNAME = "tabs"
_DEFAULT_STREAM = "default"
_QUERY_TYPE_PROMQL = "promql"


class PanelType(StrEnum):
    """Supported OpenObserve dashboard panel visualizations."""

    METRIC = "metric"
    LINE = "line"


class PanelSpan(StrEnum):
    """Declarative horizontal grid spans mapped onto OpenObserve's 192-column canvas."""

    QUARTER = "quarter"
    THIRD = "third"
    HALF = "half"
    FULL = "full"


class PanelUnit(StrEnum):
    """Supported OpenObserve v8 display units."""

    NUMBERS = "numbers"
    BYTES = "bytes"
    MILLISECONDS = "milliseconds"
    SECONDS = "seconds"
    PERCENT = "percent"


SPAN_TO_COLUMNS: MappingProxyType[PanelSpan, int] = MappingProxyType(
    {
        PanelSpan.QUARTER: 48,
        PanelSpan.THIRD: 64,
        PanelSpan.HALF: 96,
        PanelSpan.FULL: OPENOBSERVE_CANVAS_COLUMNS,
    }
)

PANEL_TYPE_DEFAULT_HEIGHT: MappingProxyType[PanelType, int] = MappingProxyType(
    {
        PanelType.METRIC: KPI_PANEL_HEIGHT,
        PanelType.LINE: CHART_PANEL_HEIGHT,
    }
)


def _compile_variable(raw: dict[str, object], context: str) -> dict[str, object]:
    name = require_non_empty_str(raw, "name", context)
    label = require_non_empty_str(raw, "label", context)
    stream = require_non_empty_str(raw, "stream", context)
    field = require_non_empty_str(raw, "field", context)
    return {
        "type": "query_values",
        "name": name,
        "label": label,
        "query_data": {
            "stream_type": StreamType.METRICS.value,
            "stream": stream,
            "field": field,
            "max_record_size": 100,
            "filter": [],
        },
        "value": "",
        "options": [],
        "multiSelect": True,
        "selectAllValueForMultiSelect": "all",
        "scope": "global",
    }


def _compile_query(raw: dict[str, object], context: str) -> dict[str, object]:
    expr = require_non_empty_str(raw, "query", context)
    raw_legend = raw.get("legend", "")
    legend = raw_legend if isinstance(raw_legend, str) else ""
    return {
        "query": expr,
        "vrlFunctionQuery": "",
        "customQuery": True,
        "fields": {
            "stream": _DEFAULT_STREAM,
            "stream_type": StreamType.METRICS.value,
            "x": [],
            "y": [],
            "z": [],
            "breakdown": [],
            "filter": {
                "filterType": "group",
                "logicalOperator": "AND",
                "conditions": [],
            },
        },
        "config": {"promql_legend": legend},
    }


def _compile_drilldown(raw_panel: dict[str, object], context: str) -> list[dict[str, object]]:
    raw_drill = raw_panel.get("drilldownLogs")
    if raw_drill is None:
        return []
    if not isinstance(raw_drill, dict):
        raise TypeError(f"{context} field 'drilldownLogs' must be an object.")
    name = require_non_empty_str(raw_drill, "name", f"{context}.drilldownLogs")
    sql = require_non_empty_str(raw_drill, "sql", f"{context}.drilldownLogs")
    return [
        {
            "name": name,
            "type": StreamType.LOGS.value,
            "targetBlank": True,
            "findBy": "name",
            "data": {
                "url": "",
                "folder": "",
                "dashboard": "",
                "tab": "",
                "passAllVariables": True,
                "variables": [],
                "logsMode": "custom",
                "logsQuery": sql,
            },
        }
    ]


def _compile_tab(raw_tab: dict[str, object], context: str) -> dict[str, object]:
    tab_id = require_non_empty_str(raw_tab, "tabId", context)
    tab_name = require_non_empty_str(raw_tab, "name", context)
    raw_panels = raw_tab.get("panels")
    if not isinstance(raw_panels, list) or not raw_panels:
        raise ValueError(f"{context} must declare a non-empty 'panels' list.")

    compiled_panels: list[dict[str, object]] = []
    cursor_x = 0
    cursor_y = 0
    row_height = 0

    for idx, item in enumerate(raw_panels):
        panel_ctx = f"{context}.panels[{idx}]"
        if not isinstance(item, dict):
            raise TypeError(f"{panel_ctx} must be a JSON object.")

        panel_id = require_non_empty_str(item, "id", panel_ctx)
        title = require_non_empty_str(item, "title", panel_ctx)
        raw_desc = item.get("description", "")
        description = raw_desc if isinstance(raw_desc, str) else ""
        panel_type = PanelType(require_non_empty_str(item, "type", panel_ctx))
        panel_span = PanelSpan(require_non_empty_str(item, "span", panel_ctx))
        panel_unit = PanelUnit(require_non_empty_str(item, "unit", panel_ctx))

        width = SPAN_TO_COLUMNS[panel_span]
        height = PANEL_TYPE_DEFAULT_HEIGHT[panel_type]
        if cursor_x + width > OPENOBSERVE_CANVAS_COLUMNS:
            cursor_x = 0
            cursor_y += row_height
            row_height = 0

        raw_queries = item.get("queries")
        if not isinstance(raw_queries, list) or not raw_queries:
            raise ValueError(f"{panel_ctx} must declare at least one query.")
        queries = [
            _compile_query(q, f"{panel_ctx}.queries[{q_idx}]")
            for q_idx, q in enumerate(raw_queries)
            if isinstance(q, dict)
        ]
        if len(queries) != len(raw_queries):
            raise ValueError(f"{panel_ctx}.queries entries must be JSON objects.")

        compiled_panels.append(
            {
                "id": panel_id,
                "type": panel_type.value,
                "title": title,
                "description": description,
                "config": {
                    "show_legends": panel_type is PanelType.LINE,
                    "legends_position": "bottom",
                    "unit": panel_unit.value,
                    "base_map": None,
                    "map_view": None,
                    "drilldown": _compile_drilldown(item, panel_ctx),
                },
                "queryType": _QUERY_TYPE_PROMQL,
                "queries": queries,
                "layout": {
                    "x": cursor_x,
                    "y": cursor_y,
                    "w": width,
                    "h": height,
                    "i": idx,
                },
            }
        )
        cursor_x += width
        row_height = max(row_height, height)
        if cursor_x == OPENOBSERVE_CANVAS_COLUMNS:
            cursor_x = 0
            cursor_y += row_height
            row_height = 0

    return {
        "tabId": tab_id,
        "name": tab_name,
        "panels": compiled_panels,
    }


def compile_dashboard_bundle(bundle_dir: Path) -> dict[str, object]:
    """Compile a modular dashboard directory (manifest.json + tabs/*.json) into OpenObserve v8."""
    manifest_path = bundle_dir / _MANIFEST_FILENAME
    manifest = load_json_object(manifest_path)

    title = require_non_empty_str(manifest, "title", str(manifest_path))
    raw_desc = manifest.get("description", "")
    description = raw_desc if isinstance(raw_desc, str) else ""

    raw_vars = manifest.get("variables", [])
    if not isinstance(raw_vars, list):
        raise TypeError(f"{manifest_path} field 'variables' must be a list.")
    compiled_vars = [
        _compile_variable(v, f"{manifest_path}.variables[{idx}]")
        for idx, v in enumerate(raw_vars)
        if isinstance(v, dict)
    ]

    tabs_dir = bundle_dir / _TABS_DIRNAME
    tab_files = sorted(tabs_dir.glob("*.json"))
    if not tab_files:
        raise ValueError(f"Dashboard bundle {bundle_dir} contains no tab specs in {tabs_dir}.")

    compiled_tabs = [_compile_tab(load_json_object(path), str(path)) for path in tab_files]
    return {
        "version": OPENOBSERVE_DASHBOARD_VERSION,
        "title": title,
        "description": description,
        "role": "",
        "tabs": compiled_tabs,
        "variables": {
            "list": compiled_vars,
            "showDynamicFilters": bool(compiled_vars),
        },
    }


def discover_and_compile_dashboards(dashboards_root: Path) -> list[dict[str, object]]:
    """Compile every modular bundle directory and standalone JSON under ``dashboards_root``."""
    compiled: list[dict[str, object]] = []
    bundle_dirs: Sequence[Path] = sorted(
        entry for entry in dashboards_root.iterdir() if entry.is_dir() and (entry / _MANIFEST_FILENAME).is_file()
    )
    for bundle_dir in bundle_dirs:
        compiled.append(compile_dashboard_bundle(bundle_dir))

    for standalone in sorted(dashboards_root.glob("*.json")):
        compiled.append(load_json_object(standalone))

    return compiled
