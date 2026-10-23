"""src/bingo_sdhdf/application/repair.py

Diagnose and finish a file whose acquisition did not end cleanly.

An interrupted session (killed process, power loss, container restart) leaves a
file that says *nothing* about being unfinished unless the format carries that
fact: the waterfall has whatever was flushed, ``UTC_END`` stays empty and
``OBSERVATION_STATUS`` is still ``open``. The catalog knows the run is over;
the file does not. This module makes the file say what happened:

- :func:`inspect_sdhdf` reads a file and reports what is wrong with it,
  read-only — safe to run on a file being triaged, and the input of ``--check``;
- :func:`repair_sdhdf` records the verdict: it stamps ``OBSERVATION_STATUS``
  (``closed``/``aborted``), fills ``UTC_END`` (from the last integration's time
  offset resolved against ``UTC_START`` when the file has a time axis, else
  from the clock), appends a *history* row naming the repair, and — with
  ``rebuild_layout`` — rewrites the file with the schema's resizable layout so
  it becomes appendable/incremental.

A repair is never silent: it is a history row plus a status change, so a later
reader can tell a finished session from a patched one. Nothing is discarded
(the partial-integration question is *reported*, not acted on).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import socket
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from bingo_sdhdf.application.history import HistoryRecorder, utc_now
from bingo_sdhdf.domain.data_model import (
    DatasetNode,
    GroupNode,
    LazyDataset,
    SdhdfDocument,
)
from bingo_sdhdf.domain.schema_model import DatasetLayout, GroupSchema, SdhdfSchema
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageReaderPort, StorageWriterPort

DEFAULT_VERSION = "bingo-1.0"
_PRIMARY_HEADER = "metadata/primary_header"
_HISTORY_PATH = "metadata/history"
_UTC_FORMAT = "%Y-%m-%dT%H:%M:%S"
#: Values SDHDF writes into a timestamp field that carries no time at all.
_UNSET_UTC = frozenset({"0", "none", "null"})
_CLOSED_STATUSES = frozenset({"closed", "aborted"})


@dataclass(frozen=True)
class RepairReport:
    """What a file looks like, and what a repair would change."""

    path: Path
    openable: bool
    status: str | None = None
    utc_start: str | None = None
    utc_end: str | None = None
    integrations: int = 0
    declared_integrations: int | None = None
    #: Time of the last integration on the file's own axis: seconds since the
    #: file's ``UTC_START`` (``float64``, so a sub-second cadence survives).
    last_offset_s: float | None = None
    history_rows: int = 0
    appendable: bool = False
    problems: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ok(self) -> bool:
        """True when nothing was found to fix."""
        return not self.problems

    @property
    def needs_repair(self) -> bool:
        """True when the file's own metadata disagrees with its content."""
        return bool(self.problems)

    @property
    def last_utc(self) -> str | None:
        """UTC of the last integration, when the file has a time axis."""
        if self.last_offset_s is None:
            return None
        return offset_to_utc(self.utc_start, self.last_offset_s)


def _parse_utc(value: str | None) -> datetime | None:
    """Parse an SDHDF ``YYYY-MM-DDThh:mm:ss`` field; ``None`` when unset."""
    if value is None:
        return None
    text = value.strip()
    if not text or text.lower() in _UNSET_UTC:
        return None
    try:
        return datetime.strptime(text, _UTC_FORMAT).replace(tzinfo=UTC)
    except ValueError:
        return None


def offset_to_utc(utc_start: str | None, seconds: float) -> str | None:
    """Resolve a time-axis offset to SDHDF's ``YYYY-MM-DDThh:mm:ss`` UTC string.

    The time axis counts ``seconds`` from the file's ``UTC_START`` (ADR-0011).
    Returns ``None`` when ``UTC_START`` is empty or unreadable: the axis is then
    a pure offset whose origin the file does not state.
    """
    origin = _parse_utc(utc_start)
    if origin is None:
        return None
    moment = origin + timedelta(seconds=float(seconds))
    return moment.strftime(_UTC_FORMAT)


