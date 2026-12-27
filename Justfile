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

# Deploy non-production GridTwin Virtual Utility overlay into local kind-integrena-local cluster ONLY
local-gridtwin-up:
    test "$(kubectl config current-context)" = "kind-integrena-local"
    kubectl --context kind-integrena-local -n integrena-cell get secret integrena-object-store-credentials -o json \
      | python3 -c "import sys,json; s=json.load(sys.stdin); s['metadata']={'name':'gridtwin-object-store-credentials','namespace':'integrena-platform'}; print(json.dumps(s))" \
      | kubectl --context kind-integrena-local apply --server-side --force-conflicts -f -
    kubectl --context kind-integrena-local apply -k gitops/local-dev/gridtwin
    kubectl --context kind-integrena-local -n integrena-platform rollout status deploy/gridtwin --timeout=90s

# Remove non-production GridTwin Virtual Utility overlay from local kind-integrena-local cluster
local-gridtwin-down:
    test "$(kubectl config current-context)" = "kind-integrena-local"
    kubectl --context kind-integrena-local delete -k gitops/local-dev/gridtwin --ignore-not-found=true
    kubectl --context kind-integrena-local -n integrena-platform delete secret gridtwin-object-store-credentials --ignore-not-found=true

# Run all local quality gates (lint, typecheck, docs, tests, helm-render)
check-all: lint typecheck docs-check test helm-render
