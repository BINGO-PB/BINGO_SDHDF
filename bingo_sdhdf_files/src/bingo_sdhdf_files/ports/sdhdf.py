"""bingo_sdhdf_files/src/bingo_sdhdf_files/ports/sdhdf.py

Port for creating (empty) SDHDF files from observation metadata.

Keeps the application layer free of a direct dependency on the concrete
``bingo_sdhdf`` factory — the adapter wires it at the composition root.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class SdhdfFileCreatorPort(Protocol):
    """Creates an empty SDHDF file from an observation-metadata mapping."""

    def create(
        self,
        *,
        path: str | Path,
        metadata: Mapping[str, object],
        beams: int = 28,
        bands: int = 2,
    ) -> None:
        """Write an empty, schema-driven SDHDF file at ``path``."""
        ...
