"""src/bingo_sdhdf/application/streaming.py

Append-only (streaming) SDHDF writing for long, growing acquisitions.

The engine's default writer persists a whole :class:`SdhdfDocument` at once:
every dump reads and rewrites the entire file, which is O(N) per dump and
O(N^2) over a session -- and needs roughly *three* times the file size in RAM at
the flush peak. That does not scale to a 24 h acquisition of a 4096-channel
waterfall: the file reaches several GB, the closing rewrite takes minutes, and
the peak was measured killing the recorder with the OOM killer in the field.

This module is the append-only counterpart. The file is created once
(:func:`create_streaming`) with the waterfall data arrays and the provenance
tables **resizable** (``maxshape`` + chunked storage), and each dump appends
only the new rows (:func:`append_integrations`, :func:`append_history`) --
reading and writing nothing that is already on disk. The closing facts are
stamped into single table rows in place (:func:`stamp`).

The storage adapter owns the HDF5 resize; this layer owns only the schema-aware
coercion of a row. It depends on the ports, never on a concrete adapter, so the
legacy ``sdhdf_27`` backend can implement the same contract.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import numpy as np

from bingo_sdhdf.application.observations import (
    build_observation,
    collect_system_info,
    load_observation_metadata,
)
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageStreamWriterPort

__all__ = [
    "STREAMING_RESIZABLE_PATHS",
    "append_history",
    "append_integrations",
    "append_table_row",
    "create_streaming",
    "overwrite",
    "set_attribute",
    "stamp",
]

#: datasets that are created empty and grow by append: the two waterfall data
#: arrays (one per data group) and the provenance tables that start with no
#: rows. Everything else in the file is written once, whole.
STREAMING_RESIZABLE_PATHS: tuple[str, ...] = (
    "beam_0/band_0/astronomy_data/data",
    "beam_0/band_0/calibrator_data/data",
    "metadata/history",
    "metadata/software_versions",
)

_HISTORY_PATH = "metadata/history"


def create_streaming(
    path: str | Path,
    *,
    metadata_path: str | Path | None = None,
    metadata: Mapping[str, object] | None = None,
    schema_repository: SchemaRepositoryPort,
    writer: StorageStreamWriterPort,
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
    """Create an SDHDF file whose waterfall and provenance tables are append-only.

    Same observation-metadata contract as
    :func:`~bingo_sdhdf.application.observations.init_observation`, but the
    datasets in :data:`STREAMING_RESIZABLE_PATHS` are created **empty** and
    resizable, ready for :func:`append_integrations` / :func:`append_history`.

    ``products``/``channels``/``bins`` override the tail shape the data arrays
    are created with (otherwise it comes from the metadata's ``band_parameters``
    row). They are the numbers the caller will actually append, so a stream
    whose product count disagrees with the declared metadata still lands in a
    dataset that fits it.
    """
    if metadata is None:
        if metadata_path is None:
            raise ValueError("provide metadata_path or metadata")
        metadata = load_observation_metadata(metadata_path)
    system_info = collect_system_info() if include_system else {}
    builder = build_observation(
        metadata,
        system_info,
        schema_repository=schema_repository,
        version=version,
        beams=beams,
        bands=bands,
        compression=compression,
        compression_opts=compression_opts,
    )
    # the resizable data arrays have to be shaped like the rows that will be
    # appended, which the caller knows (and the metadata declares) -- not like
    # the schema's own defaults
    counts = _declared_counts(builder.document)
    if products is not None:
        counts["polarisations"] = max(int(products), 1)
    if channels is not None:
        counts["channels"] = max(int(channels), 1)
    if bins is not None:
        counts["bins"] = max(int(bins), 1)
    builder.size_data_arrays(**counts)
    builder.mark_resizable(STREAMING_RESIZABLE_PATHS)
    builder.write(path, writer=writer)


def _declared_counts(document) -> dict[str, int]:
    """The band's counts as the observation metadata declares them.

    Read from the ``band_parameters`` row the builder already filled. Falls back
    to one of everything (so the arrays are shaped, never invented) when the
    table has no row.
    """
    counts = {"integrations": 1, "polarisations": 1, "channels": 1, "bins": 1}
    node = document.find("beam_0/metadata/band_parameters")
    rows = getattr(node, "data", None)
    if rows is None or len(rows) == 0:
        return counts
    fields = {
        "integrations": "NUMBER_OF_INTEGRATIONS",
        "polarisations": "NUMBER_OF_POLARISATIONS",
        "channels": "NUMBER_OF_CHANNELS",
        "bins": "NUMBER_OF_BINS",
    }
    for key, field in fields.items():
        if field in rows.dtype.names:
            counts[key] = max(int(rows[field][0]), 1)
    return counts


def append_integrations(
    path: str | Path,
    values: np.ndarray,
    *,
    dataset_path: str,
    writer: StorageStreamWriterPort,
) -> int:
    """Append integration rows to a resizable waterfall ``data`` array.

    ``values`` is shaped ``(n_new, n_products, n_channels, n_bins)``; the call
    writes only those rows. Returns the dataset's new length along the
    integration axis.
    """
    return writer.append_array(path, dataset_path, np.asarray(values, dtype="<f4"), axis=0)


def append_history(
    path: str | Path,
    *,
    process: str,
    writer: StorageStreamWriterPort,
    description: str | None = None,
    arguments: str | None = None,
    host: str | None = None,
    log: str | None = None,
    date: str | None = None,
) -> int:
    """Append one ``metadata/history`` row; return the table's row count."""
    row: dict[str, object] = {"PROCESS": process}
    for name, value in (
        ("PROCESS_DESCRIPTION", description),
        ("PROCESS_ARGUMENTS", arguments),
        ("PROCESSING_HOST", host),
        ("PROCESS_LOG", log),
        ("DATE", date),
    ):
        if value is not None:
            row[name] = value
    return writer.append_row(path, _HISTORY_PATH, row)


def stamp(
    path: str | Path,
    dataset_path: str,
    values: Mapping[str, object],
    *,
    writer: StorageStreamWriterPort,
    row: int = 0,
) -> bool:
    """Write ``values`` into one row of a table **in place**.

    This is how the closing facts (``UTC_END``, the integration count, the
    measured integration time, the software identity) are recorded without
    rewriting the waterfall. Returns ``False`` when the table or the row is
    absent.
    """
    return writer.write_row(path, dataset_path, values, row=row)


def append_table_row(
    path: str | Path,
    dataset_path: str,
    values: Mapping[str, object],
    *,
    writer: StorageStreamWriterPort,
) -> int:
    """Append one row to a resizable table dataset; return the row count."""
    return writer.append_row(path, dataset_path, values)


def set_attribute(
    path: str | Path,
    dataset_path: str,
    name: str,
    value: str,
    *,
    writer: StorageStreamWriterPort,
) -> bool:
    """Set a dataset attribute's value slot (e.g. the ``PRODUCT_TYPE`` names)."""
    return writer.set_attribute_value(path, dataset_path, name, value)


def overwrite(
    path: str | Path,
    dataset_path: str,
    values: np.ndarray,
    *,
    writer: StorageStreamWriterPort,
) -> bool:
    """Overwrite a fixed-size dataset in place (the band's ``frequency`` axis)."""
    return writer.overwrite_dataset(path, dataset_path, np.asarray(values))
