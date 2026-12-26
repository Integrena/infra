"""Air-gapped bundle delivery script & Cosign signature preservation contract tests."""

from __future__ import annotations

import pytest
from _contract_helpers import AIRGAP_DIR


@pytest.mark.parametrize(
    "script_name",
    ["build-bundle.sh", "verify-signatures.sh", "import-to-private-registry.sh"],
)
def test_airgap_scripts_enforce_strict_bash_mode(script_name: str) -> None:
    content = (AIRGAP_DIR / "scripts" / script_name).read_text(encoding="utf-8")
    assert content.startswith("#!/usr/bin/env bash\n")
    assert "set -euo pipefail" in content


def test_airgap_scripts_preserve_cosign_signatures_offline() -> None:
    build_sh = (AIRGAP_DIR / "scripts" / "build-bundle.sh").read_text(encoding="utf-8")
    verify_sh = (AIRGAP_DIR / "scripts" / "verify-signatures.sh").read_text(encoding="utf-8")
    import_sh = (AIRGAP_DIR / "scripts" / "import-to-private-registry.sh").read_text(encoding="utf-8")
    assert "cosign save" in build_sh
    assert "cosign load" in import_sh
    assert "--tlog-upload=false" in build_sh, "Air-gap bundle signing must disable online Rekor tlog upload"
    assert "--insecure-ignore-tlog=true" in verify_sh, (
        "Air-gap bundle verification must disable online Rekor tlog lookup"
    )
    assert "helm push" not in import_sh, "Air-gap import must never strip Cosign signatures via raw helm push *.tgz"
    assert "artifacts.manifest" in build_sh
    assert "artifacts.manifest" in import_sh
    assert "--config-artifact-ref" in build_sh


def test_airgap_images_manifest_covers_flux_headlamp_data_services() -> None:
    images_file = AIRGAP_DIR / "manifests" / "images.txt.example"
    assert images_file.is_file()
    raw = images_file.read_text(encoding="utf-8")
    for expected in (
        "fluxcd/source-controller:v1.5.0",
        "fluxcd/kustomize-controller:v1.5.1",
        "fluxcd/helm-controller:v1.2.0",
        "fluxcd/notification-controller:v1.5.0",
        "headlamp-flux-plugin",
        "external-secrets",
        "openbao/openbao",
        "cloudnative-pg/cloudnative-pg",
        "cloudnative-pg/postgresql:16.6",
        "strimzi/operator",
        "minio/operator",
    ):
        assert expected in raw, f"Missing required air-gap image entry: {expected}"


def test_airgap_build_uses_nul_safe_checksums() -> None:
    build_sh = (AIRGAP_DIR / "scripts" / "build-bundle.sh").read_text(encoding="utf-8")
    assert "-print0 | sort -z | xargs -0 sha256sum" in build_sh
