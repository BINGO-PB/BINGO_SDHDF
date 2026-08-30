"""tests/integration/test_create_sdhdf.py

Integration tests for schema-driven SDHDF file creation: create from the BINGO
schema, read back, and verify structure, metadata, array shapes, and dimension
scales.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Writer
from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.domain.data_model import DatasetNode
from bingo_sdhdf.factory import create_sdhdf, read_sdhdf


@pytest.fixture
def schema_dir(schemas_dir: Path) -> Path:
    return schemas_dir


def test_create_empty_file_roundtrip(tmp_path: Path, schema_dir: Path) -> None:
    path = tmp_path / "empty.hdf"
    create_sdhdf(path)
    document = read_sdhdf(path, lazy=False)
    # BINGO files declare SDHDF v4.0 (see docs/bingo_schema.md §6.8); the
    # bingo-1.0 variant is the schema registry key, not a file header value.
    assert document.version == "4.0"
    primary = document.find("metadata/primary_header")
    assert isinstance(primary, DatasetNode)
    assert primary.data is not None and primary.data["INSTRUMENT"][0] == b"BINGO"


def test_create_with_beams_and_bands(tmp_path: Path, schema_dir: Path) -> None:
    path = tmp_path / "multi.hdf"
    create_sdhdf(path, beams=2, bands=2)
    with h5py.File(path, "r") as f:
        assert "beam_0" in f and "beam_1" in f
        assert "beam_0/band_0" in f and "beam_0/band_1" in f
        band_parameters = f["beam_0/metadata/band_parameters"]
        assert band_parameters.shape == (2,)
        data = f["beam_0/band_0/astronomy_data/data"]
        assert data.shape == (1, 2, 1500, 1)
        assert data.dtype == np.float32


def test_create_materializes_arrays_and_scales(tmp_path: Path, schema_dir: Path) -> None:
    path = tmp_path / "arrays.hdf"
    create_sdhdf(path)
    with h5py.File(path, "r") as f:
        data = f["beam_0/band_0/astronomy_data/data"]
        assert data.shape == (1, 2, 1500, 1)
        assert len(list(data.dims[2].keys())) == 1  # frequency scale attached
        assert data.dims[2].label == "frequency"
        frequency = f["beam_0/band_0/astronomy_data/frequency"]
        assert frequency.attrs["CLASS"] == b"DIMENSION_SCALE"
        assert frequency.shape == (1, 1500)
        weights = f["beam_0/band_0/astronomy_data/weights"]
        assert weights.shape == (1, 2, 1500, 1)


def test_builder_full_roundtrip(tmp_path: Path, schema_dir: Path) -> None:
    builder = SdhdfBuilder(JsonSchemaRepository(schema_dir), "bingo-1.0")
    builder.fill_defaults()
    builder.set_row(
        "metadata/primary_header",
        {"REAL_USER": "A. Observer", "PROJECT_NAME": "BINGO Pilot", "NUMBER_OF_BEAMS": 28},
    )
    builder.set_row(
        "configuration/controller_configuration",
        {"IP": "10.0.0.1", "MAC": "aa:bb:cc:dd:ee:ff", "HOSTNAME": "bingo-acq"},
    )
    builder.set_other_libraries(
        python=["numpy"],
        c=["hdf5"],
        config={"c": {"hdf5": "1.14.3"}},
    )
    builder.set_row(
        "configuration/instrument_configuration",
        {
            "NAME": "skarab-01",
            "MODEL": "Skarab",
            "CONNECTION_TYPE": "40GbE",
            "BITSTREAM_HASH": "a" * 64,
        },
    )
    path = tmp_path / "custom.hdf"
    builder.write(path, writer=Hdf5Writer())

    document = read_sdhdf(path, lazy=False)
    primary = document.find("metadata/primary_header")
    assert isinstance(primary, DatasetNode)
    assert primary.data is not None and primary.data["REAL_USER"][0] == b"A. Observer"
    assert primary.data["PROJECT_NAME"][0] == b"BINGO Pilot"

    controller = document.find("configuration/controller_configuration")
    assert isinstance(controller, DatasetNode)
    assert controller.data is not None
    assert controller.data["IP"][0] == b"10.0.0.1"
    assert controller.data["HOSTNAME"][0] == b"bingo-acq"
    assert controller.data["OTHER_PYTHON_LIBRARIES"][0].startswith(b"numpy=")
    assert controller.data["OTHER_C_LIBRARIES"][0] == b"hdf5=1.14.3"

    instrument = document.find("configuration/instrument_configuration")
    assert isinstance(instrument, DatasetNode)
    assert instrument.data is not None
    assert instrument.data["MODEL"][0] == b"Skarab"
    assert instrument.data["CONNECTION_TYPE"][0] == b"40GbE"
    assert instrument.data["BITSTREAM_HASH"][0] == b"a" * 64
