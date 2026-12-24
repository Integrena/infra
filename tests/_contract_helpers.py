"""Shared path constants and YAML/JSON loaders for infra contract tests."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CHART_DIR = REPO_ROOT / "charts" / "integrena-cell"
PROFILES_DIR = CHART_DIR / "profiles"
OBS_CHART_DIR = REPO_ROOT / "charts" / "integrena-observability"
PROVIDERS_DIR = REPO_ROOT / "providers"
ADDONS_DIR = REPO_ROOT / "addons"
TERRAGRUNT_DIR = REPO_ROOT / "terragrunt"
ARGOCD_DIR = REPO_ROOT / "gitops" / "argocd"
AIRGAP_DIR = REPO_ROOT / "airgap-bundle"


def deep_merge(base: dict[str, object], override: dict[str, object]) -> dict[str, object]:
    """Recursively merge override mapping onto base without mutating either input."""
    merged: dict[str, object] = dict(base)
    for key, value in override.items():
        existing = merged.get(key)
        if isinstance(value, dict) and isinstance(existing, dict):
            merged[key] = deep_merge(existing, value)
        else:
            merged[key] = value
    return merged


def load_schema() -> dict[str, object]:
    """Load strict JSON schema for charts/integrena-cell."""
    loaded: object = json.loads((CHART_DIR / "values.schema.json").read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def load_base_values() -> dict[str, object]:
    """Load base values.yaml for charts/integrena-cell."""
    loaded: object = yaml.safe_load((CHART_DIR / "values.yaml").read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def load_hcl_dir(directory: Path) -> str:
    """Concatenate all .tf files recursively inside a provider module directory."""
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(directory.rglob("*.tf")))
