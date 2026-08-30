"""tests/integration/test_validate_file.py

Integration tests for schema validation of real SDHDF files (template and
created BINGO files).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np

from bingo_sdhdf.factory import create_sdhdf, validate_sdhdf


def test_created_bingo_file_validates_against_bingo_schema(tmp_path: Path) -> None:
    path = tmp_path / "bingo.hdf"
    create_sdhdf(path)
    report = validate_sdhdf(path, version="bingo-1.0")
    assert report.ok, report.errors
    assert report.warnings == ()


def test_template_validates_against_base_schema(template_path: Path) -> None:
    report = validate_sdhdf(template_path, version="4.0")
    assert report.ok, report.errors


def test_bingo_file_is_invalid_against_base_schema(tmp_path: Path) -> None:
    # The BINGO variant replaces the v4.0 placeholder tables (whose only column
    # is "0"), so a BINGO file legitimately fails strict v4.0 validation.
    path = tmp_path / "bingo.hdf"
    create_sdhdf(path)
    report = validate_sdhdf(path, version="4.0")
    assert report.ok is False
    assert any("missing table field" in issue.message for issue in report.errors)
    assert any(issue.message == "unexpected dataset" for issue in report.warnings)


def test_corrupted_sdhdf_class_is_detected(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.hdf"
    create_sdhdf(path)
    with h5py.File(path, "a") as f:
        dataset = f["beam_0/band_0/astronomy_data/data"]
        attr = dataset.attrs["SDHDF_CLASS"]
        attr["default"] = np.bytes_(b"sdhdf_foo")
        dataset.attrs["SDHDF_CLASS"] = attr

    report = validate_sdhdf(path, version="bingo-1.0")
    assert report.ok is False
    assert any(
        "sdhdf_foo" in issue.message and "sdhdf_waterfall" in issue.message
        for issue in report.errors
    )
