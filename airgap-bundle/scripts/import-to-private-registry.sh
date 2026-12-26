#!/usr/bin/env bash
set -euo pipefail

# Verifies an offline air-gap bundle and imports EVERY signed OCI image, signed OCI Helm chart,
# and Mode B signed OCI cell config artifact into a customer's private Harbor/Artifactory/Nexus
# registry via `cosign load`, preserving exact digests and Integrena KMS signatures byte-for-byte.

usage() {
  cat <<'EOF'
Usage: import-to-private-registry.sh --bundle-dir <dir> --target-registry <host/project> [--cosign-pub <pub-key>]
EOF
  exit 2
}

BUNDLE_DIR=""
TARGET_REGISTRY=""
COSIGN_PUB=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --bundle-dir) BUNDLE_DIR="$2"; shift 2 ;;
    --target-registry) TARGET_REGISTRY="$2"; shift 2 ;;
    --cosign-pub) COSIGN_PUB="$2"; shift 2 ;;
    *) usage ;;
  esac
done

[[ -n "${BUNDLE_DIR}" && -n "${TARGET_REGISTRY}" ]] || usage
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -n "${COSIGN_PUB}" ]]; then
  "${SCRIPT_DIR}/verify-signatures.sh" --bundle-dir "${BUNDLE_DIR}" --cosign-pub "${COSIGN_PUB}"
else
  "${SCRIPT_DIR}/verify-signatures.sh" --bundle-dir "${BUNDLE_DIR}"
fi

command -v cosign >/dev/null 2>&1 || { echo "ERROR: required binary missing: cosign" >&2; exit 1; }

MANIFEST_FILE="${BUNDLE_DIR}/oci-artifacts/artifacts.manifest"
[[ -f "${MANIFEST_FILE}" ]] || { echo "ERROR: missing artifacts manifest: ${MANIFEST_FILE}" >&2; exit 1; }

CLEAN_REGISTRY="${TARGET_REGISTRY%/}"

echo "==> Loading signed OCI images, Helm charts & Mode B config artifacts into ${CLEAN_REGISTRY} via cosign load"
while IFS=' ' read -r kind artifact_dir_name target_ref || [[ -n "${kind}" ]]; do
  [[ -z "${kind}" || "${kind}" == \#* ]] && continue
  artifact_path="${BUNDLE_DIR}/oci-artifacts/${artifact_dir_name}"
  [[ -d "${artifact_path}" ]] || { echo "ERROR: OCI artifact dir listed in manifest not found: ${artifact_path}" >&2; exit 1; }
  echo "  -> [${kind}] ${CLEAN_REGISTRY}/${target_ref}"
  cosign load --dir "${artifact_path}" "${CLEAN_REGISTRY}/${target_ref}"
done < "${MANIFEST_FILE}"

echo "==> Air-gap signature-preserving import completed cleanly into ${CLEAN_REGISTRY}"
