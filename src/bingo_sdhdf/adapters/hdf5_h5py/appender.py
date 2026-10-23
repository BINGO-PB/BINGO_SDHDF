"""src/bingo_sdhdf/adapters/hdf5_h5py/appender.py

h5py-backed :class:`~bingo_sdhdf.ports.storage.StorageAppenderPort`.

Growing a file in place instead of rewriting it is what makes a chunked
acquisition affordable: the target datasets are declared resizable in the
schema (``layout.maxshape``, one integration per chunk for the waterfalls), so
an append resizes the dataspace and writes only the new block. Nothing else in
the file is touched — the cost is proportional to the new data, not to what is
already recorded (docs/adr/0011).

A file written *before* the layout was declared carries contiguous datasets
with a fixed shape; appending there is impossible by construction, so these
methods refuse with :class:`~bingo_sdhdf.ports.storage.AppendNotSupportedError`
rather than silently rewriting (the caller rebuilds the file or falls back).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import h5py
import numpy as np

from bingo_sdhdf.ports.storage import AppendNotSupportedError


def _require_appendable(ds: h5py.Dataset, path: str) -> None:
    """Raise when ``ds`` cannot grow along axis 0."""
    maxshape = ds.maxshape
    if ds.chunks is not None and maxshape is not None and maxshape[0] is None:
        return
    message = (
        f"{path}: not appendable (contiguous or fixed first axis, "
        f"chunks={ds.chunks}, maxshape={maxshape}); rebuild the file with the "
        f"schema layout (``sdhdf repair --rebuild-layout``)"
    )
    raise AppendNotSupportedError(message)


class Hdf5Appender:
    """Appends integrations and table rows to an existing SDHDF file."""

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

        Returns the total number of integrations after the append. The time and
        frequency axes, when given, grow by the same amount, so the waterfall
        and its scales never disagree about how many integrations exist.
        ``times_s`` are seconds since the file's ``UTC_START`` (float64).
        """
        block = np.asarray(payload)
        with h5py.File(path, "r+") as handle:
            dataset = handle[data_path]
            _require_appendable(dataset, data_path)
            if block.ndim != dataset.ndim:
                message = (
                    f"{data_path}: expected a {dataset.ndim}-d block, got {block.ndim}-d "
                    f"(shape {block.shape})"
                )
                raise ValueError(message)
            start = int(dataset.shape[0])
            dataset.resize(start + block.shape[0], axis=0)
            dataset[start:] = block
            total = int(dataset.shape[0])
            if time_path is not None and times_s is not None:
                _append_time_axis(handle, time_path, times_s, start, block.shape[0])
            if frequency_path is not None and frequencies_mhz is not None:
                _append_frequency_axis(
                    handle, frequency_path, frequencies_mhz, start, block.shape[0]
                )
        return total

    def append_table_rows(self, path: str | Path, *, table_path: str, rows: np.ndarray) -> int:
        """Append ``rows`` to the table at ``table_path``; return its row count."""
        block = np.asarray(rows)
        with h5py.File(path, "r+") as handle:
            table = handle[table_path]
            _require_appendable(table, table_path)
            if block.dtype.names != table.dtype.names:
                message = (
                    f"{table_path}: row fields {block.dtype.names} do not match the table's "
                    f"{table.dtype.names}"
                )
                raise ValueError(message)
            start = int(table.shape[0])
            table.resize(start + block.shape[0], axis=0)
            table[start:] = block
            return int(table.shape[0])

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

        Tables are read and rewritten whole, but a metadata table holds a
        handful of rows (bytes), so this stays a constant-cost operation next to
        the waterfall it accompanies.
        """
        with h5py.File(path, "r+") as handle:
            if table_path not in handle:
                return False
            table = handle[table_path]
            if field not in (table.dtype.names or ()):
                return False
            if int(table.shape[0]) <= row:
                return False
            rows = table[:]
            rows[field][row] = value
            table[:] = rows
            return True


def _append_time_axis(
    handle: h5py.File, time_path: str, times_s: Sequence[float], start: int, added: int
) -> None:
    """Grow the per-integration time scale to match the waterfall.

    The axis must describe exactly the ``start`` integrations the waterfall had
    before this append, and exactly ``added`` times must be given: one time per
    new integration, which is what keeps the two axes from drifting apart.
    ``times_s`` are seconds since the file's ``UTC_START``; they are stored in
    the axis' own ``float64`` dtype, so a sub-second cadence stays exact.
    """
    axis = handle[time_path]
    _require_appendable(axis, time_path)
    if int(axis.shape[0]) != start:
        message = (
            f"{time_path}: {int(axis.shape[0])} timestamps for {start} integrations; "
            "the time axis and the waterfall disagree"
        )
        raise ValueError(message)
    times: np.ndarray = np.asarray(times_s, dtype=axis.dtype)
    if times.ndim != 1:
        message = f"{time_path}: expected a 1-d sequence of times, got shape {times.shape}"
        raise ValueError(message)
    if times.shape[0] != added:
        message = (
            f"{time_path}: {times.shape[0]} timestamps for {added} new integrations; "
            "the time axis and the waterfall disagree"
        )
        raise ValueError(message)
    axis.resize(start + times.shape[0], axis=0)
    axis[start:] = times


def _append_frequency_axis(
    handle: h5py.File,
    frequency_path: str,
    frequencies: np.ndarray,
    start: int,
    added: int,
) -> None:
    """Grow the per-integration channel axis to match the waterfall.

    The frequency axis is ``(integrations, channels)`` in SDHDF v4.0, so it
    grows with the data: a channel drift between integrations stays
    representable instead of being flattened into one row that no longer
    describes them.
    """
    axis = handle[frequency_path]
    _require_appendable(axis, frequency_path)
    if int(axis.shape[0]) != start:
        message = (
            f"{frequency_path}: {int(axis.shape[0])} rows for {start} integrations; "
            "the frequency axis and the waterfall disagree"
        )
        raise ValueError(message)
    block = np.asarray(frequencies, dtype=axis.dtype)
    if block.ndim != 2 or block.shape != (added, int(axis.shape[1])):
        message = (
            f"{frequency_path}: expected a ({added}, {int(axis.shape[1])}) block, got {block.shape}"
        )
        raise ValueError(message)
    axis.resize(start + block.shape[0], axis=0)
    axis[start:] = block
