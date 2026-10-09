"""tests/unit/test_streaming.py

The append-only (streaming) SDHDF path: a file created resizable, grown by
appending integration rows and provenance rows, and stamped in place for the
closing facts -- never rewritten whole.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np

from bingo_sdhdf import factory

_METADATA = {
    "project": {
        "PROJECT_ID": "T",
        "PROJECT_NAME": "test",
        "PROJECT_PI": "pi",
        "REAL_USER": "user",
    },
    "observation": {"OBSERVER": "obs", "INSTRUMENT": "UIRAPURU", "TELESCOPE": "UIRAPURU"},
    "instrument": {"NAME": "backend", "FFT_LENGTH": 4096, "CHANNEL_BANDWIDTH": 91552.734375},
    "receiver": {"RECEIVER_NAME": "REC"},
    "telescope": {"TELESCOPE_TYPE": "transit"},
    "band": {
        "NUMBER_OF_CHANNELS": 4096,
        "NUMBER_OF_POLARISATIONS": 4,
        "CENTRE_FREQUENCY": 1120.0,
        "LOW_FREQUENCY": 932.5,
        "HIGH_FREQUENCY": 1307.5,
    },
}

_WATERFALL = "beam_0/band_0/astronomy_data/data"


def _create(path: Path) -> None:
    factory.create_streaming(path, metadata=_METADATA, include_system=False)


def test_waterfall_starts_empty_and_resizable(tmp_path: Path) -> None:
    path = tmp_path / "stream.hdf"
    _create(path)
    with h5py.File(path, "r") as f:
        data = f[_WATERFALL]
        assert data.shape == (0, 4, 4096, 1)
        assert data.maxshape == (None, 4, 4096, 1)
        assert data.chunks is not None  # HDF5 can only resize chunked datasets
        history = f["metadata/history"]
        assert history.shape == (0,)


def test_append_integrations_grows_in_place(tmp_path: Path) -> None:
    path = tmp_path / "stream.hdf"
    _create(path)
    size_before = path.stat().st_size
    assert (
        factory.append_integrations(
            path, np.ones((3, 4, 4096, 1), dtype="<f4"), dataset_path=_WATERFALL
        )
        == 3
    )
    assert (
        factory.append_integrations(
            path, np.full((2, 4, 4096, 1), 7.0, dtype="<f4"), dataset_path=_WATERFALL
        )
        == 5
    )
    document = factory.read_sdhdf(path, lazy=False)
    data = document.find(_WATERFALL)
    assert data.data.shape == (5, 4, 4096, 1)
    assert data.data[0, 0, 0, 0] == 1.0
    assert data.data[4, 0, 0, 0] == 7.0
    # appending rows writes only those rows: the file grows by the data, not by
    # a rewrite of everything already there
    assert path.stat().st_size > size_before


def test_append_history_and_stamp(tmp_path: Path) -> None:
    path = tmp_path / "stream.hdf"
    _create(path)
    factory.append_integrations(
        path, np.ones((2, 4, 4096, 1), dtype="<f4"), dataset_path=_WATERFALL
    )
    assert factory.append_history(path, process="uirapuru_record", description="chunk 1") == 1
    assert factory.append_history(path, process="uirapuru_record", description="chunk 2") == 2
    assert factory.stamp_row(path, "beam_0/metadata/band_parameters", {"NUMBER_OF_INTEGRATIONS": 2})
    assert factory.set_dataset_attribute(path, _WATERFALL, "PRODUCT_TYPE", "xx,yy,re_xy,im_xy")

    document = factory.read_sdhdf(path, lazy=False)
    history = document.find("metadata/history")
    assert history.data.shape == (2,)
    band = document.find("beam_0/metadata/band_parameters")
    assert int(band.data["NUMBER_OF_INTEGRATIONS"][0]) == 2
    product = document.find(_WATERFALL).attributes["PRODUCT_TYPE"]
    assert product.value == "xx,yy,re_xy,im_xy"


def test_streaming_file_validates(tmp_path: Path) -> None:
    path = tmp_path / "stream.hdf"
    _create(path)
    factory.append_integrations(
        path, np.ones((2, 4, 4096, 1), dtype="<f4"), dataset_path=_WATERFALL
    )
    factory.append_history(path, process="uirapuru_record", description="chunk 1")
    factory.stamp_row(path, "beam_0/metadata/band_parameters", {"NUMBER_OF_INTEGRATIONS": 2})
    report = factory.validate_sdhdf(path)
    assert report.ok, [f"{issue.path}: {issue.message}" for issue in report.errors]


def test_append_rejects_a_non_resizable_dataset(tmp_path: Path) -> None:
    path = tmp_path / "stream.hdf"
    _create(path)
    # ``frequency`` is written once, whole: it must refuse an append
    import pytest

    with pytest.raises(ValueError):
        factory.append_integrations(
            path,
            np.ones((1, 4096), dtype="<f4"),
            dataset_path="beam_0/band_0/astronomy_data/frequency",
        )
