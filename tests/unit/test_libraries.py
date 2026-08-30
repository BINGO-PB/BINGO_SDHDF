"""tests/unit/test_libraries.py

Unit tests for the library resolver that fills the BINGO schema's
``OTHER_PYTHON_LIBRARIES`` / ``OTHER_C_LIBRARIES`` KEY=VALUE pairs from a list
of names and/or a JSON config file.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import importlib.metadata
import json
from pathlib import Path

import pytest

from bingo_sdhdf.application.libraries import LibraryResolver, LibraryVersions, render_pairs


def test_render_pairs_empty() -> None:
    assert render_pairs([]) == ""


def test_render_pairs_semicolon_joined() -> None:
    pairs = [("numpy", "2.5.2"), ("astropy", "6.1.0")]
    assert render_pairs(pairs) == "numpy=2.5.2; astropy=6.1.0"


def test_library_versions_text() -> None:
    versions = LibraryVersions(
        python=(("numpy", "2.5.2"),),
        c=(("hdf5", "1.14.3"),),
    )
    assert versions.python_text == "numpy=2.5.2"
    assert versions.c_text == "hdf5=1.14.3"


def test_resolve_python_versions_from_environment() -> None:
    resolved = LibraryResolver(python=["numpy"]).resolve()
    assert resolved.python == (("numpy", importlib.metadata.version("numpy")),)


def test_resolve_unknown_python_falls_back() -> None:
    resolved = LibraryResolver(python=["definitely_not_installed_pkg"]).resolve()
    assert resolved.python == (("definitely_not_installed_pkg", "unknown"),)


def test_resolve_c_libraries_default_to_unknown() -> None:
    resolved = LibraryResolver(c=["hdf5"]).resolve()
    assert resolved.c == (("hdf5", "unknown"),)


def test_resolve_from_json_file(tmp_path: Path) -> None:
    config = tmp_path / "libraries.json"
    config.write_text(
        json.dumps(
            {
                "python": {"numpy": "2.5.2", "astropy": "6.1.0"},
                "c": {"hdf5": "1.14.3"},
            }
        )
    )
    resolved = LibraryResolver(config=config).resolve()
    assert resolved.python == (("numpy", "2.5.2"), ("astropy", "6.1.0"))
    assert resolved.c == (("hdf5", "1.14.3"),)


def test_resolve_config_pins_override_environment() -> None:
    resolved = LibraryResolver(
        python=["numpy"],
        config={"python": {"numpy": "1.26.4"}},
    ).resolve()
    assert resolved.python == (("numpy", "1.26.4"),)


def test_resolve_merges_list_and_config() -> None:
    resolved = LibraryResolver(
        python=["astropy"],
        c=["cfitsio"],
        config={"python": {"numpy": "2.5.2"}, "c": {"hdf5": "1.14.3"}},
    ).resolve()
    assert resolved.python == (("astropy", "unknown"), ("numpy", "2.5.2"))
    assert resolved.c == (("cfitsio", "unknown"), ("hdf5", "1.14.3"))


def test_resolve_malformed_config_raises(tmp_path: Path) -> None:
    config = tmp_path / "bad.json"
    config.write_text(json.dumps({"python": "not-a-mapping"}))
    try:
        LibraryResolver(config=config).resolve()
    except ValueError as exc:
        assert "JSON object" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_resolve_non_object_config_raises(tmp_path: Path) -> None:
    config = tmp_path / "list.json"
    config.write_text(json.dumps(["not", "a", "mapping"]))
    with pytest.raises(ValueError, match="must be a JSON object"):
        LibraryResolver(config=config).resolve()
