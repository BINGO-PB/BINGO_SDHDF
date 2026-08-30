"""src/bingo_sdhdf/application/rows.py

Shared helpers for building and appending rows in SDHDF table datasets
(compound numpy dtypes with per-field coercion).

Used by the file builder (:mod:`bingo_sdhdf.application.create`) and the
history/provenance recorder (:mod:`bingo_sdhdf.application.history`).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

from bingo_sdhdf.domain.schema_model import FieldSchema

__all__ = ["append_row", "coerce_value", "fill_rows", "table_dtype"]


def table_dtype(fields: Sequence[FieldSchema]) -> np.dtype:
    """Build the compound dtype for a table from its field schemas."""
    return np.dtype([(field.name, np.dtype(field.dtype)) for field in fields])


def coerce_value(value: object, dtype: np.dtype) -> object:
    """Coerce a row value into a numpy field dtype.

    Absent strings become the SDHDF ``"None"`` marker; absent numbers become
    ``0``; string numerics are cast via ``float`` (integral values truncate
    cleanly into int fields).
    """
    if np.issubdtype(dtype, np.bytes_):
        if value is None:
            return b"None"
        if isinstance(value, bytes):
            return value
        return str(value).encode()
    if value is None:
        return 0
    if isinstance(value, str):
        return float(value)
    return value


def fill_rows(fields: Sequence[FieldSchema], rows: Sequence[Mapping[str, object]]) -> np.ndarray:
    """Build a structured array with one row per mapping in ``rows``."""
    dtype = table_dtype(fields)
    array: np.ndarray = np.zeros(len(rows), dtype=dtype)
    for index, row in enumerate(rows):
        for name, value in row.items():
            array[index][name] = coerce_value(value, dtype[name])
    return array


def append_row(
    fields: Sequence[FieldSchema],
    current: np.ndarray | None,
    values: Mapping[str, object],
) -> np.ndarray:
    """Return a new array with ``current`` rows plus one row from ``values``."""
    dtype = table_dtype(fields)
    existing = current.shape[0] if current is not None else 0
    array: np.ndarray = np.zeros(existing + 1, dtype=dtype)
    if existing:
        array[:existing] = current
    for name, value in values.items():
        array[existing][name] = coerce_value(value, dtype[name])
    return array
