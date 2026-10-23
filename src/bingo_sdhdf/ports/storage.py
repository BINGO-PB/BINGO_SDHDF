"""src/bingo_sdhdf/ports/storage.py

Ports for reading, writing and appending to SDHDF files.

The application/use-case layer depends on these protocols only, never on a
concrete storage adapter — this is what keeps the legacy ``sdhdf_27`` backend
swappable without domain changes (see .promps/implementation_plan.md §3).
`StorageAppenderPort` exists because an acquisition *grows* a file: appending
one integration must not cost a rewrite of everything recorded so far
(docs/adr/0011).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

from bingo_sdhdf.domain.data_model import SdhdfDocument


class AppendNotSupportedError(ValueError):
    """The target dataset is not appendable (contiguous, fixed shape).

    Files written before the layout was declared carry contiguous waterfalls
    and tables; appending to them is impossible by construction, so the caller
    either rebuilds the file (``repair``/``--rebuild-layout``) or falls back to
    a read-modify-write.
    """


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


class StorageAppenderPort(Protocol):
    """Grows an existing SDHDF file in place, without rewriting it.

    Both operations resize the target along axis 0 and write only the new
    block: the cost is proportional to what is being added, not to the size of
    the file (which is what makes a chunked acquisition affordable).
    """

    def append_waterfall(
        self,
        path: str | Path,
        *,
        data_path: str,
        payload: np.ndarray,
        time_path: str | None = None,
        times_s: Sequence[float] | None = None,
        frequency_path: str | None = None,
        frequencies_mhz: np.ndarray | None = None,
    ) -> int:
        """Append ``payload`` along axis 0 of the waterfall at ``data_path``.

        When ``time_path``/``times_s`` are given, the per-integration time
        scale is grown with it (``times_s`` are seconds since the file's
        ``UTC_START``, see ADR-0011), and when ``frequency_path``/
        ``frequencies_mhz`` are given the per-integration channel axis is grown
        too — so the data, its time axis and its frequency axis never disagree
        about how many integrations exist. Returns the total number of
        integrations after the append.
        """
        ...

    def append_table_rows(self, path: str | Path, *, table_path: str, rows: np.ndarray) -> int:
        """Append ``rows`` to the table at ``table_path``; return its row count."""
        ...

    def set_table_field(
        self,
        path: str | Path,
        *,
        table_path: str,
        field: str,
        value: object,
        row: int = 0,
    ) -> bool:
        """Set one field of one row of a table in place; ``False`` when absent.

        This is the cheap counterpart of a rewrite for the metadata a growing
        file has to keep truthful (``NUMBER_OF_INTEGRATIONS``, ``UTC_END``,
        ``OBSERVATION_STATUS``). A missing table or field is *not* an error: it
        means the file predates the field, and the caller decides what to do.
        """
        ...
