"""src/bingo_sdhdf/application/sdhdf.py

Use cases for reading and writing SDHDF files.

These orchestrate the domain model through the storage ports only — they never
import a concrete adapter, so the legacy ``sdhdf_27`` backend can be swapped in
without touching this layer (see .promps/implementation_plan.md §3). Wire
concrete adapters at the composition root (see :mod:`bingo_sdhdf.factory`).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

from bingo_sdhdf.domain.data_model import SdhdfDocument
from bingo_sdhdf.ports.storage import StorageReaderPort, StorageWriterPort


def read_sdhdf(path: str | Path, *, reader: StorageReaderPort, lazy: bool = True) -> SdhdfDocument:
    """Read an SDHDF file into a domain document via ``reader``.

    Args:
        path: path to the SDHDF file.
        reader: a :class:`~bingo_sdhdf.ports.storage.StorageReaderPort`.
        lazy: when true, dataset payloads are loaded on demand.
    """
    return reader.read(path, lazy=lazy)


def write_sdhdf(document: SdhdfDocument, path: str | Path, *, writer: StorageWriterPort) -> None:
    """Persist ``document`` as an SDHDF file at ``path`` via ``writer``."""
    writer.write(document, path)
