"""tests/legacy/test_sdhdf_27_compat.py

Guards the legacy ``sdhdf_27`` line against Python-3-only syntax: it must stay
Python 2.7 + 3.x compatible (no type annotations, no f-strings, no
dataclasses). Also checks the package imports under the current interpreter.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import sdhdf_27

SDHDF_27_DIR = Path(sdhdf_27.__file__).resolve().parent

# (regex, label) — Python-3-only constructs forbidden in the frozen legacy line.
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
    return sorted(SDHDF_27_DIR.glob("*.py"))


@pytest.mark.parametrize(("pattern", "label"), PY3_ONLY)
def test_no_python3_only_syntax(pattern: str, label: str) -> None:
    for path in _source_files():
        text = path.read_text()
        assert not re.search(pattern, text), f"{path.name}: {label} ({pattern!r})"


def test_package_imports_and_has_expected_api() -> None:
    assert hasattr(sdhdf_27, "read_sdhdf")
    assert hasattr(sdhdf_27, "write_sdhdf")
    assert sdhdf_27.__version__ == "0.1.0"
