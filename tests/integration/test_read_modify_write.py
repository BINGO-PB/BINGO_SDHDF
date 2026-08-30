"""tests/integration/test_read_modify_write.py

Full read→modify→write cycles: load a file into the domain tree, mutate table
rows and data payloads, persist, then re-read and verify the changes survived.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from bingo_sdhdf.factory import (
    create_sdhdf,
    read_sdhdf,
    validate_sdhdf,
    visualize_sdhdf,
    write_sdhdf,
)


def test_modify_template_data_array_persists(template_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "modified_template.hdf"
    document = read_sdhdf(template_path, lazy=False)
    data = document.find("beam_0/band_0/astronomy_data/data")
    assert data.data is not None
    data.data = np.full(data.shape, 3.5, dtype=np.float32)
    write_sdhdf(document, output)

    reread = read_sdhdf(output, lazy=False)
    modified = reread.find("beam_0/band_0/astronomy_data/data")
    assert modified.dtype == "float32"
    assert modified.shape == (1, 4, 1024, 1)
    np.testing.assert_allclose(modified.data, 3.5)


def test_modify_template_table_row_persists(template_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "modified_row.hdf"
    document = read_sdhdf(template_path, lazy=False)
    band_parameters = document.find("beam_0/metadata/band_parameters")
    assert band_parameters.data is not None
    old = band_parameters.data["CENTRE_FREQUENCY"][0]
    band_parameters.data["CENTRE_FREQUENCY"][0] = old + 1
    write_sdhdf(document, output)

    reread = read_sdhdf(output, lazy=False)
    new = reread.find("beam_0/metadata/band_parameters").data["CENTRE_FREQUENCY"][0]
    assert new == old + 1


def test_modify_primary_header_persists(template_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "modified_header.hdf"
    document = read_sdhdf(template_path, lazy=False)
    primary = document.find("metadata/primary_header")
    assert primary.data is not None
    primary.data["TELESCOPE"][0] = b"GBT"  # fits the |S4 field
    write_sdhdf(document, output)

    reread = read_sdhdf(output, lazy=False)
    assert reread.find("metadata/primary_header").data["TELESCOPE"][0] == b"GBT"


def test_bingo_modify_data_array_stays_valid(tmp_path: Path) -> None:
    path = tmp_path / "obs.hdf"
    create_sdhdf(path)
    document = read_sdhdf(path, lazy=False)
    data = document.find("beam_0/band_0/astronomy_data/data")
    assert data.data is not None
    data.data = np.ones(data.shape, dtype=np.float32)
    write_sdhdf(document, path)

    reread = read_sdhdf(path, lazy=False)
    assert reread.find("beam_0/band_0/astronomy_data/data").dtype == "float32"
    np.testing.assert_allclose(reread.find("beam_0/band_0/astronomy_data/data").data, 1.0)
    report = validate_sdhdf(path, version="bingo-1.0")
    assert report.ok, report.errors


def test_visualize_sdhdf_factory(tmp_path: Path) -> None:
    path = tmp_path / "obs.hdf"
    create_sdhdf(path)
    text = visualize_sdhdf(path)
    assert "/  [sdhdf_file]" in text
    assert "beam_0  [sdhdf_beam]" in text
    assert "controller_configuration  [sdhdf_table" in text
