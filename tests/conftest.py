"""tests/conftest.py

Shared pytest fixtures for the BINGO_SDHDF test suite.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def schemas_dir() -> Path:
    return REPO_ROOT / "schemas"


@pytest.fixture
def template_path() -> Path:
    return REPO_ROOT / "refs" / "sdhdf_template_v4.0.hdf"
