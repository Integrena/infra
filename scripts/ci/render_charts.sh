#!/usr/bin/env bash
set -euo pipefail

# Open-Closed Helm chart lint & render helper.
# Dynamically discovers all charts/*/ci/*.yaml profiles so new profiles require zero workflow edits.
# Usage:
#   render_charts.sh --out-dir <dir> [--all | --chart <name>] [--lint] [--unittest]

OUT_DIR=""
TARGET_CHART=""
RUN_ALL="false"
DO_LINT="false"
DO_UNITTEST="false"

# Charts whose bare default values.yaml is designed to render standalone without profile overrides.
DEFAULT_RENDER_CHARTS=("integrena-cell")

while [[ $# -gt 0 ]]; do
  case "$1" in
    --out-dir)
      OUT_DIR="$2"
      shift 2
      ;;
    --chart)
      TARGET_CHART="$2"
      shift 2
      ;;
    --all)
      RUN_ALL="true"
      shift
      ;;
    --lint)
      DO_LINT="true"
      shift
      ;;
    --unittest)
      DO_UNITTEST="true"
      shift
      ;;
    *)
      echo "ERROR: unknown argument '$1'" >&2
      exit 1
      ;;
  esac
done

if [[ -z "${OUT_DIR}" ]]; then
  echo "ERROR: --out-dir is required." >&2
  exit 1
fi

if [[ "${RUN_ALL}" == "true" && -n "${TARGET_CHART}" ]]; then
  echo "ERROR: specify either --all or --chart <name>, not both." >&2
  exit 1
fi

shopt -s nullglob
CHARTS=()
if [[ "${RUN_ALL}" == "true" ]]; then
  for chart_yaml in charts/*/Chart.yaml; do
    CHARTS+=("$(basename "$(dirname "${chart_yaml}")")")
  done
elif [[ -n "${TARGET_CHART}" ]]; then
  CHARTS=("${TARGET_CHART}")
else
  echo "ERROR: specify --all or --chart <name>." >&2
  exit 1
fi

if (( ${#CHARTS[@]} == 0 )); then
  echo "ERROR: no Helm charts found under charts/." >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"

supports_default_render() {
  local chart="$1"
  local candidate
  for candidate in "${DEFAULT_RENDER_CHARTS[@]}"; do
    if [[ "${candidate}" == "${chart}" ]]; then
      return 0
    fi
  done
  return 1
}

for chart in "${CHARTS[@]}"; do
  chart_dir="charts/${chart}"
  if [[ ! -f "${chart_dir}/Chart.yaml" ]]; then
    echo "ERROR: chart directory '${chart_dir}' missing Chart.yaml." >&2
    exit 1
  fi

  if [[ "${DO_LINT}" == "true" ]]; then
    helm lint --strict "${chart_dir}"
  fi
  if [[ "${DO_UNITTEST}" == "true" ]]; then
    helm unittest --strict "${chart_dir}"
  fi
  if supports_default_render "${chart}"; then
    helm template "default-${chart}" "${chart_dir}" > "${OUT_DIR}/${chart}-default.yaml"
  fi

  for values_file in "${chart_dir}"/ci/*.yaml "${chart_dir}"/profiles/*.yaml; do
    parent_dir="$(basename "$(dirname "${values_file}")")"
    profile="$(basename "${values_file}" .yaml)"
    if [[ "${DO_LINT}" == "true" ]]; then
      helm lint --strict "${chart_dir}" -f "${values_file}"
    fi
    helm template "${chart}-${profile}" "${chart_dir}" -f "${values_file}" > "${OUT_DIR}/${chart}-${parent_dir}-${profile}.yaml"
  done
done

echo "Rendered Helm chart profiles into ${OUT_DIR} for: ${CHARTS[*]}"
