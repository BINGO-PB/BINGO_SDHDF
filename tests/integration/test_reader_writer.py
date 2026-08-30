"""tests/integration/test_reader_writer.py

Integration tests for the h5py reader/writer behavior against the reference
template and synthetic files.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Reader, Hdf5Writer
from bingo_sdhdf.domain.data_model import DatasetNode, GroupNode, LazyDataset, SdhdfDocument
from bingo_sdhdf.domain.schema_model import FieldSchema


@pytest.fixture
def reader() -> Hdf5Reader:
    return Hdf5Reader()


@pytest.fixture
def writer() -> Hdf5Writer:
    return Hdf5Writer()


def test_read_reports_header_version(template_path: Path, reader: Hdf5Reader) -> None:
    document = reader.read(template_path, lazy=False)
    assert document.version == "4.0"
    assert document.root.sdhdf_class == "sdhdf_file"


def test_read_lazy_defers_payloads(template_path: Path, reader: Hdf5Reader) -> None:
    document = reader.read(template_path, lazy=True)
    node = document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(node, DatasetNode)
    assert isinstance(node.data, LazyDataset)
    payload = node.data.load()
    assert payload.shape == (1, 4, 1024, 1)


def test_read_eager_materializes_payloads(template_path: Path, reader: Hdf5Reader) -> None:
    document = reader.read(template_path, lazy=False)
    node = document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(node, DatasetNode)
    assert isinstance(node.data, np.ndarray)
    assert node.data.shape == (1, 4, 1024, 1)


def test_read_table_fields_and_data(template_path: Path, reader: Hdf5Reader) -> None:
    document = reader.read(template_path, lazy=False)
    node = document.find("metadata/beam_parameters")
    assert isinstance(node, DatasetNode)
    assert node.fields is not None
    labels = [field.name for field in node.fields]
    assert labels == ["LABEL", "NUMBER_OF_BANDS", "SOURCE", "RIGHT_ASCENSION", "DECLINATION"]
    row = node.data[0]  # type: ignore[index]
    assert row["LABEL"] == b"beam_0"
    assert row["NUMBER_OF_BANDS"] == 1


def test_read_non_sdhdf_raises(tmp_path: Path, reader: Hdf5Reader) -> None:
    path = tmp_path / "plain.hdf"
    with h5py.File(path, "w") as f:
        f.create_dataset("x", data=np.zeros(3))
    with pytest.raises(ValueError, match="not an SDHDF file"):
        reader.read(path, lazy=False)


def test_write_read_back_synthetic(tmp_path: Path, reader: Hdf5Reader, writer: Hdf5Writer) -> None:
    document = _synthetic_document()
    path = tmp_path / "synthetic.hdf"
    writer.write(document, path)

    with h5py.File(path, "r") as f:
        data = f["beam_0/band_0/astronomy_data/data"]
        assert data.attrs["SDHDF_CLASS"][0][2] == b"sdhdf_waterfall"
        assert data.dims[2].label == "frequency"
        attached = list(data.dims[2].keys())
        assert len(attached) == 1

        frequency = f["beam_0/band_0/astronomy_data/frequency"]
        assert frequency.attrs["CLASS"] == b"DIMENSION_SCALE"
        assert frequency.attrs["UNIT"][0][2] == b"MHz"

    back = reader.read(path, lazy=False)
    assert back.version == "4.0"
    assert back.find("beam_0/band_0/astronomy_data/data") is not None


def _synthetic_document() -> SdhdfDocument:
    astronomy = GroupNode(
        name="astronomy_data",
        sdhdf_class="sdhdf_data",
        description="SDHDF group containing observation data",
        datasets={
            "frequency": DatasetNode(
                name="frequency",
                sdhdf_class="sdhdf_frequency",
                description="Channel centre frequencies",
                unit="MHz",
                dimension_labels=("time", "frequency"),
                dtype="float32",
                shape=(1, 8),
                data=np.arange(8, dtype="f4").reshape(1, 8),
            ),
            "data": DatasetNode(
                name="data",
                sdhdf_class="sdhdf_waterfall",
                description="SDHDF astronomy data",
                unit="counts",
                dimension_labels=("time", "None", "frequency", "bin"),
                dtype="float32",
                shape=(1, 1, 8, 1),
                data=np.ones((1, 1, 8, 1), dtype="f4"),
            ),
        },
    )
    band = GroupNode(
        name="band_0",
        sdhdf_class="sdhdf_band",
        description="SDHDF group containing data products specific to the frequency band",
        groups={"astronomy_data": astronomy},
    )
    beam = GroupNode(
        name="beam_0",
        sdhdf_class="sdhdf_beam",
        description="SDHDF group containing data products specific to the antenna beam",
        groups={"band_0": band},
    )
    metadata = GroupNode(
        name="metadata",
        sdhdf_class="sdhdf_metadata",
        description="SDHDF group containing observation metadata",
        datasets={"primary_header": _primary_header()},
    )
    root = GroupNode(
        name="/",
        sdhdf_class="sdhdf_file",
        description="SDHDF format file or root_ID",
        groups={"beam_0": beam, "metadata": metadata},
    )
    return SdhdfDocument(version="4.0", root=root)


def _primary_header() -> DatasetNode:
    fields = (
        FieldSchema(
            name="HEADER_DEFINITION",
            dtype="|S5",
            description="File format definition",
            default="SDHDF",
        ),
        FieldSchema(
            name="HEADER_DEFINITION_VERSION",
            dtype="|S3",
            description="File format definition version",
            default="4.0",
        ),
        FieldSchema(name="FILE_FORMAT", dtype="|S3", description="File format", default="HDF"),
        FieldSchema(
            name="FILE_FORMAT_VERSION",
            dtype="|S3",
            description="File format version",
            default="5.0",
        ),
        FieldSchema(
            name="NUMBER_OF_BEAMS", dtype="int64", description="Number of beams", default="1"
        ),
    )
    dtype = np.dtype([(field.name, np.dtype(field.dtype)) for field in fields])
    row = np.array(
        [(b"SDHDF", b"4.0", b"HDF", b"5.0", 1)],
        dtype=dtype,
    )
    return DatasetNode(
        name="primary_header",
        sdhdf_class="sdhdf_table",
        description="General observation metadata",
        fields=fields,
        shape=(1,),
        data=row,
    )
