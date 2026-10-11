"""src/bingo_sdhdf/application/finish.py

Ending a session: stamp the file and say so.

A recording that stops normally has to leave the same trace an operator would
ask for later — ``OBSERVATION_STATUS`` moved off ``open``, ``UTC_END`` filled and
a history row naming who closed it and what the session contained. All of that
is metadata, so it is written *in place* (``set_table_field`` + an appended
history row), never by rewriting the waterfall that was just recorded.

This is the normal-close counterpart of :mod:`bingo_sdhdf.application.repair`:
``finish_sdhdf`` assumes the session ended as intended, while ``repair_sdhdf``
diagnoses first and can fix what an interrupted session left behind.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

from bingo_sdhdf.application.append import (
    DEFAULT_VERSION,
    append_history,
)
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageAppenderPort

#: The header table that carries the lifecycle fields.
PRIMARY_HEADER = "metadata/primary_header"
#: ``closed`` when the session ended as intended, ``aborted`` when it did not.
CLOSED = "closed"
ABORTED = "aborted"
#: Lifecycle fields this module stamps.
STATUS_FIELD = "OBSERVATION_STATUS"
UTC_END_FIELD = "UTC_END"


def finish_sdhdf(
    path: str | Path,
    *,
    status: str = CLOSED,
    utc_end: str,
    appender: StorageAppenderPort,
    schema_repository: SchemaRepositoryPort,
    process: str,
    description: str | None = None,
    arguments: str | None = None,
    host: str | None = None,
    version: str = DEFAULT_VERSION,
) -> int:
    """Declare the session finished: status, ``UTC_END`` and a history row.

    Args:
        path: the SDHDF file to stamp (only metadata is touched).
        status: ``closed`` (default) or ``aborted``.
        utc_end: the end time, in SDHDF's ``YYYY-MM-DDThh:mm:ss`` shape.
        appender: storage adapter used for the in-place writes.
        schema_repository: source of the ``metadata/history`` contract.
        process: what closed the session (e.g. ``uirapuru_record``).
        description: what it says about the session (frames, chunks, load…).
        arguments: free-form extra context, stored in ``PROCESS_ARGUMENTS``.
        host: the host that closed it (``PROCESSING_HOST``).
        version: schema version used to type the history row.

    Returns:
        The number of history rows in the file after the append.
    """
    if status not in (CLOSED, ABORTED):
        allowed = f"{CLOSED}, {ABORTED}"
        message = f"unknown status {status!r}: expected one of {allowed}"
        raise ValueError(message)
    # the fields may be absent from an older schema: False then, and the file is
    # still closed by its history row (the status stays a diagnostic, not a gate)
    appender.set_table_field(path, table_path=PRIMARY_HEADER, field=UTC_END_FIELD, value=utc_end)
    appender.set_table_field(path, table_path=PRIMARY_HEADER, field=STATUS_FIELD, value=status)
    return append_history(
        path,
        process=process,
        description=description,
        arguments=arguments,
        host=host,
        appender=appender,
        schema_repository=schema_repository,
        version=version,
    )
