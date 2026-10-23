"""src/bingo_sdhdf/factory.py

Composition root: wire the default (h5py) storage adapters to the use cases.

The rest of the package stays hexagonal — application depends on ports, never
on adapters. This module is the single place that knows the h5py backend is the
default for ``sdhdf_3x``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import warnings
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Appender, Hdf5Reader, Hdf5Writer
from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.adapters.netcdf4 import NetcdfExporter
from bingo_sdhdf.application.append import (
    AppendResult,
)
from bingo_sdhdf.application.append import (
    append_history as _append_history,
)
from bingo_sdhdf.application.append import (
    append_integrations as _append_integrations,
)
from bingo_sdhdf.application.append import (
    append_software_version as _append_software_version,
)
from bingo_sdhdf.application.create import BandShape, SdhdfBuilder
from bingo_sdhdf.application.finish import finish_sdhdf as _finish_sdhdf
from bingo_sdhdf.application.history import HistoryEntry, HistoryRecorder, SoftwareVersion
from bingo_sdhdf.application.history import query_history as _query_history
from bingo_sdhdf.application.history import query_software_versions as _query_software_versions
from bingo_sdhdf.application.observations import collect_system_info as _collect_system_info
from bingo_sdhdf.application.observations import init_observation as _init_observation
from bingo_sdhdf.application.observations import (
    load_observation_metadata as _load_observation_metadata,
)
from bingo_sdhdf.application.repair import RepairReport
from bingo_sdhdf.application.repair import inspect_sdhdf as _inspect_sdhdf
from bingo_sdhdf.application.repair import repair_sdhdf as _repair_sdhdf
from bingo_sdhdf.application.sdhdf import (
    read_sdhdf as _read,
)
from bingo_sdhdf.application.sdhdf import (
    write_sdhdf as _write,
)
from bingo_sdhdf.application.validate import ValidationReport
from bingo_sdhdf.application.validate import validate_sdhdf as _validate
from bingo_sdhdf.application.visualize import visualize_sdhdf as _visualize
from bingo_sdhdf.domain.data_model import SdhdfDocument
from bingo_sdhdf.ports.storage import AppendNotSupportedError


def default_reader() -> Hdf5Reader:
    """Return a default :class:`~bingo_sdhdf.ports.storage.StorageReaderPort`
    implementation (h5py backend)."""
    return Hdf5Reader()


def default_writer() -> Hdf5Writer:
    """Return a default :class:`~bingo_sdhdf.ports.storage.StorageWriterPort`
    implementation (h5py backend)."""
    return Hdf5Writer()


def default_appender() -> Hdf5Appender:
    """Return a default :class:`~bingo_sdhdf.ports.storage.StorageAppenderPort`
    implementation (h5py backend)."""
    return Hdf5Appender()


def default_schema_repository() -> JsonSchemaRepository:
    """Return the default JSON-file-backed schema repository."""
    return JsonSchemaRepository()


def read_sdhdf(path: str | Path, *, lazy: bool = True) -> SdhdfDocument:
    """Read an SDHDF file with the default h5py reader."""
    return _read(path, reader=default_reader(), lazy=lazy)


def write_sdhdf(document: SdhdfDocument, path: str | Path) -> None:
    """Write a domain document with the default h5py writer."""
    _write(document, path, writer=default_writer())


def create_sdhdf(
    path: str | Path,
    *,
    version: str = "bingo-1.0",
    beams: int = 1,
    bands: int = 1,
    fill_defaults: bool = True,
    band_shape: BandShape | None = None,
) -> None:
    """Create an (empty) SDHDF file from the schema contract.

    Args:
        path: output file path.
        version: schema registry key (default ``"bingo-1.0"``).
        beams: number of ``beam`` instances to create.
        bands: number of ``band`` instances per beam.
        fill_defaults: fill tables with schema-default rows before writing.
        band_shape: dimensions of the data arrays a producer will write;
            ``None`` keeps the schema's defaults and one placeholder row (a
            template), a shape creates truly empty arrays sized for the data
            (what a recording wants: appends then only grow the time axis).
    """
    builder = SdhdfBuilder(
        default_schema_repository(),
        version=version,
        beams=beams,
        bands=bands,
        band_shape=band_shape,
    )
    if fill_defaults:
        builder.fill_defaults()
    builder.write(path, writer=default_writer())


def validate_sdhdf(path: str | Path, *, version: str = "bingo-1.0") -> ValidationReport:
    """Validate ``path`` against ``version``'s schema with the default
    reader and schema repository."""
    return _validate(
        path,
        version=version,
        schema_repository=default_schema_repository(),
        reader=default_reader(),
    )


def visualize_sdhdf(path: str | Path) -> str:
    """Render ``path``'s content tree (metadata only) with the default
    reader."""
    return _visualize(path, reader=default_reader())


def append_integrations(
    path: str | Path,
    *,
    band: str,
    payload: np.ndarray,
    times_s: Sequence[float] | None = None,
    frequencies_mhz: np.ndarray | None = None,
    data_group: str = "astronomy_data",
) -> AppendResult:
    """Append integrations to ``band`` of ``path`` with the default appender.

    This is the incremental path: the file is grown in place, so a flush costs
    the new frames instead of the whole waterfall (see
    :mod:`bingo_sdhdf.application.append`). ``times_s`` (seconds since the
    file's ``UTC_START``) and ``frequencies_mhz`` grow the band's axes with the
    data.
    """
    return _append_integrations(
        path,
        band=band,
        payload=payload,
        times_s=times_s,
        frequencies_mhz=frequencies_mhz,
        appender=default_appender(),
        data_group=data_group,
    )


def finish_sdhdf(
    path: str | Path,
    *,
    status: str = "closed",
    utc_end: str,
    process: str,
    description: str | None = None,
    arguments: str | None = None,
    host: str | None = None,
) -> int:
    """Declare a session finished: status, ``UTC_END`` and a history row.

    Metadata only, written in place: the waterfall that was just recorded is not
    touched. ``status`` is ``closed`` (default) or ``aborted``. Returns the
    number of history rows after the append.
    """
    return _finish_sdhdf(
        path,
        status=status,
        utc_end=utc_end,
        appender=default_appender(),
        schema_repository=default_schema_repository(),
        process=process,
        description=description,
        arguments=arguments,
        host=host,
    )


def record_history(
    path: str | Path,
    *,
    process: str,
    description: str | None = None,
    arguments: str | None = None,
    host: str | None = None,
    log: str | None = None,
    date: str | None = None,
) -> None:
    """Append a ``metadata/history`` row to ``path``.

    Appends in place when the file carries the schema's resizable layout (the
    cost is the row, not the file). A file written before that layout existed is
    rewritten instead (read-modify-write), which
    ``sdhdf repair --rebuild-layout`` fixes permanently.
    """
    try:
        _append_history(
            path,
            process=process,
            description=description,
            arguments=arguments,
            host=host,
            log=log,
            date=date,
            appender=default_appender(),
            schema_repository=default_schema_repository(),
        )
    except AppendNotSupportedError:
        message = (
            f"{path}: history is not appendable (fixed layout); rewriting the whole file. "
            "Run ``sdhdf repair --rebuild-layout`` once to make it incremental."
        )
        warnings.warn(message, stacklevel=2)
        document = read_sdhdf(path, lazy=False)
        HistoryRecorder(document).record_history(
            process=process,
            description=description,
            arguments=arguments,
            host=host,
            log=log,
            date=date,
        )
        write_sdhdf(document, path)


def record_software_version(
    path: str | Path,
    *,
    process: str,
    software: str,
    description: str | None = None,
    version: str | None = None,
) -> None:
    """Append a ``metadata/software_versions`` row to ``path`` (append-first)."""
    try:
        _append_software_version(
            path,
            process=process,
            software=software,
            description=description,
            version=version,
            appender=default_appender(),
            schema_repository=default_schema_repository(),
        )
    except AppendNotSupportedError:
        message = (
            f"{path}: software_versions is not appendable (fixed layout); rewriting the "
            "whole file. Run ``sdhdf repair --rebuild-layout`` once to make it incremental."
        )
        warnings.warn(message, stacklevel=2)
        document = read_sdhdf(path, lazy=False)
        HistoryRecorder(document).record_software_version(
            process=process,
            software=software,
            description=description,
            version=version,
        )
        write_sdhdf(document, path)


def query_history(path: str | Path) -> tuple[HistoryEntry, ...]:
    """Return the processing-history rows of ``path``."""
    return _query_history(read_sdhdf(path, lazy=False))


def query_software_versions(path: str | Path) -> tuple[SoftwareVersion, ...]:
    """Return the software-version rows of ``path``."""
    return _query_software_versions(read_sdhdf(path, lazy=False))


def export_netcdf(path: str | Path, output: str | Path | None = None) -> None:
    """Export an SDHDF file to NETCDF4 via the optional netCDF4 adapter.

    Args:
        path: SDHDF file to export.
        output: destination ``.nc`` path; defaults to ``path`` with a
            ``.nc`` suffix.
    """
    target = Path(output) if output is not None else Path(str(path)).with_suffix(".nc")
    NetcdfExporter().export(read_sdhdf(path, lazy=False), target)


def load_observation_metadata(path: str | Path) -> dict[str, object]:
    """Load an observation-metadata JSON template (see ``refs/``)."""
    return _load_observation_metadata(path)


def inspect_sdhdf(path: str | Path) -> RepairReport:
    """Report what is wrong with ``path`` (read-only; safe on a live file)."""
    return _inspect_sdhdf(path, reader=default_reader())


def repair_sdhdf(
    path: str | Path,
    *,
    status: str = "closed",
    utc_end: str | None = None,
    host: str | None = None,
    rebuild_layout: bool = False,
    dry_run: bool = False,
    version: str = "bingo-1.0",
) -> RepairReport:
    """Finish an interrupted file: status, ``UTC_END``, history row.

    ``rebuild_layout`` also rewrites the file with the schema's resizable layout
    (the file becomes appendable/incremental). Nothing is discarded.
    """
    return _repair_sdhdf(
        path,
        reader=default_reader(),
        writer=default_writer(),
        status=status,
        utc_end=utc_end,
        host=host,
        rebuild_layout=rebuild_layout,
        dry_run=dry_run,
        schema_repository=default_schema_repository(),
        version=version,
    )


def collect_system_info() -> dict[str, str]:
    """Collect live facts about the acquisition host (controller row)."""
    return _collect_system_info()


def init_observation(
    path: str | Path,
    *,
    metadata_path: str | Path | None = None,
    metadata: Mapping[str, object] | None = None,
    version: str = "bingo-1.0",
    beams: int = 1,
    bands: int = 1,
    include_system: bool = True,
    compression: str | None = None,
    compression_opts: int | None = None,
    band_shape: BandShape | None = None,
) -> None:
    """Create an SDHDF file from an observation-metadata template.

    Provide exactly one of ``metadata_path`` (a JSON template) or ``metadata``
    (a dict). Live controller facts are collected and merged into the
    controller row unless ``include_system=False``. ``compression`` (e.g.
    ``"gzip"``) applies the HDF5 filter to the data-array datasets.
    ``band_shape`` declares the data dimensions the recording will produce, so
    the arrays are born the right size and the appends only grow the time axis.
    """
    _init_observation(
        path,
        metadata_path=metadata_path,
        metadata=metadata,
        schema_repository=default_schema_repository(),
        writer=default_writer(),
        version=version,
        beams=beams,
        bands=bands,
        include_system=include_system,
        compression=compression,
        compression_opts=compression_opts,
        band_shape=band_shape,
    )
