"""src/bingo_sdhdf/application/libraries.py

Resolves "other libraries" into ``KEY=VALUE`` pairs for the BINGO schema's
``OTHER_PYTHON_LIBRARIES`` / ``OTHER_C_LIBRARIES`` fields.

Libraries are defined in the resolver's constructor as a list of names and/or
a JSON config file:

    {
      "python": {"numpy": "2.5.2", "astropy": "6.1.0"},
      "c": {"hdf5": "1.14.3", "cfitsio": "4.4.0"}
    }

Python versions are resolved from the running environment via
``importlib.metadata`` when the config does not pin them; C versions must be
provided explicitly (C libraries cannot be introspected from Python), falling
back to ``"unknown"`` otherwise.

The rendered text (``python_text`` / ``c_text``) is the value written to the
BINGO controller table by the file builder.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import importlib.metadata
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

LibraryMap = Mapping[str, str]

__all__ = ["LibraryResolver", "LibraryVersions", "render_pairs"]


def render_pairs(pairs: Sequence[tuple[str, str]]) -> str:
    """Render ``(name, version)`` pairs as ``"; "``-separated ``KEY=VALUE``."""
    return "; ".join(f"{name}={version}" for name, version in pairs)


def _python_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


@dataclass(frozen=True)
class LibraryVersions:
    """Resolved library versions, split by language."""

    python: tuple[tuple[str, str], ...] = ()
    c: tuple[tuple[str, str], ...] = ()

    @property
    def python_text(self) -> str:
        return render_pairs(self.python)

    @property
    def c_text(self) -> str:
        return render_pairs(self.c)


def _load_config(path: Path) -> dict[str, LibraryMap]:
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"{path}: library config must be a JSON object")
    python = data.get("python", {})
    c = data.get("c", {})
    if not isinstance(python, dict) or not isinstance(c, dict):
        raise ValueError(
            f"{path}: 'python' and 'c' sections must be JSON objects "
            "mapping library name to version"
        )
    return {"python": dict(python), "c": dict(c)}


class LibraryResolver:
    """Builds ``KEY=VALUE`` library pairs from names and/or a JSON config.

    Args:
        python: Python library names to record.
        c: C library names to record.
        config: optional JSON file path or in-memory mapping with ``python``
            and ``c`` sections pinning ``name -> version``. When given, its
            libraries are merged with the ``python`` / ``c`` name lists.
    """

    def __init__(
        self,
        *,
        python: Sequence[str] = (),
        c: Sequence[str] = (),
        config: str | Path | Mapping[str, LibraryMap] | None = None,
    ) -> None:
        self._python_names = tuple(python)
        self._c_names = tuple(c)
        if config is None:
            self._config: dict[str, LibraryMap] = {}
        elif isinstance(config, str | Path):
            self._config = _load_config(Path(config))
        else:
            self._config = dict(config)

    def resolve(self) -> LibraryVersions:
        """Resolve library versions, honouring explicit config pins."""
        python_config = self._config.get("python", {})
        c_config = self._config.get("c", {})
        python_names = tuple(dict.fromkeys([*self._python_names, *python_config]))
        c_names = tuple(dict.fromkeys([*self._c_names, *c_config]))
        python_pairs = tuple(
            (name, python_config.get(name, _python_version(name))) for name in python_names
        )
        c_pairs = tuple((name, c_config.get(name, "unknown")) for name in c_names)
        return LibraryVersions(python=python_pairs, c=c_pairs)
