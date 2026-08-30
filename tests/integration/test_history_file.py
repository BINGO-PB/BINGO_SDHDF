"""tests/integration/test_history_file.py

Integration tests for history/provenance read-modify-write on real files.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

from bingo_sdhdf.factory import (
    create_sdhdf,
    query_history,
    query_software_versions,
    record_history,
    record_software_version,
    validate_sdhdf,
)


def test_record_and_query_history(tmp_path: Path) -> None:
    path = tmp_path / "obs.hdf"
    create_sdhdf(path)
    record_history(
        path,
        process="bingo_acquire",
        description="Recorded science data",
        arguments="--band 0 --band 1",
        date="2026-08-30-10:00:00",
        host="bingo-acq",
    )
    entries = query_history(path)
    assert any(entry.process == "bingo_acquire" for entry in entries)
    recorded = next(entry for entry in entries if entry.process == "bingo_acquire")
    assert recorded.description == "Recorded science data"
    assert recorded.arguments == "--band 0 --band 1"
    assert recorded.date == "2026-08-30-10:00:00"
    assert recorded.host == "bingo-acq"


def test_record_software_version_persists(tmp_path: Path) -> None:
    path = tmp_path / "obs.hdf"
    create_sdhdf(path)
    record_software_version(
        path,
        process="bingo_acquire",
        software="bingo-sdhdf",
        description="Acquisition engine",
        version="0.1.0",
    )
    versions = query_software_versions(path)
    assert any(version.software == "bingo-sdhdf" for version in versions)
    recorded = next(v for v in versions if v.software == "bingo-sdhdf")
    assert recorded.process == "bingo_acquire"
    assert recorded.version == "0.1.0"


def test_long_process_names_not_truncated(tmp_path: Path) -> None:
    # The BINGO variant widens history/software_versions fields beyond |S4 so
    # real process names, hosts and logs survive a round-trip intact.
    path = tmp_path / "obs.hdf"
    create_sdhdf(path)
    long_process = "bingo_spectral_line_processing_pipeline_v2"
    long_log = "x" * 120
    record_history(path, process=long_process, log=long_log)
    recorded = next(e for e in query_history(path) if e.process == long_process)
    assert recorded.log == long_log


def test_recorded_file_still_validates(tmp_path: Path) -> None:
    path = tmp_path / "obs.hdf"
    create_sdhdf(path)
    record_history(path, process="bingo_acquire")
    report = validate_sdhdf(path, version="bingo-1.0")
    assert report.ok, report.errors
