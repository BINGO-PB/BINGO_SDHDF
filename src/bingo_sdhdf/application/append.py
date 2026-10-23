"""src/bingo_sdhdf/application/append.py

Incremental writes: add integrations (and provenance rows) to a file that is
already on disk.

An acquisition *grows* an SDHDF file: the recorder receives frames and has to
persist them as they arrive. Rewriting the file on every flush costs the whole
file each time (read the accumulated waterfall, write it back, add one history
row), which on a 24 h session is quadratic work and minutes of latency. These
use cases add only what is new, through
:class:`~bingo_sdhdf.ports.storage.StorageAppenderPort`.

The typed row for a history append is built here, from the *schema* contract,
so the adapter only has to resize and write (it never has to know which fields
exist or their widths).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import socket
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from bingo_sdhdf.application.history import utc_now
from bingo_sdhdf.application.rows import fill_rows
from bingo_sdhdf.domain.schema_model import FieldSchema
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageAppenderPort

#: Default SDHDF schema used to type the rows this module appends.
DEFAULT_VERSION = "bingo-1.0"
_HISTORY_PATH = "metadata/history"
_SOFTWARE_PATH = "metadata/software_versions"
#: Data groups that hold a waterfall payload (``<group>/data`` + ``<group>/time``).
ASTRONOMY_DATA = "astronomy_data"
CALIBRATOR_DATA = "calibrator_data"
#: The band-level table that states how many integrations the group holds.
_DECLARED_INTEGRATIONS = "NUMBER_OF_INTEGRATIONS"
_PARAMETERS_FOR_GROUP = {
    ASTRONOMY_DATA: "band_parameters",
    CALIBRATOR_DATA: "calibrator_band_parameters",
}


@dataclass(frozen=True)
class AppendResult:
    """Outcome of :func:`append_integrations`."""

    #: Total integrations in the file after the append.
    integrations: int
    #: Index of the first integration written by this call.
    first_index: int

    @property
    def written(self) -> int:
        """Number of integrations this call added."""
        return self.integrations - self.first_index


def append_integrations(
    path: str | Path,
    *,
    band: str,
    payload: np.ndarray,
    times_s: Sequence[float] | None = None,
    frequencies_mhz: np.ndarray | None = None,
    appender: StorageAppenderPort,
    data_group: str = ASTRONOMY_DATA,
    update_declared_count: bool = True,
) -> AppendResult:
    """Append ``payload`` to ``band``'s waterfall (and its axes).

    Args:
        path: the SDHDF file to grow (must use the schema's resizable layout).
        band: band group path, e.g. ``beam_0/band_0``.
        payload: block shaped ``(integrations, ...)``, matching the waterfall's
            rank (``(n, pol, channels, bins)``).
        times_s: seconds since the file's ``UTC_START`` of each new
            integration (float64); written to the band's ``time`` scale so the
            waterfall always has a time axis. Seconds — not MJD days — because
            the cadence is sub-second and a float64 MJD cannot resolve it
            monotonically (ADR-0011).
        frequencies_mhz: ``(integrations, channels)`` channel centres for the
            new integrations; written to the band's ``frequency`` scale.
        appender: the storage adapter that performs the resize + write.
        data_group: ``astronomy_data`` (default) or ``calibrator_data``.
        update_declared_count: keep ``NUMBER_OF_INTEGRATIONS`` in the band's
            parameters table equal to what the waterfall actually holds, so the
            file never claims a count it does not have.
    """
    block = np.asarray(payload)
    data_path = f"{band}/{data_group}/data"
    time_path = f"{band}/{data_group}/time"
    frequency_path = f"{band}/{data_group}/frequency"
    total = appender.append_waterfall(
        path,
        data_path=data_path,
        payload=block,
        time_path=time_path if times_s is not None else None,
        times_s=times_s,
        frequency_path=frequency_path if frequencies_mhz is not None else None,
        frequencies_mhz=frequencies_mhz,
    )
    if update_declared_count:
        target = _parameters_target(band, data_group)
        if target is not None:
            table_path, row = target
            appender.set_table_field(
                path,
                table_path=table_path,
                field=_DECLARED_INTEGRATIONS,
                value=total,
                row=row,
            )
    return AppendResult(integrations=total, first_index=total - int(block.shape[0]))


def _parameters_target(band: str, data_group: str) -> tuple[str, int] | None:
    """Locate the parameters row that declares this band's counts.

    ``beam_parameters``/``band_parameters`` live one level *above* the band
    group (``beam_0/metadata/band_parameters``) with one row per band, in band
    order — the same order the writer fills them in.
    """
    table = _PARAMETERS_FOR_GROUP.get(data_group)
    beam, _, band_name = band.rpartition("/")
    if not beam or table is None:
        return None
    return f"{beam}/metadata/{table}", _band_row(band_name)


def _band_row(band_name: str) -> int:
    """Row index of a band instance (``band_0`` -> 0); 0 when unnumbered."""
    _, _, suffix = band_name.rpartition("_")
    return int(suffix) if suffix.isdigit() else 0


def append_history(
    path: str | Path,
    *,
    process: str,
    description: str | None = None,
    arguments: str | None = None,
    host: str | None = None,
    log: str | None = None,
    date: str | None = None,
    appender: StorageAppenderPort,
    schema_repository: SchemaRepositoryPort,
    version: str = DEFAULT_VERSION,
) -> int:
    """Append a ``metadata/history`` row without rewriting the file.

    Returns the total number of history rows. The row is typed from the schema
    contract (``metadata/history`` fields), so the widths in the file and in
    the schema cannot drift apart.
    """
    rows = _typed_rows(
        {
            "DATE": date or utc_now(),
            "PROCESS": process,
            "PROCESS_DESCRIPTION": description,
            "PROCESS_ARGUMENTS": arguments,
            "PROCESSING_HOST": host or socket.gethostname(),
            "PROCESS_LOG": log,
        },
        schema_repository=schema_repository,
        version=version,
        table_path=_HISTORY_PATH,
    )
    return appender.append_table_rows(path, table_path=_HISTORY_PATH, rows=rows)


def append_software_version(
    path: str | Path,
    *,
    process: str,
    software: str,
    description: str | None = None,
    version: str | None = None,
    appender: StorageAppenderPort,
    schema_repository: SchemaRepositoryPort,
    schema_version: str = DEFAULT_VERSION,
) -> int:
    """Append a ``metadata/software_versions`` row; return the number of rows."""
    rows = _typed_rows(
        {
            "PROCESS": process,
            "SOFTWARE": software,
            "SOFTWARE_DESCRIPTION": description,
            "SOFTWARE_VERSION": version,
        },
        schema_repository=schema_repository,
        version=schema_version,
        table_path=_SOFTWARE_PATH,
    )
    return appender.append_table_rows(path, table_path=_SOFTWARE_PATH, rows=rows)


def _typed_rows(
    values: Mapping[str, object],
    *,
    schema_repository: SchemaRepositoryPort,
    version: str,
    table_path: str,
) -> np.ndarray:
    """Build a one-row array for ``table_path`` from the schema contract."""
    fields = _table_fields(schema_repository, version, table_path)
    return fill_rows(fields, [values])


def _table_fields(
    schema_repository: SchemaRepositoryPort, version: str, table_path: str
) -> tuple[FieldSchema, ...]:
    node = schema_repository.get(version).root
    for part in table_path.split("/"):
        if part == "metadata":
            node = node.group(part)
        else:
            dataset = node.dataset(part)
            if dataset.fields is None:
                raise ValueError(f"{table_path}: not a table dataset in schema {version!r}")
            return dataset.fields
    raise ValueError(f"{table_path}: not found in schema {version!r}")
