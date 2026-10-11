"""tests/unit/test_finish.py

Ending a session: the file has to say that it ended, and cost no rewrite.

``finish_sdhdf`` is the normal-close counterpart of ``repair_sdhdf``: it stamps
``OBSERVATION_STATUS``/``UTC_END`` and appends a history row, all metadata, all
in place (docs/adr/0011).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf import factory
from bingo_sdhdf.application.create import BandShape

BAND = "beam_0/band_0"
DATA = f"{BAND}/astronomy_data/data"
TIME = f"{BAND}/astronomy_data/time"
FREQ = f"{BAND}/astronomy_data/frequency"
HEADER = "metadata/primary_header"


def test_band_shape_creates_empty_arrays_of_the_declared_size(tmp_path: Path) -> None:
    """A producer declares its own dimensions: the file is born consistent."""
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1, band_shape=BandShape(channels=64, polarisations=1))

    with h5py.File(output, "r") as handle:
        assert handle[DATA].shape == (0, 1, 64, 1)
        assert handle[TIME].shape == (0,)
        assert handle[FREQ].shape == (0, 64)
        row = handle[f"{BAND}/metadata/band_parameters"][:]
        assert row["NUMBER_OF_CHANNELS"][0] == 64
        assert row["NUMBER_OF_POLARISATIONS"][0] == 1
        # still appendable: the shape is what changes, not the layout
        assert handle[DATA].maxshape[0] is None


def test_declared_shape_and_appends_agree(tmp_path: Path) -> None:
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1, band_shape=BandShape(channels=64))
    payload = np.ones((3, 1, 64, 1), dtype="<f4")
    frequencies = np.linspace(1000.0, 1064.0, 64, dtype="<f4")

    result = factory.append_integrations(
        output,
        band=BAND,
        payload=payload,
        times_mjd=[60000.0, 60000.5, 60001.0],
        frequencies_mhz=np.tile(frequencies, (3, 1)),
    )

    assert result.integrations == 3
    with h5py.File(output, "r") as handle:
        assert handle[DATA].shape == (3, 1, 64, 1)
        assert handle[TIME].shape == (3,)
        assert handle[FREQ].shape == (3, 64)
        assert handle[FREQ][0].tolist() == pytest.approx(frequencies.tolist())
        assert handle[DATA][0, 0, 0, 0] == 1.0


def test_frequency_block_must_match_the_axis(tmp_path: Path) -> None:
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1, band_shape=BandShape(channels=64))

    with pytest.raises(ValueError, match="frequency axis"):
        factory.append_integrations(
            output,
            band=BAND,
            payload=np.zeros((2, 1, 64, 1), dtype="<f4"),
            frequencies_mhz=np.zeros((1, 64), dtype="<f4"),
        )


def test_finish_stamps_the_lifecycle_without_touching_the_data(tmp_path: Path) -> None:
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1, band_shape=BandShape(channels=64))
    factory.append_integrations(
        output, band=BAND, payload=np.arange(2 * 64, dtype="<f4").reshape(2, 1, 64, 1)
    )
    with h5py.File(output, "r") as handle:
        payload_before = handle[DATA][:]

    rows = factory.finish_sdhdf(
        output,
        status="closed",
        utc_end="2026-10-11T03:00:00",
        process="uirapuru_record",
        description="1 chunk, 2 frames",
        host="bingo-02",
    )

    assert rows == 1
    with h5py.File(output, "r") as handle:
        header = handle[HEADER][:]
        assert header["OBSERVATION_STATUS"][0] == b"closed"
        assert header["UTC_END"][0] == b"2026-10-11T03:00:00"
        assert np.array_equal(handle[DATA][:], payload_before)
        history = handle["metadata/history"][:]
        assert history[0]["PROCESS"] == b"uirapuru_record"
        assert history[0]["PROCESSING_HOST"] == b"bingo-02"


def test_finish_is_not_repairable_afterwards(tmp_path: Path) -> None:
    """A finished session passes the diagnosis a repair would run first."""
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1, band_shape=BandShape(channels=64))

    factory.finish_sdhdf(
        output, status="closed", utc_end="2026-10-11T03:00:00", process="uirapuru_record"
    )

    report = factory.inspect_sdhdf(output)
    assert report.status == "closed"
    assert report.utc_end == "2026-10-11T03:00:00"
    assert not any("OBSERVATION_STATUS" in problem for problem in report.problems)


def test_finish_refuses_an_unknown_status(tmp_path: Path) -> None:
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1, band_shape=BandShape(channels=64))

    with pytest.raises(ValueError, match="unknown status"):
        factory.finish_sdhdf(
            output, status="done", utc_end="2026-10-11T03:00:00", process="uirapuru_record"
        )


def test_finish_can_abort(tmp_path: Path) -> None:
    output = tmp_path / "session.hdf"
    factory.create_sdhdf(output, bands=1, band_shape=BandShape(channels=64))

    factory.finish_sdhdf(
        output, status="aborted", utc_end="2026-10-11T03:00:00", process="uirapuru_record"
    )

    assert factory.inspect_sdhdf(output).status == "aborted"
