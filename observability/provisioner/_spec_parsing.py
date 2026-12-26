"""Shared pure JSON spec validation helpers for Observability-as-Code compilers."""

from __future__ import annotations

import json
from pathlib import Path


def load_json_object(path: Path) -> dict[str, object]:
    """Load a UTF-8 JSON file and verify its top-level value is a JSON object."""
    parsed: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise TypeError(f"{path} must contain a JSON object.")
    return parsed


def require_non_empty_str(mapping: dict[str, object], key: str, context: str) -> str:
    """Extract a required non-empty stripped string field from a JSON mapping."""
    raw = mapping.get(key)
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"{context} missing non-empty string field '{key}'.")
    return raw.strip()


def require_number(mapping: dict[str, object], key: str, context: str) -> float:
    """Extract a required numeric (non-boolean int/float) field from a JSON mapping."""
    raw = mapping.get(key)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise TypeError(f"{context} missing numeric field '{key}'.")
    return float(raw)


def require_positive_int(mapping: dict[str, object], key: str, context: str) -> int:
    """Extract a required positive integer (non-boolean) field from a JSON mapping."""
    raw = mapping.get(key)
    if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
        raise ValueError(f"{context} field '{key}' must be a positive integer.")
    return raw
