"""src/bingo_sdhdf/factory.py

Composition root: wire the default (h5py) storage adapters to the use cases.

The rest of the package stays hexagonal — application depends on ports, never
on adapters. This module is the single place that knows the h5py backend is the
default for ``sdhdf_3x``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import numpy as np

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Reader, Hdf5Writer
from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.adapters.netcdf4 import NetcdfExporter
from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.application.history import HistoryEntry, HistoryRecorder, SoftwareVersion
from bingo_sdhdf.application.history import query_history as _query_history
from bingo_sdhdf.application.history import query_software_versions as _query_software_versions
from bingo_sdhdf.application.observations import collect_system_info as _collect_system_info
from bingo_sdhdf.application.observations import init_observation as _init_observation
from bingo_sdhdf.application.observations import (
    load_observation_metadata as _load_observation_metadata,
)
from bingo_sdhdf.application.sdhdf import (
    read_sdhdf as _read,
)
from bingo_sdhdf.application.sdhdf import (
    write_sdhdf as _write,
)
from bingo_sdhdf.application.streaming import (
    append_history as _append_history,
)
from bingo_sdhdf.application.streaming import (
    append_integrations as _append_integrations,
)
from bingo_sdhdf.application.streaming import (
    append_table_row as _append_table_row,
)
from bingo_sdhdf.application.streaming import (
    create_streaming as _create_streaming,
)
from bingo_sdhdf.application.streaming import (
    overwrite as _overwrite,
)
from bingo_sdhdf.application.streaming import (
    set_attribute as _set_attribute,
)
from bingo_sdhdf.application.streaming import (
    stamp as _stamp,
)
from bingo_sdhdf.application.validate import ValidationReport
from bingo_sdhdf.application.validate import validate_sdhdf as _validate
from bingo_sdhdf.application.visualize import visualize_sdhdf as _visualize
from bingo_sdhdf.domain.data_model import SdhdfDocument


def default_reader() -> Hdf5Reader:
    """Return a default :class:`~bingo_sdhdf.ports.storage.StorageReaderPort`
    implementation (h5py backend)."""
    return Hdf5Reader()


def default_writer() -> Hdf5Writer:
    """Return a default :class:`~bingo_sdhdf.ports.storage.StorageWriterPort`
    implementation (h5py backend)."""
    return Hdf5Writer()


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
) -> None:
    """Create an (empty) SDHDF file from the schema contract.

    Args:
        path: output file path.
        version: schema registry key (default ``"bingo-1.0"``).
        beams: number of ``beam`` instances to create.
        bands: number of ``band`` instances per beam.
        fill_defaults: fill tables with schema-default rows before writing.
    """
    builder = SdhdfBuilder(default_schema_repository(), version=version, beams=beams, bands=bands)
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
    """Append a ``metadata/history`` row to ``path`` (read-modify-write)."""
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
    """Append a ``metadata/software_versions`` row to ``path``
    (read-modify-write)."""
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
) -> None:
    """Create an SDHDF file from an observation-metadata template.

    Provide exactly one of ``metadata_path`` (a JSON template) or ``metadata``
    (a dict). Live controller facts are collected and merged into the
    controller row unless ``include_system=False``. ``compression`` (e.g.
    ``"gzip"``) applies the HDF5 filter to the data-array datasets.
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
    )


def create_streaming(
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
    products: int | None = None,
    channels: int | None = None,
    bins: int | None = None,
) -> None:
    """Create an **append-only** SDHDF file with the default writer.

    Like :func:`init_observation`, but the waterfall data arrays and the
    provenance tables are created empty and resizable, ready for
    :func:`append_integrations` / :func:`append_history` -- the streaming path
    for long acquisitions (see :mod:`bingo_sdhdf.application.streaming`).
    """
    _create_streaming(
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
        products=products,
        channels=channels,
        bins=bins,
    )


def append_integrations(
    path: str | Path,
    values: np.ndarray,
    *,
    dataset_path: str,
) -> int:
    """Append integration rows to a streaming file's resizable waterfall."""
    return _append_integrations(path, values, dataset_path=dataset_path, writer=default_writer())


def append_history(
    path: str | Path,
    *,
    process: str,
    description: str | None = None,
    arguments: str | None = None,
    host: str | None = None,
    log: str | None = None,
    date: str | None = None,
) -> int:
    """Append one ``metadata/history`` row to a streaming file; return the count."""
    return _append_history(
        path,
        process=process,
        description=description,
        arguments=arguments,
        host=host,
        log=log,
        date=date,
        writer=default_writer(),
    )


def stamp_row(
    path: str | Path,
    dataset_path: str,
    values: Mapping[str, object],
    *,
    row: int = 0,
) -> bool:
    """Write ``values`` into one table row of a streaming file, in place."""
    return _stamp(path, dataset_path, values, row=row, writer=default_writer())


def set_dataset_attribute(
    path: str | Path,
    dataset_path: str,
    name: str,
    value: str,
) -> bool:
    """Set a dataset attribute's value slot (e.g. the ``PRODUCT_TYPE`` names)."""
    return _set_attribute(path, dataset_path, name, value, writer=default_writer())


def overwrite_dataset(
    path: str | Path,
    dataset_path: str,
    values: np.ndarray,
) -> bool:
    """Overwrite a fixed-size dataset in place (the band's ``frequency`` axis)."""
    return _overwrite(path, dataset_path, values, writer=default_writer())


def append_table_row(
    path: str | Path,
    dataset_path: str,
    values: Mapping[str, object],
) -> int:
    """Append one row to a resizable table of a streaming file; return the count."""
    return _append_table_row(path, dataset_path, values, writer=default_writer())
