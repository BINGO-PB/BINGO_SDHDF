"""src/bingo_sdhdf/application/history.py

History & provenance: append rows to ``metadata/history`` and
``metadata/software_versions`` and query a file's processing history.

Implements :class:`~bingo_sdhdf.ports.history.HistoryRecorderPort`. The
recorder mutates a :class:`~bingo_sdhdf.domain.data_model.SdhdfDocument`
in place; the caller persists it through a storage writer (see
:mod:`bingo_sdhdf.factory` for a read-modify-write convenience).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import socket
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np

from bingo_sdhdf.application.rows import append_row
from bingo_sdhdf.domain.data_model import DatasetNode, LazyDataset, SdhdfDocument

_HISTORY_PATH = "metadata/history"
_SOFTWARE_PATH = "metadata/software_versions"

# Table field name -> HistoryEntry/SoftwareVersion attribute.
_HISTORY_FIELDS = {
    "DATE": "date",
    "PROCESS": "process",
    "PROCESS_DESCRIPTION": "description",
    "PROCESS_ARGUMENTS": "arguments",
    "PROCESSING_HOST": "host",
    "PROCESS_LOG": "log",
}
_SOFTWARE_FIELDS = {
    "PROCESS": "process",
    "SOFTWARE": "software",
    "SOFTWARE_DESCRIPTION": "description",
    "SOFTWARE_VERSION": "version",
}

__all__ = [
    "HistoryEntry",
    "HistoryRecorder",
    "SoftwareVersion",
    "query_history",
    "query_software_versions",
    "utc_now",
]


@dataclass(frozen=True)
class HistoryEntry:
    """One ``metadata/history`` row."""

    date: str | None = None
    process: str | None = None
    description: str | None = None
    arguments: str | None = None
    host: str | None = None
    log: str | None = None


@dataclass(frozen=True)
class SoftwareVersion:
    """One ``metadata/software_versions`` row."""

    process: str | None = None
    software: str | None = None
    description: str | None = None
    version: str | None = None


def utc_now() -> str:
    """Current UTC time as SDHDF's ``YYYY-MM-DD-hh:mm:ss`` string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d-%H:%M:%S")


class HistoryRecorder:
    """Appends history and software-version rows to a document's metadata."""

    def __init__(self, document: SdhdfDocument) -> None:
        self._document = document

    @property
    def document(self) -> SdhdfDocument:
        return self._document

    def record_history(
        self,
        *,
        process: str,
        description: str | None = None,
        arguments: str | None = None,
        host: str | None = None,
        log: str | None = None,
        date: str | None = None,
    ) -> None:
        """Append a ``metadata/history`` row (defaulting date/host)."""
        _append(
            self._document,
            _HISTORY_PATH,
            {
                "DATE": date or utc_now(),
                "PROCESS": process,
                "PROCESS_DESCRIPTION": description,
                "PROCESS_ARGUMENTS": arguments,
                "PROCESSING_HOST": host or socket.gethostname(),
                "PROCESS_LOG": log,
            },
        )

    def record_software_version(
        self,
        *,
        process: str,
        software: str,
        description: str | None = None,
        version: str | None = None,
    ) -> None:
        """Append a ``metadata/software_versions`` row."""
        _append(
            self._document,
            _SOFTWARE_PATH,
            {
                "PROCESS": process,
                "SOFTWARE": software,
                "SOFTWARE_DESCRIPTION": description,
                "SOFTWARE_VERSION": version,
            },
        )


def query_history(document: SdhdfDocument) -> tuple[HistoryEntry, ...]:
    """Return the processing-history rows of ``document``, oldest first."""
    return tuple(HistoryEntry(**row) for row in _rows(document, _HISTORY_PATH, _HISTORY_FIELDS))


def query_software_versions(document: SdhdfDocument) -> tuple[SoftwareVersion, ...]:
    """Return the software-version rows of ``document``."""
    return tuple(
        SoftwareVersion(**row) for row in _rows(document, _SOFTWARE_PATH, _SOFTWARE_FIELDS)
    )


def _append(document: SdhdfDocument, path: str, values: Mapping[str, object]) -> None:
    table = _get_table(document, path)
    if table.fields is None:
        raise ValueError(f"{path}: not a table dataset")
    current = _materialize(table.data)
    table.data = append_row(table.fields, current, values)
    table.shape = tuple(table.data.shape)


def _rows(
    document: SdhdfDocument, path: str, field_map: Mapping[str, str]
) -> tuple[dict[str, str], ...]:
    table = _get_table(document, path)
    data = _materialize(table.data)
    if data is None:
        return ()
    names = data.dtype.names
    if names is None:
        return ()
    rows: list[dict[str, str]] = []
    for raw in data:
        rows.append({field_map[name]: _decode(raw[name]) for name in names if name in field_map})
    return tuple(rows)


def _get_table(document: SdhdfDocument, path: str) -> DatasetNode:
    node = document.find(path)
    if not isinstance(node, DatasetNode):
        raise ValueError(f"{path}: not a dataset")
    return node


def _materialize(data: np.ndarray | LazyDataset | None) -> np.ndarray | None:
    if isinstance(data, LazyDataset):
        return data.load()
    return data


def _decode(value: object) -> str:
    if value is None:
        return ""
    return value.decode() if isinstance(value, bytes) else str(value)
