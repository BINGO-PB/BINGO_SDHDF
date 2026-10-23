"""tests/unit/test_repair.py

Finishing a file whose acquisition did not end cleanly.

An interrupted session leaves a file that cannot say it was interrupted unless
the format carries that fact; ``inspect`` reads it (read-only) and ``repair``
records the verdict, so a later reader can tell a finished session from a
patched one (docs/adr/0011).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf import factory
from bingo_sdhdf.application.repair import offset_to_utc
from bingo_sdhdf.ports.storage import StorageAppenderPort

BAND = "beam_0/band_0"
DATA = f"{BAND}/astronomy_data/data"
TIME = f"{BAND}/astronomy_data/time"
HISTORY = "metadata/history"
#: The time axis counts seconds from the file's ``UTC_START`` (ADR-0011).
_UTC_START = "2025-11-21T00:00:00"
_OFFSETS_S = [0.0, 43200.0, 86400.0]
_UTC_LAST = "2025-11-22T00:00:00"


def _block(count: int, channels: int = 1500) -> np.ndarray:
    return np.zeros((count, 2, channels, 1), dtype="<f4")


@pytest.fixture
def interrupted(tmp_path: Path) -> Path:
    """A file that looks like a session killed mid-acquisition."""
    output = tmp_path / "interrupted.hdf"
    factory.init_observation(
        output,
        metadata={"observation": {"UTC_START": _UTC_START}},
        bands=1,
        include_system=False,
    )
    factory.append_integrations(output, band=BAND, payload=_block(3), times_s=_OFFSETS_S)
    return output


def test_offset_to_utc() -> None:
    assert offset_to_utc(_UTC_START, _OFFSETS_S[-1]) == _UTC_LAST
    assert offset_to_utc(_UTC_START, 43200.0) == "2025-11-21T12:00:00"
    # no origin, no absolute time: the axis is a pure offset
    assert offset_to_utc(None, 10.0) is None
    assert offset_to_utc("None", 10.0) is None


def test_inspect_reports_an_unclosed_session(interrupted: Path) -> None:
    report = factory.inspect_sdhdf(interrupted)

    assert report.openable
    assert report.status == "open"
    assert report.utc_end is None
    assert report.integrations == 4  # the schema's placeholder row + 3 appended
    assert report.last_utc == _UTC_LAST
    assert report.appendable
    assert report.needs_repair
    assert any("OBSERVATION_STATUS" in problem for problem in report.problems)
    assert any("UTC_END" in problem for problem in report.problems)


def test_inspect_is_read_only(interrupted: Path) -> None:
    before = interrupted.read_bytes()

    factory.inspect_sdhdf(interrupted)

    assert interrupted.read_bytes() == before


def test_inspect_refuses_a_missing_file(tmp_path: Path) -> None:
    report = factory.inspect_sdhdf(tmp_path / "nowhere.hdf")

    assert not report.openable
    assert report.problems


def test_inspect_reports_a_file_that_is_not_sdhdf(tmp_path: Path) -> None:
    broken = tmp_path / "broken.hdf"
    broken.write_bytes(b"not an HDF5 file at all")

    report = factory.inspect_sdhdf(broken)

    assert not report.openable
    assert "cannot be read" in report.problems[0]


def test_repair_stamps_status_and_end_time(interrupted: Path) -> None:
    after = factory.repair_sdhdf(interrupted, status="aborted", host="bingo-01")

    assert after.status == "aborted"
    assert after.utc_end == _UTC_LAST  # last integration's offset + UTC_START
    assert after.history_rows == 1
    assert not any("UTC_END" in problem for problem in after.problems)


def test_repair_records_itself_in_the_history(interrupted: Path) -> None:
    """A repaired file is never silently repaired."""
    factory.repair_sdhdf(interrupted, status="closed", host="bingo-01")

    document = factory.read_sdhdf(interrupted, lazy=False)
    rows = factory.query_history(interrupted)
    assert len(rows) == 1
    assert rows[0].process == "sdhdf repair"
    assert "closed" in (rows[0].description or "")
    assert rows[0].host == "bingo-01"
    assert document is not None


def test_repair_dry_run_writes_nothing(interrupted: Path) -> None:
    before = interrupted.read_bytes()

    report = factory.repair_sdhdf(interrupted, dry_run=True)

    assert report.needs_repair  # the report describes the file as it is
    assert interrupted.read_bytes() == before


def test_repair_refuses_an_unknown_status(interrupted: Path) -> None:
    with pytest.raises(ValueError, match="unknown status"):
        factory.repair_sdhdf(interrupted, status="maybe")


def test_repair_rebuilds_a_legacy_layout(tmp_path: Path) -> None:
    """A contiguous file becomes appendable; repair is the migration."""
    output = tmp_path / "legacy.hdf"
    factory.create_sdhdf(output, bands=1)
    with h5py.File(output, "r+") as handle:
        for path in (DATA, TIME, HISTORY):
            original = handle[path]
            payload = original[:]
            attrs = {name: original.attrs[name] for name in original.attrs}
            del handle[path]
            recreated = handle.create_dataset(path, data=payload, dtype=original.dtype)
            for name, value in attrs.items():
                recreated.attrs[name] = value
        assert handle[DATA].chunks is None  # contiguous: not appendable

    after = factory.repair_sdhdf(output, status="aborted", rebuild_layout=True)

    assert after.appendable
    # the repair is about the lifecycle and the layout, not about the count the
    # (empty) template declares; that stays a finding for the operator
    assert not any("OBSERVATION_STATUS" in problem for problem in after.problems)
    assert not any("appendable" in problem for problem in after.problems)
    with h5py.File(output, "r") as handle:
        assert handle[DATA].chunks is not None
        assert handle[DATA].maxshape[0] is None
    # and it really is appendable now
    port: StorageAppenderPort = factory.default_appender()
    assert port.append_waterfall(output, data_path=DATA, payload=_block(1)) == 2


def test_repair_keeps_the_recorded_data(interrupted: Path) -> None:
    with h5py.File(interrupted, "r") as handle:
        before = handle[DATA][:]

    factory.repair_sdhdf(interrupted, status="closed")

    with h5py.File(interrupted, "r") as handle:
        assert np.array_equal(handle[DATA][:], before)
