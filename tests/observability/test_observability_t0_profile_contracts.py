"""Contract tests for the T0 starter profile of charts/integrena-observability."""

from __future__ import annotations

import json

import jsonschema
import yaml
from _contract_helpers import OBS_CHART_DIR, deep_merge


def test_observability_t0_starter_profile_conforms_to_strict_schema() -> None:
    schema: object = json.loads((OBS_CHART_DIR / "values.schema.json").read_text(encoding="utf-8"))
    base: object = yaml.safe_load((OBS_CHART_DIR / "values.yaml").read_text(encoding="utf-8"))
    override: object = yaml.safe_load((OBS_CHART_DIR / "profiles" / "t0-starter.yaml").read_text(encoding="utf-8"))
    assert isinstance(schema, dict)
    assert isinstance(base, dict)
    assert isinstance(override, dict)
    merged = deep_merge(base, override)
    jsonschema.validate(instance=merged, schema=schema)
    assert merged["openobserve"]["mode"] == "single"
    assert merged["openobserve"]["replicaCount"] == 1
    assert merged["openobserve"]["minAvailable"] == 0
    assert "amazonaws.com" not in str(merged["openobserve"]["s3"]["endpoint"])
    assert merged["oauth2Proxy"]["replicaCount"] == 1
    assert merged["oauth2Proxy"]["minAvailable"] == 0


def test_openobserve_single_mode_omits_meta_postgres_dsn_from_external_secret() -> None:
    template_raw = (OBS_CHART_DIR / "templates" / "openobserve.yaml").read_text(encoding="utf-8")
    assert "{{- if $isCluster }}\n    - secretKey: meta_postgres_dsn" in template_raw
