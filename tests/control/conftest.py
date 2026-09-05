"""tests/control/conftest.py

Fixtures for the uirapuru_control test suite: the repository root, the
shipped example TOML and a helper that writes an arbitrary config file into
``tmp_path``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def repo_root() -> Path:
    """Repository root (parent of ``src/``, ``examples/`` and ``tests/``)."""
    return REPO_ROOT


@pytest.fixture
def example_config() -> Path:
    """Path of the shipped example TOML (``examples/uirapuru_control.toml``)."""
    return REPO_ROOT / "examples" / "uirapuru_control.toml"


@pytest.fixture
def example_request() -> Path:
    """Path of the shipped example observation request (JSON)."""
    return REPO_ROOT / "examples" / "observation_request.json"


@pytest.fixture
def write_config(tmp_path: Path) -> Callable[[str], Path]:
    """Write a TOML string into ``tmp_path/control.toml`` and return its path."""

    def _write(text: str) -> Path:
        path = tmp_path / "control.toml"
        path.write_text(text)
        return path

    return _write
