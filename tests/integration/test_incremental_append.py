"""tests/integration/test_incremental_append.py

Growing a file must cost the new data, not the whole file.

An acquisition flushes every N frames; rewriting the SDHDF file on every flush
reads and writes everything recorded so far, so a session's I/O grows with the
square of its length (and its flushes get slower as it goes). These tests pin
the incremental path: the waterfall, its time axis, the declared integration
count and the history table all grow in place, and a file that predates the
resizable layout is refused instead of silently rewritten (docs/adr/0011).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import warnings
from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf import factory
from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Appender
from bingo_sdhdf.application.append import ASTRONOMY_DATA, AppendResult
from bingo_sdhdf.application.history import query_history
from bingo_sdhdf.ports.storage import AppendNotSupportedError

# The application use case takes its appender injected; the factory wires the
# default (h5py) one, which is what these tests exercise.
append_integrations = factory.append_integrations

BAND = "beam_0/band_0"
DATA = f"{BAND}/{ASTRONOMY_DATA}/data"
TIME = f"{BAND}/{ASTRONOMY_DATA}/time"
_HISTORY = "metadata/history"


def _block(count: int, channels: int = 1500) -> np.ndarray:
    """A waterfall block shaped (integrations, pol, channels, bins)."""
    return np.arange(count * 2 * channels, dtype="<f4").reshape(count, 2, channels, 1)


@pytest.fixture
def file(tmp_path: Path) -> Path:
    """A fresh BINGO file with bands=1, written with the schema layout."""
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1)
    return output


def test_append_grows_the_waterfall_in_place(file: Path) -> None:
    # NB: a *lazy* read keeps the HDF5 file open for reading, so a writer that
    # wants to append must not be holding one (the recorder reads on demand).
    with h5py.File(file, "r") as handle:
        start = handle[DATA].shape[0]  # the schema default: one (empty) integration

    result = append_integrations(file, band=BAND, payload=_block(3), times_s=[0.0, 0.5, 1.0])

    assert isinstance(result, AppendResult)
    assert result.first_index == start
    assert result.integrations == start + 3
    assert result.written == 3
    with h5py.File(file, "r") as handle:
        assert handle[DATA].shape[0] == start + 3
        assert handle[DATA][start:].reshape(3, -1).shape[0] == 3


def test_append_keeps_the_time_axis_in_step(file: Path) -> None:
    """Every integration has its time (s since UTC_START); the axis grows with it."""
    # a sub-second cadence: float64 seconds keep every sample distinct and
    # strictly increasing, which a float64 MJD at ~6e4 days cannot (ADR-0011)
    times = [100.0 + 0.2 * index for index in range(4)]

    append_integrations(file, band=BAND, payload=_block(4), times_s=times)

    with h5py.File(file, "r") as handle:
        axis = handle[TIME][:]
        assert axis.shape[0] == handle[DATA].shape[0]
        assert axis[-4:].tolist() == times
        assert np.all(np.diff(axis[-4:]) > 0)
        assert handle[TIME].attrs["UNIT"][0][2] == b"s"
        assert handle[TIME].attrs["EPOCH"][0][2] == b"UTC_START"
        # the time scale is attached to the waterfall's ``time`` dimension
        assert list(handle[DATA].dims[0].keys())


def test_append_declares_how_many_integrations_the_band_holds(file: Path) -> None:
    append_integrations(file, band=BAND, payload=_block(5), times_s=[0.0] * 5)

    with h5py.File(file, "r") as handle:
        declared = handle["beam_0/metadata/band_parameters"][:]["NUMBER_OF_INTEGRATIONS"][0]
        assert declared == handle[DATA].shape[0]


def test_history_append_does_not_rewrite_the_waterfall(file: Path) -> None:
    """The waterfall payload is untouched by a provenance row."""
    append_integrations(file, band=BAND, payload=_block(2), times_s=[0.0, 0.5])
    with h5py.File(file, "r") as handle:
        payload_before = handle[DATA][:]
        mtime_shape = handle[DATA].shape

    written = factory.record_history(file, process="uirapuru_record", description="chunk 1")

    assert written is None  # the row is appended, not returned
    with h5py.File(file, "r") as handle:
        assert handle[_HISTORY].shape[0] == 1
        assert handle[DATA].shape == mtime_shape
        assert np.array_equal(handle[DATA][:], payload_before)


def test_append_refuses_a_contiguous_file(file: Path) -> None:
    """A file written before the layout was declared cannot grow; say so."""
    with h5py.File(file, "r+") as handle:
        del handle[DATA]
        handle.create_dataset(DATA, data=np.zeros((1, 2, 1500, 1), dtype="<f4"))

    with pytest.raises(AppendNotSupportedError, match="not appendable"):
        append_integrations(file, band=BAND, payload=_block(1))


def test_record_history_falls_back_with_a_warning(file: Path) -> None:
    """Legacy files are rewritten, loudly, instead of failing the recording."""
    with h5py.File(file, "r+") as handle:
        original = handle[_HISTORY]
        rows = original[:]
        history_dtype = original.dtype
        attrs = {name: original.attrs[name] for name in original.attrs}
        del handle[_HISTORY]
        # a legacy table: same contract, contiguous (therefore not appendable)
        recreated = handle.create_dataset(_HISTORY, data=rows, dtype=history_dtype)
        for name, value in attrs.items():
            recreated.attrs[name] = value

    with pytest.warns(UserWarning, match="not appendable"):
        factory.record_history(file, process="legacy", description="row")

    with h5py.File(file, "r") as handle:
        assert handle[_HISTORY].shape[0] == 1


def test_history_rows_survive_both_paths(file: Path) -> None:
    factory.record_history(file, process="uirapuru_record", description="chunk 1")
    factory.record_history(file, process="uirapuru_record", description="chunk 2")

    document = factory.read_sdhdf(file, lazy=False)
    rows = query_history(document)

    assert [row.process for row in rows] == ["uirapuru_record", "uirapuru_record"]
    assert [row.description for row in rows] == ["chunk 1", "chunk 2"]


def test_read_modify_write_keeps_the_file_appendable(file: Path) -> None:
    """Round-tripping a file must not freeze its layout (a real defect)."""
    document = factory.read_sdhdf(file, lazy=False)
    factory.write_sdhdf(document, file)

    with h5py.File(file, "r") as handle:
        assert handle[DATA].chunks is not None
        assert handle[DATA].maxshape[0] is None

    append_integrations(file, band=BAND, payload=_block(1), times_s=[0.0])
    with h5py.File(file, "r") as handle:
        assert handle[DATA].shape[0] == 2


def test_appender_is_usable_directly(file: Path) -> None:
    """The port contract: no factory, no schema, just the adapter."""
    appender = Hdf5Appender()

    total = appender.append_waterfall(
        file,
        data_path=DATA,
        payload=_block(2),
        time_path=TIME,
        times_s=[0.0, 0.5],
    )

    assert total == 3
    assert appender.set_table_field(
        file, table_path="beam_0/metadata/band_parameters", field="NUMBER_OF_INTEGRATIONS", value=3
    )
    assert not appender.set_table_field(
        file, table_path="metadata/primary_header", field="NO_SUCH_FIELD", value=1
    )


def test_times_must_match_the_payload(file: Path) -> None:
    with pytest.raises(ValueError, match="disagree"):
        append_integrations(file, band=BAND, payload=_block(3), times_s=[0.0, 0.5])


def test_time_axis_cannot_silently_lag(file: Path) -> None:
    """A waterfall grown behind the axis' back is refused, not mislabelled."""
    append_integrations(file, band=BAND, payload=_block(2), times_s=[0.0, 0.5])
    with h5py.File(file, "r+") as handle:
        handle[TIME].resize((1,))

    with pytest.raises(ValueError, match="disagree"):
        append_integrations(file, band=BAND, payload=_block(1), times_s=[1.0])


def test_calibrator_data_has_its_own_time_axis_and_count(file: Path) -> None:
    result = append_integrations(
        file,
        band=BAND,
        payload=_block(2),
        times_s=[0.0, 0.5],
        data_group="calibrator_data",
    )

    assert result.written == 2
    with h5py.File(file, "r") as handle:
        assert (
            handle[f"{BAND}/calibrator_data/time"].shape[0]
            == handle[f"{BAND}/calibrator_data/data"].shape[0]
        )
        declared = handle["beam_0/metadata/calibrator_band_parameters"][:]
        assert (
            declared["NUMBER_OF_INTEGRATIONS"][0] == handle[f"{BAND}/calibrator_data/data"].shape[0]
        )


def test_no_warning_when_the_file_is_incremental(file: Path) -> None:
    """The fallback must not fire on a current file."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        factory.record_history(file, process="uirapuru_record", description="chunk 1")
