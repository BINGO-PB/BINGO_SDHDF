"""tests/control/unit/test_control_architecture.py

Architectural guards (Fase 2): the ``domain`` layer never imports adapters or
application modules (hexagonal rule from AGENTS.md), and every domain module
docstring starts with its own repo-relative path.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
_DOMAIN_DIR = _REPO / "src" / "uirapuru_control" / "domain"
_APPLICATION_DIR = _REPO / "src" / "uirapuru_control" / "application"
_FORBIDDEN = re.compile(
    r"(?:from uirapuru_control\.(?:adapters|application)\b"
    r"|import uirapuru_control\.(?:adapters|application)\b)"
)
_FORBIDDEN_ADAPTERS = re.compile(
    r"(?:from uirapuru_control\.adapters\b|import uirapuru_control\.adapters\b)"
)


def _first_docstring_line(path: Path) -> str:
    """First line of the module docstring, or '' when absent."""
    tree = ast.parse(path.read_text(), filename=str(path))
    docstring = ast.get_docstring(tree, clean=False)
    if docstring is None:
        return ""
    lines = docstring.splitlines()
    return lines[0].strip() if lines else ""


def test_domain_has_no_adapter_or_application_imports() -> None:
    offenders = [
        str(path)
        for path in sorted(_DOMAIN_DIR.glob("*.py"))
        if _FORBIDDEN.search(path.read_text())
    ]
    assert offenders == []


def test_application_has_no_adapter_imports() -> None:
    """The use-case layer depends only on ports/domain, never on adapters."""
    offenders = [
        str(path)
        for path in sorted(_APPLICATION_DIR.glob("*.py"))
        if _FORBIDDEN_ADAPTERS.search(path.read_text())
    ]
    assert offenders == []


def test_domain_docstrings_start_with_repo_relative_path() -> None:
    bad = []
    for path in sorted(_DOMAIN_DIR.glob("*.py")):
        expected = str(path.resolve().relative_to(_REPO))
        if _first_docstring_line(path) != expected:
            bad.append(str(path))
    assert bad == []
