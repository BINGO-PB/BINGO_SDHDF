"""tests/legacy/test_sdhdf_27.py

Tests for the frozen Python 2.7-compatible legacy line ``sdhdf_27``,
including interoperability with the modern ``bingo_sdhdf`` package at the
file-format level.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import sdhdf_27

from bingo_sdhdf.factory import create_sdhdf, read_sdhdf, validate_sdhdf


def test_read_modern_bingo_file(tmp_path: Path) -> None:
    src = tmp_path / "modern.hdf"
    create_sdhdf(src)
    tree = sdhdf_27.read_sdhdf(str(src))
    assert tree["version"] == "4.0"
    assert tree["root"]["sdhdf_class"] == "sdhdf_file"
    assert "beam_0" in tree["root"]["groups"]
    assert "metadata" in tree["root"]["groups"]
    primary = tree["root"]["groups"]["metadata"]["datasets"]["primary_header"]
    assert primary["rows"][0]["INSTRUMENT"] == "BINGO"
    assert primary["rows"][0]["NUMBER_OF_BEAMS"] == 28


def test_roundtrip_read_write_read(tmp_path: Path) -> None:
    src = tmp_path / "a.hdf"
    dst = tmp_path / "b.hdf"
    create_sdhdf(src)
    tree = sdhdf_27.read_sdhdf(str(src))
    sdhdf_27.write_sdhdf(tree, str(dst))
    again = sdhdf_27.read_sdhdf(str(dst))
    assert again["version"] == tree["version"]
    assert again["root"]["sdhdf_class"] == tree["root"]["sdhdf_class"]
    assert set(again["root"]["groups"]) == set(tree["root"]["groups"])
    data = again["root"]["groups"]["beam_0"]["groups"]["band_0"]["groups"]["astronomy_data"][
        "datasets"
    ]["data"]
    assert data["dimension_labels"] == ["time", "None", "frequency", "bin"]
    assert tuple(data["data"].shape) == (1, 2, 1500, 1)


def test_legacy_written_file_readable_by_modern(tmp_path: Path) -> None:
    src = tmp_path / "modern.hdf"
    dst = tmp_path / "legacy.hdf"
    create_sdhdf(src)
    sdhdf_27.write_sdhdf(sdhdf_27.read_sdhdf(str(src)), str(dst))

    document = read_sdhdf(dst, lazy=False)
    assert document.version == "4.0"
    primary = document.find("metadata/primary_header")
    assert primary.data is not None and primary.data["INSTRUMENT"][0] == b"BINGO"
    assert primary.data["NUMBER_OF_BEAMS"][0] == 28
    data = document.find("beam_0/band_0/astronomy_data/data")
    assert data.dtype == "float32"
    assert data.shape == (1, 2, 1500, 1)


def test_legacy_written_file_validates_against_bingo_schema(tmp_path: Path) -> None:
    src = tmp_path / "modern.hdf"
    dst = tmp_path / "legacy.hdf"
    create_sdhdf(src)
    sdhdf_27.write_sdhdf(sdhdf_27.read_sdhdf(str(src)), str(dst))
    report = validate_sdhdf(dst, version="bingo-1.0")
    assert report.ok, report.errors
