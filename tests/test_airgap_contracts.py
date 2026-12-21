"""Air-gapped bundle delivery script contract tests."""

from __future__ import annotations

import pytest
from _contract_helpers import AIRGAP_DIR


@pytest.mark.parametrize(
    "script_name",
    ["build-bundle.sh", "verify-signatures.sh", "import-to-private-registry.sh"],
)
def test_airgap_scripts_enforce_strict_bash_mode(script_name: str) -> None:
    content = (AIRGAP_DIR / script_name).read_text(encoding="utf-8")
    assert content.startswith("#!/usr/bin/env bash\n")
    assert "set -euo pipefail" in content


def test_airgap_scripts_preserve_image_manifest() -> None:
    build_sh = (AIRGAP_DIR / "build-bundle.sh").read_text(encoding="utf-8")
    import_sh = (AIRGAP_DIR / "import-to-private-registry.sh").read_text(encoding="utf-8")
    assert "images.manifest" in build_sh
    assert "images.manifest" in import_sh
    assert (AIRGAP_DIR / "images.txt.example").is_file()


def test_airgap_build_uses_nul_safe_checksums() -> None:
    build_sh = (AIRGAP_DIR / "build-bundle.sh").read_text(encoding="utf-8")
    assert "-print0 | sort -z | xargs -0 sha256sum" in build_sh