def inspect_sdhdf(path: str | Path, *, reader: StorageReaderPort) -> RepairReport:
    """Read ``path`` and report what is wrong with it (read-only)."""
    target = Path(path)
    if not target.is_file():
        return RepairReport(path=target, openable=False, problems=(f"{target}: no such file",))
    try:
        document = reader.read(target, lazy=True)
    except (OSError, KeyError, ValueError) as exc:
        # a truncated/inconsistent HDF5 file fails here; that is the finding
        return RepairReport(
            path=target,
            openable=False,
            problems=(f"{target}: cannot be read as SDHDF ({type(exc).__name__}: {exc})",),
        )

    problems: list[str] = []
    status, utc_start, utc_end, declared = _header_facts(document, problems)
    integrations, last_offset_s, time_problems = _band_facts(document)
    problems.extend(time_problems)
    history_rows = _table_rows(document, _HISTORY_PATH)

    if last_offset_s is not None and _parse_utc(utc_start) is None:
        problems.append(
            "the time axis counts seconds from UTC_START, but UTC_START is empty or "
            "unreadable (integration times cannot be resolved to UTC)"
        )

    if status is None:
        problems.append("primary_header has no OBSERVATION_STATUS")
    elif status not in _CLOSED_STATUSES:
        problems.append(f"OBSERVATION_STATUS is {status!r} (the acquisition never closed)")
    if not utc_end:
        problems.append("UTC_END is empty (the session was interrupted or never closed)")
    if declared is not None and integrations and declared != integrations:
        problems.append(
            f"band_parameters declares {declared} integrations but the waterfall holds "
            f"{integrations}"
        )
    if not _is_appendable(document):
        problems.append(
            "waterfall/tables are contiguous (not appendable); rebuild the layout to "
            "make the file incremental"
        )
    return RepairReport(
        path=target,
        openable=True,
        status=status,
        utc_start=utc_start,
        utc_end=utc_end,
        integrations=integrations,
        declared_integrations=declared,
        last_offset_s=last_offset_s,
        history_rows=history_rows,
        appendable=_is_appendable(document),
        problems=tuple(problems),
    )


def repair_sdhdf(
    path: str | Path,
    *,
    reader: StorageReaderPort,
    writer: StorageWriterPort,
    status: str = "closed",
    utc_end: str | None = None,
    host: str | None = None,
    rebuild_layout: bool = False,
    dry_run: bool = False,
    schema_repository: SchemaRepositoryPort | None = None,
    version: str = DEFAULT_VERSION,
) -> RepairReport:
    """Finish an interrupted file and return the report of what it now says.

    ``status`` is the verdict to stamp (``closed`` for a session whose data is
    usable, ``aborted`` for one that must not be trusted). ``utc_end`` overrides
    the end time; by default it comes from the last integration's time offset
    resolved against ``UTC_START``, else from the clock. ``rebuild_layout``
    rewrites the file with the schema's resizable layout (a repair that leaves
    the file contiguous cannot be appended to).
    """
    if status not in _CLOSED_STATUSES:
        allowed = ", ".join(sorted(_CLOSED_STATUSES))
        message = f"unknown status {status!r}: expected one of {allowed}"
        raise ValueError(message)
    report = inspect_sdhdf(path, reader=reader)
    if report.needs_repair and not report.openable:
        raise ValueError("; ".join(report.problems))

    document = reader.read(path, lazy=False)
    if rebuild_layout:
        if schema_repository is None:
            message = "rebuild_layout requires a schema repository"
            raise ValueError(message)
        apply_schema_layout(document, schema_repository.get(version))

    end = utc_end or report.last_utc or utc_now()
    _stamp_header(document, status=status, utc_end=end)
    HistoryRecorder(document).record_history(
        process="sdhdf repair",
        description=(
            f"session closed as {status}: {report.integrations} integrations, "
            f"last UTC {report.last_utc or 'unknown'}, {len(report.problems)} finding(s)"
        ),
        arguments="; ".join(report.problems) or None,
        host=host or socket.gethostname(),
    )
    if not dry_run:
        writer.write(document, path)
    return inspect_sdhdf(path, reader=reader) if not dry_run else report


def apply_schema_layout(document: SdhdfDocument, schema: SdhdfSchema) -> None:
    """Copy the schema's declared layout onto the document's datasets.

    A file written before the layout was declared is contiguous; rewriting it
    with the schema's ``maxshape``/``chunks`` is what makes it growable again
    (and is the only way to repair it into an appendable state).
    """
    _apply_layout(document.root, schema.root)


def _apply_layout(group: GroupNode, schema_group: GroupSchema) -> None:
    for name, dataset in group.datasets.items():
        schema_dataset = schema_group.datasets.get(name)
        if schema_dataset is not None and schema_dataset.layout is not None:
            dataset.layout = _layout(schema_dataset.layout)
    for name, child in group.groups.items():
        schema_child = _schema_group_for(schema_group, name)
        if schema_child is not None:
            _apply_layout(child, schema_child)


def _schema_group_for(schema_group: GroupSchema, name: str) -> GroupSchema | None:
    """Resolve ``beam_0`` (an instance) to the schema's ``beam`` (the key)."""
    if name in schema_group.groups:
        return schema_group.groups[name]
    key = name.rsplit("_", 1)[0]
    return schema_group.groups.get(key)


def _layout(layout: DatasetLayout) -> DatasetLayout:
    return DatasetLayout(maxshape=layout.maxshape, chunks=layout.chunks)


def _header_facts(
    document: SdhdfDocument, problems: list[str]
) -> tuple[str | None, str | None, str | None, int | None]:
    """Read status/UTC_START/UTC_END and the declared integration count."""
    try:
        header = document.find(_PRIMARY_HEADER)
    except KeyError:
        problems.append(f"missing {_PRIMARY_HEADER}")
        return None, None, None, None
    if not isinstance(header, DatasetNode) or header.fields is None:
        problems.append(f"{_PRIMARY_HEADER} is not a table")
        return None, None, None, None
    row = _first_row(header)
    return (
        _text(row, "OBSERVATION_STATUS"),
        _text(row, "UTC_START"),
        _text(row, "UTC_END"),
        _declared_integrations(document),
    )


