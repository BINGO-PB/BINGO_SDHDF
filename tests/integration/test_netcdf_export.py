"""tests/integration/test_netcdf_export.py

Integration tests for the optional netCDF4 export adapter.

Skipped automatically when ``netCDF4`` is not installed (optional dependency,
project extra ``netcdf``).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from bingo_sdhdf.adapters.netcdf4 import NetcdfExporter
from bingo_sdhdf.factory import create_sdhdf, export_netcdf, read_sdhdf


@pytest.fixture(scope="module")
def nc() -> Any:
    return pytest.importorskip("netCDF4")


def test_export_groups_and_data_arrays(tmp_path: Path, nc: Any) -> None:
    src = tmp_path / "src.hdf"
    create_sdhdf(src)
    out = tmp_path / "out.nc"
    export_netcdf(src, out)

    with nc.Dataset(out) as dataset:
        assert dataset.SDHDF_CLASS == "sdhdf_file"
        assert dataset["beam_0"].SDHDF_CLASS == "sdhdf_beam"
        data = dataset["beam_0/band_0/astronomy_data/data"]
        assert data.SDHDF_CLASS == "sdhdf_waterfall"
        assert data.shape == (1, 2, 1500, 1)
        assert data.UNIT == "counts"
        frequency = dataset["beam_0/band_0/astronomy_data/frequency"]
        assert frequency.shape == (1, 1500)


def test_export_table_as_group(tmp_path: Path, nc: Any) -> None:
    src = tmp_path / "src.hdf"
    create_sdhdf(src)
    out = tmp_path / "out.nc"
    export_netcdf(src, out)

    with nc.Dataset(out) as dataset:
        primary = dataset["metadata/primary_header"]
        assert primary.SDHDF_CLASS == "sdhdf_table"
        assert primary["INSTRUMENT"][:].tolist() == ["BINGO"]
        assert primary["NUMBER_OF_BEAMS"][:].tolist() == [28]
        controller = dataset["configuration/controller_configuration"]
        assert "IP" in controller.variables
        assert "OTHER_PYTHON_LIBRARIES" in controller.variables


def test_export_handles_lazy_document(tmp_path: Path, nc: Any) -> None:
    src = tmp_path / "src.hdf"
    create_sdhdf(src)
    document = read_sdhdf(src, lazy=True)  # table payloads are lazy handles
    out = tmp_path / "lazy.nc"
    NetcdfExporter().export(document, out)

    with nc.Dataset(out) as dataset:
        assert dataset["metadata/primary_header"]["INSTRUMENT"][:].tolist() == ["BINGO"]


def test_export_preserves_array_values(tmp_path: Path, nc: Any) -> None:
    src = tmp_path / "src.hdf"
    create_sdhdf(src)
    out = tmp_path / "out.nc"
    export_netcdf(src, out)

    with nc.Dataset(out) as dataset:
        data = dataset["beam_0/band_0/astronomy_data/data"]
        np.testing.assert_array_equal(data[:], np.zeros((1, 2, 1500, 1), dtype="f4"))
