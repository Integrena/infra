# Integrena Infrastructure — Unified Command Runner (Justfile)
# Usage: just --list

set shell := ["bash", "-euo", "pipefail", "-c"]

# List all available tasks
default:
    @just --list

# Run Python lint (ruff check + format check)
lint:
    uv run --no-project ruff check --line-length 120 observability/ scripts/ tests/
    uv run --no-project ruff format --check --line-length 120 observability/ scripts/ tests/

# Run strict static type checking (mypy --strict)
typecheck:
    uv run --no-project mypy --strict observability/ scripts/

# Run all infrastructure contract & unit tests
test:
    uv run --no-project pytest -v tests/

# Validate Markdown links and hygiene rules
docs-check:
    uv run --no-project python scripts/ci/check_docs.py

# Lint and render all Helm charts, CI fixtures, and T1-T4 sizing profiles
helm-render out_dir="/tmp/integrena-rendered":
    bash scripts/ci/render_charts.sh --all --lint --out-dir "{{out_dir}}"

# Run Helm chart unit tests (requires helm-unittest plugin)
helm-unittest:
    helm unittest --strict charts/integrena-cell
    helm unittest --strict charts/integrena-observability

# Validate rendered Helm charts and GitOps/L3 manifests with kubeconform
kubeconform out_dir="/tmp/integrena-rendered":
    just helm-render "{{out_dir}}"
    kubeconform -strict -summary -schema-location default "{{out_dir}}"/*.yaml

# Capture an air-gap-safe, secret-scrubbed forensic diagnostic bundle from a cluster
diag namespace="integrena-cell" platform_ns="integrena-platform" out="/tmp/integrena-diag-bundle.json":
    uv run --no-project python scripts/ops/diag_bundle.py \
      --namespace "{{namespace}}" \
      --platform-namespace "{{platform_ns}}" \
      --output "{{out}}"
    @echo "Diagnostic bundle written to {{out}}"

# Start fast local kind development loop with Tilt
dev-up:
    tilt up

# Stop local Tilt session
dev-down:
    tilt down

# Run all local quality gates (lint, typecheck, docs, tests, helm-render)
check-all: lint typecheck docs-check test helm-render