def _declared_integrations(document: SdhdfDocument) -> int | None:
    try:
        band = document.find("beam_0/metadata/band_parameters")
    except KeyError:
        return None
    if not isinstance(band, DatasetNode):
        return None
    row = _first_row(band)
    return _as_int(row.get("NUMBER_OF_INTEGRATIONS"))


def _as_int(value: object) -> int | None:
    """Read a numeric field that may travel as bytes/str (HDF5 fixed width)."""
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode()
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _band_facts(document: SdhdfDocument) -> tuple[int, float | None, list[str]]:
    """Integrations of band 0's astronomy data, its last time offset, and complaints.

    The offset is in seconds since the file's ``UTC_START`` — the unit of the
    ``time`` scale (``UNIT = "s"``, ``EPOCH = "UTC_START"``, ADR-0011).
    """
    problems: list[str] = []
    integrations = 0
    last_offset_s: float | None = None
    for group_path, data_name in (
        ("beam_0/band_0", "astronomy_data"),
        ("beam_0/band_0", "calibrator_data"),
    ):
        data_path = f"{group_path}/{data_name}/data"
        try:
            data = document.find(data_path)
        except KeyError:
            continue
        if not isinstance(data, DatasetNode):
            continue
        count = _rows_of(data)
        if data_name == "astronomy_data":
            integrations = count
        if not count:
            continue
        try:
            time_axis = document.find(f"{group_path}/{data_name}/time")
        except KeyError:
            problems.append(f"{data_name}: no time axis (integration times are unknown)")
            continue
        if not isinstance(time_axis, DatasetNode):
            continue
        times = _rows_of(time_axis)
        if times != count:
            problems.append(
                f"{data_name}: {count} integrations but {times} timestamps — the time axis "
                "and the waterfall disagree"
            )
            continue
        last = _last_value(time_axis)
        if last is not None:
            last_offset_s = max(last_offset_s, last) if last_offset_s is not None else last
    return integrations, last_offset_s, problems


def _is_appendable(document: SdhdfDocument) -> bool:
    try:
        data = document.find("beam_0/band_0/astronomy_data/data")
    except KeyError:
        return False
    if not isinstance(data, DatasetNode) or data.layout is None:
        return False
    return data.layout.resizable


def _stamp_header(document: SdhdfDocument, *, status: str, utc_end: str) -> None:
    header = document.find(_PRIMARY_HEADER)
    if not isinstance(header, DatasetNode) or header.fields is None:
        raise ValueError(f"{_PRIMARY_HEADER}: cannot be stamped")
    rows = _materialize(header)
    if rows is None:
        raise ValueError(f"{_PRIMARY_HEADER}: cannot be stamped (no data)")
    names = rows.dtype.names or ()
    if "OBSERVATION_STATUS" in names:
        rows["OBSERVATION_STATUS"][0] = _fit(status, rows.dtype["OBSERVATION_STATUS"])
    if "UTC_END" in names:
        rows["UTC_END"][0] = _fit(utc_end, rows.dtype["UTC_END"])
    header.shape = tuple(rows.shape)


def _fit(text: str, dtype: np.dtype) -> np.ndarray:
    """Encode ``text`` for a fixed-width byte field, never overflowing it."""
    return np.asarray(text.encode()[: dtype.itemsize], dtype=dtype)


def _first_row(node: DatasetNode) -> dict[str, object]:
    data = _materialize(node)
    if data is None or getattr(data, "shape", (0,))[0] == 0:
        return {}
    row = data[0]
    return {name: row[name] for name in (data.dtype.names or ())}


def _rows_of(node: DatasetNode) -> int:
    """Row count from the node's declared shape (never loads the payload)."""
    shape = node.shape
    return int(shape[0]) if shape else 0


def _last_value(node: DatasetNode) -> float | None:
    data = _materialize(node)
    if data is None or _rows_of(node) == 0:
        return None
    try:
        return float(data[-1])
    except (TypeError, ValueError):
        return None


def _materialize(node: DatasetNode) -> np.ndarray | None:
    """Return the node's array, loading a lazy handle when there is one."""
    data = node.data
    if isinstance(data, LazyDataset):
        return data.load()
    return data


def _table_rows(document: SdhdfDocument, path: str) -> int:
    try:
        node = document.find(path)
    except KeyError:
        return 0
    return _rows_of(node) if isinstance(node, DatasetNode) else 0


def _text(row: dict[str, object], key: str) -> str | None:
    value = row.get(key)
    if value is None:
        return None
    text = value.decode() if isinstance(value, bytes) else str(value)
    return None if text in ("", "None") else text
