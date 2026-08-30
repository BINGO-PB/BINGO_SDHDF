"""tests/unit/test_rows.py

Unit tests for the shared table-row helpers (``coerce_value``,
``fill_rows``, ``append_row``, ``table_dtype``).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import numpy as np

from bingo_sdhdf.application.rows import append_row, coerce_value, fill_rows, table_dtype
from bingo_sdhdf.domain.schema_model import FieldSchema


def _fields() -> tuple[FieldSchema, ...]:
    return (
        FieldSchema(name="LABEL", dtype="|S8"),
        FieldSchema(name="NUMBER", dtype="int64"),
        FieldSchema(name="FREQ", dtype="float64"),
    )


def test_table_dtype_compound() -> None:
    dtype = table_dtype(_fields())
    assert dtype.names == ("LABEL", "NUMBER", "FREQ")
    assert dtype["NUMBER"] == np.dtype("int64")


def test_coerce_string_field() -> None:
    assert coerce_value("hi", np.dtype("S8")) == b"hi"
    assert coerce_value(None, np.dtype("S8")) == b"None"
    assert coerce_value(b"raw", np.dtype("S8")) == b"raw"  # bytes pass through


def test_coerce_numeric_field() -> None:
    assert coerce_value(None, np.dtype("int64")) == 0  # absent number -> 0
    assert coerce_value("42", np.dtype("int64")) == 42
    assert coerce_value(3.5, np.dtype("float64")) == 3.5


def test_fill_rows_builds_structured_array() -> None:
    rows = [
        {"LABEL": "band_0", "NUMBER": 2, "FREQ": "100.5"},
        {"LABEL": "band_1", "NUMBER": "3", "FREQ": None},
    ]
    array = fill_rows(_fields(), rows)
    assert array.shape == (2,)
    assert array["LABEL"][0] == b"band_0"
    assert array["NUMBER"][1] == 3
    assert array["FREQ"][0] == 100.5
    assert array["FREQ"][1] == 0.0


def test_append_row_extends_and_appends() -> None:
    current = fill_rows(_fields(), [{"LABEL": "a", "NUMBER": 1, "FREQ": 1.0}])
    extended = append_row(_fields(), current, {"LABEL": "b", "NUMBER": 2, "FREQ": 2.0})
    assert extended.shape == (2,)
    assert extended["LABEL"][1] == b"b"
    assert extended["NUMBER"][1] == 2
    # appending to no current rows starts from an empty array
    fresh = append_row(_fields(), None, {"LABEL": "c", "NUMBER": 3, "FREQ": 3.0})
    assert fresh.shape == (1,)
    assert fresh["LABEL"][0] == b"c"
