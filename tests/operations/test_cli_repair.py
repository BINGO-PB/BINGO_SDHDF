"""tests/operations/test_cli_repair.py

The operator's repair endpoint: ``bingo-sdhdf-files repair``.

An acquisition that was interrupted leaves a file that cannot say it was
interrupted (``OBSERVATION_STATUS`` still ``open``, ``UTC_END`` empty). The
command has to answer three questions without guessing: is this file healthy
(``--check``), what would change (``--dry-run``) and finish it in a way that is
visible later (docs/adr/0011).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest
from typer.testing import CliRunner

from bingo_sdhdf import factory
from bingo_sdhdf_files.cli.main import app

_runner = CliRunner()


@pytest.fixture
def session_file(tmp_path: Path) -> Path:
    """A file left behind by an acquisition that never closed."""
    output = tmp_path / "night01.hdf"
    factory.init_observation(
        output,
        metadata={"observation": {"UTC_START": "2025-11-21T00:00:00"}},
        bands=1,
        include_system=False,
    )
    factory.append_integrations(
        output,
        band="beam_0/band_0",
        payload=np.zeros((2, 2, 1500, 1), dtype="<f4"),
        # seconds since UTC_START: the second integration is 12 h in
        times_s=[0.0, 43200.0],
    )
    return output


def test_check_reports_and_exits_one(session_file: Path) -> None:
    result = _runner.invoke(app, ["repair", str(session_file), "--check"])

    assert result.exit_code == 1
    assert "OBSERVATION_STATUS is 'open'" in result.output
    assert "UTC_END is empty" in result.output
    assert "needs repair" in result.output


def test_check_is_quiet_on_a_healthy_file(session_file: Path) -> None:
    assert _runner.invoke(app, ["repair", str(session_file), "--status", "closed"]).exit_code == 0

    result = _runner.invoke(app, ["repair", str(session_file), "--check"])

    assert result.exit_code == 0
    assert "findings: none" in result.output
    assert "healthy" in result.output


def test_dry_run_writes_nothing(session_file: Path) -> None:
    before = session_file.read_bytes()

    result = _runner.invoke(app, ["repair", str(session_file), "--dry-run"])

    assert result.exit_code == 0
    assert "dry run" in result.output
    assert session_file.read_bytes() == before


def test_repair_finishes_the_session(session_file: Path) -> None:
    result = _runner.invoke(app, ["repair", str(session_file), "--status", "aborted"])

    assert result.exit_code == 0, result.output
    assert "status  : aborted" in result.output
    assert "repaired" in result.output
    with h5py.File(session_file, "r") as handle:
        header = handle["metadata/primary_header"][:]
        assert header["OBSERVATION_STATUS"][0] == b"aborted"
        assert header["UTC_END"][0] == b"2025-11-21T12:00:00"
        history = handle["metadata/history"][:]
        assert history[-1]["PROCESS"] == b"sdhdf repair"


def test_repair_rebuilds_a_legacy_layout(session_file: Path) -> None:
    """``--rebuild-layout`` is the migration for files written before the schema."""
    with h5py.File(session_file, "r+") as handle:
        path = "beam_0/band_0/astronomy_data/data"
        original = handle[path]
        payload = original[:]
        attrs = {name: original.attrs[name] for name in original.attrs}
        del handle[path]
        recreated = handle.create_dataset(path, data=payload, dtype=original.dtype)
        for name, value in attrs.items():
            recreated.attrs[name] = value
        assert handle[path].chunks is None

    result = _runner.invoke(
        app, ["repair", str(session_file), "--rebuild-layout", "--status", "aborted"]
    )

    assert result.exit_code == 0, result.output
    assert "layout  : appendable" in result.output
    with h5py.File(session_file, "r") as handle:
        assert handle["beam_0/band_0/astronomy_data/data"].chunks is not None


def test_repair_refuses_an_unknown_status(session_file: Path) -> None:
    result = _runner.invoke(app, ["repair", str(session_file), "--status", "maybe"])

    assert result.exit_code == 1
    assert "refused" in result.output


def test_repair_refuses_a_missing_file(tmp_path: Path) -> None:
    result = _runner.invoke(app, ["repair", str(tmp_path / "nowhere.hdf")])

    assert result.exit_code == 1
    assert "refused" in result.output
