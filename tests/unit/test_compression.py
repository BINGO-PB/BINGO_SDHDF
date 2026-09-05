"""tests/unit/test_compression.py

HDF5 dataset filters: gzip compression (round-trip + preserved through a
read-modify-write), unsupported filters rejected, and bitshuffle/parallel
fallbacks when optional dependencies are missing.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import warnings
from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf import factory as sdhdf_factory
from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Writer

_DTYPE = "<f4"


def _metadata() -> dict[str, object]:
    return {
        "project": {"REAL_USER": "t", "PROJECT_NAME": "T"},
        "observation": {"OBSERVER": "t"},
        "instrument": {"MODEL": "Skarab"},
        "receiver": {"RECEIVER_NAME": "R1"},
        "telescope": {"TELESCOPE_TYPE": "transit"},
        "beam": {"LABEL": "beam_0"},
        "band": {"LABEL": "band_0"},
    }


def _fill_waterfall(output: Path) -> None:
    document = sdhdf_factory.read_sdhdf(output, lazy=False)
    node = document.find("beam_0/band_0/astronomy_data/data")
    node.data = np.zeros((2, 1, 1500, 1), dtype=_DTYPE)
    node.shape = node.data.shape
    freq = document.find("beam_0/band_0/astronomy_data/frequency")
    axis = np.linspace(980.0, 1260.0, 1500, dtype=_DTYPE).reshape(1, 1500)
    freq.data = axis
    freq.shape = axis.shape
    sdhdf_factory.write_sdhdf(document, output)


def test_gzip_compression_roundtrip(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    sdhdf_factory.init_observation(
        output,
        metadata=_metadata(),
        beams=1,
        bands=1,
        compression="gzip",
        compression_opts=6,
    )
    _fill_waterfall(output)
    with h5py.File(output, "r") as handle:
        ds = handle["beam_0/band_0/astronomy_data/data"]
        assert ds.compression == "gzip"
        assert ds.compression_opts == 6


def test_compression_preserved_through_read_modify_write(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    sdhdf_factory.init_observation(
        output, metadata=_metadata(), beams=1, bands=1, compression="gzip"
    )
    _fill_waterfall(output)
    # a second read-modify-write keeps the filter (reader captures it)
    _fill_waterfall(output)
    with h5py.File(output, "r") as handle:
        assert handle["beam_0/band_0/astronomy_data/data"].compression == "gzip"


def test_unsupported_compression_raises(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    with pytest.raises(ValueError, match="unsupported compression"):
        sdhdf_factory.init_observation(
            output, metadata=_metadata(), beams=1, bands=1, compression="lz4x"
        )


def test_bitshuffle_warns_when_plugin_missing(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sdhdf_factory.init_observation(
            output, metadata=_metadata(), beams=1, bands=1, compression="bitshuffle"
        )
    assert output.exists()
    assert any("bitshuffle" in str(item.message) for item in caught)


def test_parallel_write_falls_back_to_serial(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    sdhdf_factory.init_observation(output, metadata=_metadata(), beams=1, bands=1)
    document = sdhdf_factory.read_sdhdf(output, lazy=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        Hdf5Writer().write(document, tmp_path / "obs_par.hdf", parallel=True)
    assert (tmp_path / "obs_par.hdf").exists()
    # without mpi4py a serial fallback warning is emitted (best effort)
    assert any("mpi4py" in str(item.message) for item in caught)
