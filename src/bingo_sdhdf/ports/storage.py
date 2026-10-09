"""src/bingo_sdhdf/ports/storage.py

Ports for reading and writing SDHDF files.

The application/use-case layer depends on these protocols only, never on a
concrete storage adapter — this is what keeps the legacy ``sdhdf_27`` backend
swappable without domain changes (see .promps/implementation_plan.md §3).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

import numpy as np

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


class StorageStreamWriterPort(Protocol):
    """Appends to a **resizable** SDHDF file without rewriting it.

    The counterpart of :class:`StorageWriterPort` for long acquisitions: the
    datasets created with ``maxshape`` (see
    :func:`bingo_sdhdf.application.streaming.create_streaming`) are grown in
    place, so a dump writes only the new rows. Implementations open the file in
    read-write mode and resize; they never read the whole document.
    """

    def append_array(
        self,
        path: str | Path,
        dataset_path: str,
        values: np.ndarray,
        *,
        axis: int = 0,
    ) -> int:
        """Append ``values`` along ``axis`` of a resizable dataset; return the
        new length along ``axis``."""
        ...

    def append_row(
        self,
        path: str | Path,
        dataset_path: str,
        values: Mapping[str, object],
    ) -> int:
        """Append one row to a resizable table dataset; return the row count."""
        ...

    def write_row(
        self,
        path: str | Path,
        dataset_path: str,
        values: Mapping[str, object],
        *,
        row: int = 0,
    ) -> bool:
        """Write ``values`` into one row of a table in place; ``False`` when
        the table or the row is absent."""
        ...

    def set_attribute_value(
        self,
        path: str | Path,
        dataset_path: str,
        name: str,
        value: str,
    ) -> bool:
        """Set a dataset attribute's value slot; ``False`` when absent."""
        ...

    def overwrite_dataset(
        self,
        path: str | Path,
        dataset_path: str,
        values: np.ndarray,
    ) -> bool:
        """Overwrite a fixed-size dataset's payload in place; ``False`` when
        the dataset is absent."""
        ...
