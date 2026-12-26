#!/usr/bin/env bash
set -euo pipefail

# Packages Cosign-signed OCI container images, Cosign-signed OCI Helm charts, optional Mode B signed
# OCI cell config artifacts, CycloneDX SBOMs, oci-artifacts.manifest, and NUL-safe SHA256SUMS into an
# offline bundle using `cosign save` so original KMS signatures & digests survive air-gap transfer intact.

usage() {
  cat <<'EOF'
Usage: build-bundle.sh --images-file <file> --output-dir <dir> [--oci-charts-file <file>] [--config-artifact-ref <oci-ref>] [--cosign-key <key>]

Each non-comment line in --images-file or --oci-charts-file is either:
  <source-oci-ref> <target-relative-ref>
or:
  <source-oci-ref>   (leading registry host stripped automatically)
EOF
  exit 2
}

IMAGES_FILE=""
OCI_CHARTS_FILE=""
CONFIG_ARTIFACT_REF=""
OUTPUT_DIR=""
COSIGN_KEY=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --images-file) IMAGES_FILE="$2"; shift 2 ;;
    --oci-charts-file) OCI_CHARTS_FILE="$2"; shift 2 ;;
    --config-artifact-ref) CONFIG_ARTIFACT_REF="$2"; shift 2 ;;
    --output-dir) OUTPUT_DIR="$2"; shift 2 ;;
    --cosign-key) COSIGN_KEY="$2"; shift 2 ;;
    *) usage ;;
  esac
done

[[ -n "${IMAGES_FILE}" && -n "${OUTPUT_DIR}" ]] || usage
[[ -f "${IMAGES_FILE}" ]] || { echo "ERROR: images file not found: ${IMAGES_FILE}" >&2; exit 1; }
if [[ -n "${OCI_CHARTS_FILE}" ]]; then
  [[ -f "${OCI_CHARTS_FILE}" ]] || { echo "ERROR: oci charts file not found: ${OCI_CHARTS_FILE}" >&2; exit 1; }
fi

for bin in cosign sha256sum tar; do
  command -v "${bin}" >/dev/null 2>&1 || { echo "ERROR: required binary missing: ${bin}" >&2; exit 1; }
done

mkdir -p "${OUTPUT_DIR}/oci-artifacts" "${OUTPUT_DIR}/sbom"
MANIFEST_FILE="${OUTPUT_DIR}/oci-artifacts/artifacts.manifest"
: > "${MANIFEST_FILE}"

save_oci_artifact() {
  local kind="$1"
  local source_ref="$2"
  local target_ref="$3"
  local safe_name
  safe_name="$(printf '%s' "${target_ref}" | tr '/:@' '___')"
  local artifact_dir="${OUTPUT_DIR}/oci-artifacts/${kind}_${safe_name}"

  echo "  -> [${kind}] ${source_ref} => ${target_ref}"
  cosign save "${source_ref}" --dir "${artifact_dir}"
  printf '%s %s %s\n' "${kind}" "${kind}_${safe_name}" "${target_ref}" >> "${MANIFEST_FILE}"

  if [[ "${kind}" == "image" ]] && command -v syft >/dev/null 2>&1; then
    syft "oci-dir:${artifact_dir}" -o "cyclonedx-json=${OUTPUT_DIR}/sbom/${safe_name}.cdx.json"
  fi
}

process_list_file() {
  local kind="$1"
  local list_file="$2"
  while IFS= read -r raw_line || [[ -n "${raw_line}" ]]; do
    local line="${raw_line%%#*}"
    line="$(printf '%s' "${line}" | awk '{$1=$1; print}')"
    [[ -z "${line}" ]] && continue

    local source_ref target_ref
    read -r source_ref target_ref <<< "${line}"
    if [[ -z "${target_ref:-}" ]]; then
      target_ref="${source_ref#*/}"
    fi
    save_oci_artifact "${kind}" "${source_ref}" "${target_ref}"
  done < "${list_file}"
}

echo "==> Exporting OCI container images with Cosign signatures intact via cosign save"
process_list_file "image" "${IMAGES_FILE}"

if [[ -n "${OCI_CHARTS_FILE}" ]]; then
  echo "==> Exporting signed OCI Helm charts with Cosign signatures intact via cosign save"
  process_list_file "chart" "${OCI_CHARTS_FILE}"
fi

if [[ -n "${CONFIG_ARTIFACT_REF}" ]]; then
  echo "==> Exporting Mode B signed OCI cell config artifact via cosign save"
  save_oci_artifact "config" "${CONFIG_ARTIFACT_REF}" "${CONFIG_ARTIFACT_REF#*/}"
fi

echo "==> Generating deterministic NUL-safe SHA256SUMS manifest"
(
  cd "${OUTPUT_DIR}"
  find oci-artifacts sbom -type f -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)

if [[ -n "${COSIGN_KEY}" ]]; then
  cosign sign-blob --yes --tlog-upload=false --key "${COSIGN_KEY}" \
    --output-signature "${OUTPUT_DIR}/SHA256SUMS.sig" \
    "${OUTPUT_DIR}/SHA256SUMS"
fi

echo "==> Air-gap bundle ready at ${OUTPUT_DIR}"
