"""tests/acquire/test_py27_syntax.py

Guards the ``uirapuru_acquire`` controller against Python-3-only syntax: it
must run from a conda Python 2.7 environment (no type annotations, f-strings,
dataclasses, ``__future__`` annotations). Mirrors the ``sdhdf_27`` guard.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import uirapuru_acquire

ACQUIRE_DIR = Path(uirapuru_acquire.__file__).resolve().parent

# (regex, label) — Python-3-only constructs forbidden in the controller.
PY3_ONLY = [
    (r'(?<![A-Za-z0-9_])f["\']', "f-string"),
    (r"def\s+\w+\s*\([^)]*\)\s*->", "return type annotation"),
    (r"def\s+\w+\s*\([^)]*\*,", "keyword-only argument"),
    (r"from\s+__future__\s+import\s+annotations", "future annotations"),
    (r":=", "walrus operator"),
    (r"yield\s+from\b", "yield from"),
    (r"@dataclass", "dataclass decorator"),
]


def _source_files() -> list[Path]:
    return sorted(ACQUIRE_DIR.rglob("*.py"))


@pytest.mark.parametrize(("pattern", "label"), PY3_ONLY)
def test_no_python3_only_syntax(pattern: str, label: str) -> None:
    for path in _source_files():
        text = path.read_text()
        assert not re.search(pattern, text), f"{path.name}: {label} ({pattern!r})"


def test_package_imports() -> None:
    assert uirapuru_acquire.__version__ == "0.1.0"
