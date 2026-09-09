"""bingo_sdhdf_files/src/bingo_sdhdf_files/adapters/sdhdf.py

SDHDF file creator adapter backed by the ``bingo_sdhdf`` factory.

The application layer talks to this adapter through
:class:`~bingo_sdhdf_files.ports.sdhdf.SdhdfFileCreatorPort`; this is the only
place that imports the concrete ``bingo_sdhdf`` composition root.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from bingo_sdhdf import factory


class BingoSdhdfFileCreator:
    """Creates empty SDHDF files via ``bingo_sdhdf.factory.init_observation``."""

    def create(
        self,
        *,
        path: str | Path,
        metadata: Mapping[str, object],
        beams: int = 28,
        bands: int = 2,
    ) -> None:
        factory.init_observation(
            path,
            metadata=metadata,
            version="bingo-1.0",
            beams=beams,
            bands=bands,
        )
