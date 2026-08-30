"""src/bingo_sdhdf/ports/storage.py

Ports for reading and writing SDHDF files.

The application/use-case layer depends on these protocols only, never on a
concrete storage adapter — this is what keeps the legacy ``sdhdf_27`` backend
swappable without domain changes (see .promps/implementation_plan.md §3).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from bingo_sdhdf.domain.data_model import SdhdfDocument


class StorageReaderPort(Protocol):
    """Reads an SDHDF file into a domain :class:`SdhdfDocument`."""

    def read(self, path: str | Path, *, lazy: bool = True) -> SdhdfDocument:
        """Return the content tree of the SDHDF file at ``path``.

        When ``lazy`` is true (default), dataset payloads are exposed as
        :class:`~bingo_sdhdf.domain.data_model.LazyDataset` handles and only
        materialized on request, avoiding loading large waterfalls eagerly.
        """
        ...


class StorageWriterPort(Protocol):
    """Writes a domain :class:`SdhdfDocument` to an SDHDF file."""

    def write(self, document: SdhdfDocument, path: str | Path) -> None:
        """Persist ``document`` as an SDHDF file at ``path``."""
        ...
