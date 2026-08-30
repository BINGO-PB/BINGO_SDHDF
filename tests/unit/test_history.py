"""tests/unit/test_history.py

Unit tests for the history/provenance recorder and query (no file I/O).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.application.history import (
    HistoryRecorder,
    query_history,
    query_software_versions,
    utc_now,
)


@pytest.fixture
def repository(schemas_dir: Path) -> JsonSchemaRepository:
    return JsonSchemaRepository(schemas_dir)


@pytest.fixture
def recorder(repository: JsonSchemaRepository) -> HistoryRecorder:
    return HistoryRecorder(SdhdfBuilder(repository, "bingo-1.0").document)


def test_record_history_appends_rows(recorder: HistoryRecorder) -> None:
    recorder.record_history(process="bingo_acquire", description="Recorded science data")
    recorder.record_history(
        process="bingo_calibrate",
        description="Calibrated",
        date="2026-08-30-10:00:00",
        host="bingo-acq",
        arguments="--band 0",
        log="ok",
    )
    entries = query_history(recorder.document)
    assert len(entries) == 2
    first, second = entries
    assert first.process == "bingo_acquire"
    assert first.description == "Recorded science data"
    assert first.date == utc_now()
    assert second.process == "bingo_calibrate"
    assert second.date == "2026-08-30-10:00:00"
    assert second.host == "bingo-acq"
    assert second.arguments == "--band 0"
    assert second.log == "ok"


def test_record_software_version(recorder: HistoryRecorder) -> None:
    recorder.record_software_version(
        process="bingo_acquire",
        software="bingo-sdhdf",
        description="Acquisition engine",
        version="0.1.0",
    )
    versions = query_software_versions(recorder.document)
    assert len(versions) == 1
    assert versions[0].process == "bingo_acquire"
    assert versions[0].software == "bingo-sdhdf"
    assert versions[0].version == "0.1.0"


def test_query_empty_history(recorder: HistoryRecorder) -> None:
    assert query_history(recorder.document) == ()
    assert query_software_versions(recorder.document) == ()


def test_record_history_defaults_host(recorder: HistoryRecorder) -> None:
    import socket

    recorder.record_history(process="p")
    (entry,) = query_history(recorder.document)
    assert entry.host == socket.gethostname()


def test_utc_now_format() -> None:
    value = utc_now()
    assert len(value) == 19
    assert value[4] == "-" and value[7] == "-" and value[10] == "-"
