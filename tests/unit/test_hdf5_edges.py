"""tests/unit/test_hdf5_edges.py

Isolated unit tests for the h5py reader/writer adapters' edge cases: missing
payload metadata, waterfalls without a frequency scale, non-SDHDF attributes
on disk, and unusual dtypes.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Reader, Hdf5Writer
from bingo_sdhdf.domain.data_model import DatasetNode, GroupNode, SdhdfDocument


def _node(name: str, sdhdf_class: str, **kwargs) -> DatasetNode:
    return DatasetNode(name=name, sdhdf_class=sdhdf_class, **kwargs)


def _document(*datasets: tuple[str, DatasetNode]) -> SdhdfDocument:
    root = GroupNode(name="/", sdhdf_class="sdhdf_file", description="root")
    for name, dataset in datasets:
        root.datasets[name] = dataset
    return SdhdfDocument(version="4.0", root=root)


def _write_triplet(h5obj, name: str, description: str, unit: str, value: str) -> None:
    dtype = np.dtype(
        [
            ("description", f"S{len(description)}"),
            ("unit", f"S{len(unit)}"),
            ("default", f"S{len(value)}"),
        ]
    )
    h5obj.attrs[name] = np.array([(description, unit, value)], dtype=dtype)


def test_writer_rejects_dataset_without_dtype_or_data(tmp_path: Path) -> None:
    document = _document(("orphan", _node("orphan", "sdhdf_table")))
    with pytest.raises(ValueError, match="has no dtype and no data"):
        Hdf5Writer().write(document, str(tmp_path / "bad.hdf"))


def test_writer_waterfall_without_frequency_scale(tmp_path: Path) -> None:
    data = _node(
        "data",
        "sdhdf_waterfall",
        dtype="float32",
        shape=(2, 4),
        dimension_labels=("time", "frequency"),
        data=np.zeros((2, 4), dtype="float32"),
    )
    path = tmp_path / "no_freq.hdf"
    Hdf5Writer().write(_document(("data", data)), path)
    with h5py.File(path, "r") as f:
        ds = f["data"]
        assert ds.dims[1].label == "frequency"
        # no sibling frequency scale to attach: dimension must have no scales
        assert list(ds.dims[1].keys()) == []


def test_writer_waterfall_label_not_found_skips_attach(tmp_path: Path) -> None:
    data = _node(
        "data",
        "sdhdf_waterfall",
        dtype="float32",
        shape=(2, 4),
        dimension_labels=("time", "bin"),  # no "frequency" label
        data=np.zeros((2, 4), dtype="float32"),
    )
    frequency = _node(
        "frequency",
        "sdhdf_frequency",
        dtype="float32",
        shape=(2, 4),
        dimension_labels=("time", "frequency"),
        data=np.zeros((2, 4), dtype="float32"),
    )
    path = tmp_path / "no_label.hdf"
    Hdf5Writer().write(_document(("data", data), ("frequency", frequency)), path)
    with h5py.File(path, "r") as f:
        assert list(f["data"].dims[1].keys()) == []


def _write_minimal_sdhdf_file(path: Path) -> None:
    """Hand-written minimal SDHDF file with extra non-SDHDF attributes."""
    with h5py.File(path, "w") as f:
        _write_triplet(f, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_file")
        _write_triplet(f, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "root")
        f.attrs["PLAIN_TEXT"] = "hello"
        f.attrs["PLAIN_COUNT"] = 7

        beam = f.create_group("beam_0")
        _write_triplet(beam, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_beam")
        _write_triplet(beam, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "beam")
        beam.attrs["PLAIN_EXTRA"] = "ignored"

        metadata = f.create_group("metadata")
        _write_triplet(metadata, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        _write_triplet(
            metadata, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "metadata"
        )
        header = metadata.create_group("primary_header")
        _write_triplet(header, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        _write_triplet(header, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "primary")
        _write_triplet(header, "HEADER_DEFINITION_VERSION", "header version", "None", "4.0")


def test_reader_ignores_non_sdhdf_attributes(tmp_path: Path) -> None:
    path = tmp_path / "extra_attrs.hdf"
    _write_minimal_sdhdf_file(path)
    document = Hdf5Reader().read(path, lazy=False)
    assert document.version == "4.0"
    assert document.root.sdhdf_class == "sdhdf_file"
    assert document.root.attributes == {}
    beam = document.root.group("beam_0")
    assert beam.sdhdf_class == "sdhdf_beam"
    assert beam.attributes == {}


def test_reader_void_dtype_name_fallback(tmp_path: Path) -> None:
    # h5py maps opaque types to ``void64``; the point here is that a void
    # dataset is read back as a plain data array without crashing.
    path = tmp_path / "void.hdf"
    with h5py.File(path, "w") as f:
        _write_triplet(f, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_file")
        _write_triplet(f, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "root")
        blob = f.create_dataset("blob", data=np.zeros(3, dtype="V8"))
        _write_triplet(blob, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_table")
        _write_triplet(blob, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "blob")
        metadata = f.create_group("metadata")
        _write_triplet(metadata, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        _write_triplet(
            metadata, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "metadata"
        )
        header = metadata.create_group("primary_header")
        _write_triplet(header, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        _write_triplet(header, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "primary")
        _write_triplet(header, "HEADER_DEFINITION_VERSION", "header version", "None", "4.0")
    document = Hdf5Reader().read(path, lazy=False)
    blob = document.find("blob")
    assert isinstance(blob, DatasetNode)
    assert blob.dtype == "void64"


def test_reader_dataset_unit_attribute(tmp_path: Path) -> None:
    path = tmp_path / "unit.hdf"
    with h5py.File(path, "w") as f:
        _write_triplet(f, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_file")
        _write_triplet(f, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "root")
        data = f.create_dataset("data", data=np.zeros(4, dtype="float32"))
        _write_triplet(data, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_waterfall")
        _write_triplet(data, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "data")
        _write_triplet(data, "UNIT", "Data unit", "None", "counts")
        metadata = f.create_group("metadata")
        _write_triplet(metadata, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        _write_triplet(
            metadata, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "metadata"
        )
        header = metadata.create_group("primary_header")
        _write_triplet(header, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        _write_triplet(header, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "primary")
        _write_triplet(header, "HEADER_DEFINITION_VERSION", "header version", "None", "4.0")
    document = Hdf5Reader().read(path, lazy=False)
    data = document.find("data")
    assert isinstance(data, DatasetNode)
    assert data.unit == "counts"
