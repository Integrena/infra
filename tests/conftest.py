"""Ensure repository root is importable when pytest runs directly as `pytest tests/`."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parents[1])
_TESTS_ROOT = str(Path(__file__).resolve().parent)
for _path in (_REPO_ROOT, _TESTS_ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)
