"""tests/conftest.py

Shared pytest fixtures for the BINGO_SDHDF test suite.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

# Make the repo root importable so the legacy ``sdhdf_27`` package (outside
# ``src/``) can be imported by the legacy tests.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture
def schemas_dir() -> Path:
    return REPO_ROOT / "schemas"


@pytest.fixture
def template_path() -> Path:
    return REPO_ROOT / "refs" / "sdhdf_template_v4.0.hdf"
