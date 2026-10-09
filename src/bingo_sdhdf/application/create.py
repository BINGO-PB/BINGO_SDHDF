"""src/bingo_sdhdf/application/create.py

Schema-driven creation of (empty) SDHDF files.

Builds a :class:`~bingo_sdhdf.domain.data_model.SdhdfDocument` from a
structural schema (:func:`~bingo_sdhdf.domain.data_model.build_document`),
lets callers fill table rows, data arrays and the BINGO controller's "other
libraries", then persists it through a
:class:`~bingo_sdhdf.ports.storage.StorageWriterPort`.

The use case depends only on ports (schema repository, storage writer);
concrete adapters are wired at the composition root (:mod:`bingo_sdhdf.factory`).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from bingo_sdhdf.application.libraries import LibraryResolver
from bingo_sdhdf.application.rows import coerce_value, fill_rows
from bingo_sdhdf.domain.data_model import DatasetNode, GroupNode, SdhdfDocument, build_document
from bingo_sdhdf.domain.schema_model import DatasetSchema, FieldSchema, SdhdfSchema
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageWriterPort

# Data-array SDHDF classes whose payloads are materialized as empty arrays.
_DATA_ARRAY_CLASSES = frozenset(
    {"sdhdf_waterfall", "sdhdf_frequency", "sdhdf_flags", "sdhdf_weights"}
)
_DEFAULT_ARRAY_DTYPE = "float32"

_ROW_VALUE = str | int | float | bytes | None


def _walk_groups(group: GroupNode) -> list[GroupNode]:
    groups = [group]
    for child in group.groups.values():
        groups.extend(_walk_groups(child))
    return groups


def _default_rows(fields: Sequence[FieldSchema]) -> list[dict[str, object]]:
    return [{field.name: field.default for field in fields}]


def _band_shape_params(schema: SdhdfSchema) -> dict[str, int]:
    """Derive data-array dimensions from the ``band_parameters`` contract."""
    try:
        band_parameters = schema.root.group("beam").group("metadata").dataset("band_parameters")
        values = {
            "integrations": _int_default(band_parameters, "NUMBER_OF_INTEGRATIONS"),
            "polarisations": _int_default(band_parameters, "NUMBER_OF_POLARISATIONS"),
            "channels": _int_default(band_parameters, "NUMBER_OF_CHANNELS"),
            "bins": _int_default(band_parameters, "NUMBER_OF_BINS"),
        }
    except KeyError:
        values = {"integrations": 0, "polarisations": 0, "channels": 0, "bins": 0}
    return {key: max(value, 1) for key, value in values.items()}


def _int_default(dataset: DatasetSchema, field_name: str) -> int:
    try:
        default = dataset.field(field_name).default
    except KeyError:
        return 0
    if default is None:
        return 0
    return int(float(default))


def _default_array_shape(sdhdf_class: str, params: Mapping[str, int]) -> tuple[int, ...]:
    if sdhdf_class == "sdhdf_frequency":
        return (params["integrations"], params["channels"])
    return (
        params["integrations"],
        params["polarisations"],
        params["channels"],
        params["bins"],
    )


class SdhdfBuilder:
    """Builds and writes an SDHDF document from a schema contract."""

    def __init__(
        self,
        schema_repository: SchemaRepositoryPort,
        version: str = "bingo-1.0",
        *,
        beams: int = 1,
        bands: int = 1,
        compression: str | None = None,
        compression_opts: int | None = None,
    ) -> None:
        self._schema = schema_repository.get(version)
        self._document = build_document(self._schema, beams=beams, bands=bands)
        self._beams = beams
        self._bands = bands
        if compression is not None:
            self._apply_compression(compression, compression_opts)

    def _apply_compression(self, compression: str, compression_opts: int | None) -> None:
        """Set the HDF5 filter on every data-array dataset (waterfall etc.)."""
        for group in _walk_groups(self._document.root):
            for dataset in group.datasets.values():
                if dataset.sdhdf_class in _DATA_ARRAY_CLASSES:
                    dataset.compression = compression
                    dataset.compression_opts = compression_opts

    @property
    def document(self) -> SdhdfDocument:
        """The content tree under construction."""
        return self._document

    def fill_defaults(self) -> None:
        """Fill every table with rows of schema defaults.

        ``beam_parameters`` gets ``beams`` rows and ``band_parameters`` /
        ``calibrator_band_parameters`` get ``bands`` rows; all other tables
        get a single row.
        """
        for group in _walk_groups(self._document.root):
            for name, dataset in group.datasets.items():
                if dataset.fields is None:
                    continue
                rows = _default_rows(dataset.fields)
                if name in ("band_parameters", "calibrator_band_parameters"):
                    rows *= self._bands
                elif name == "beam_parameters":
                    rows *= self._beams
                elif name in ("history", "software_versions"):
                    continue  # provenance tables start empty; append via the history recorder
                self._set_table_data(dataset, rows)

    def set_rows(self, path: str, rows: Sequence[Mapping[str, _ROW_VALUE]]) -> None:
        """Fill a table's rows, merging into existing rows when the row count
        matches."""
        node = self._document.find(path)
        if not isinstance(node, DatasetNode) or node.fields is None:
            raise ValueError(f"{path!r} is not a table dataset")
        field_names = {field.name for field in node.fields}
        row_list = [dict(row) for row in rows]
        for row in row_list:
            for name in row:
                if name not in field_names:
                    raise ValueError(f"{path!r} has no field {name!r}")

        current = node.data if isinstance(node.data, np.ndarray) else None
        if current is not None and current.shape[0] == len(row_list):
            for index, row in enumerate(row_list):
                for name, value in row.items():
                    current[index][name] = coerce_value(value, current.dtype[name])
            node.shape = tuple(current.shape)
        else:
            array = fill_rows(node.fields, row_list)
            node.data = array
            node.shape = tuple(array.shape)

    def set_row(self, path: str, values: Mapping[str, _ROW_VALUE]) -> None:
        """Fill a single table row (row 0) at ``path``."""
        self.set_rows(path, [values])

    def set_other_libraries(
        self,
        *,
        python: Sequence[str] = (),
        c: Sequence[str] = (),
        config: str | Path | Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        """Resolve the controller's ``OTHER_*_LIBRARIES`` KEY=VALUE pairs via
        :class:`~bingo_sdhdf.application.libraries.LibraryResolver` and fill
        the ``configuration/controller_configuration`` row."""
        resolved = LibraryResolver(python=python, c=c, config=config).resolve()
        self.set_row(
            "configuration/controller_configuration",
            {
                "OTHER_PYTHON_LIBRARIES": resolved.python_text,
                "OTHER_C_LIBRARIES": resolved.c_text,
            },
        )

    def write(self, path: str | Path, *, writer: StorageWriterPort) -> None:
        """Materialize data arrays and persist the document via ``writer``."""
        self._materialize_arrays()
        writer.write(self._document, path)

    def mark_resizable(self, paths: Sequence[str]) -> None:
        """Mark datasets as append-only, resizable along axis 0.

        A resizable dataset is created **empty** with ``maxshape`` and chunked
        storage, so a growing waterfall -- or a provenance table that starts
        empty -- is appended to in place instead of being rewritten whole on
        every dump (see :mod:`bingo_sdhdf.application.streaming`). Call this
        **before** :meth:`write`.
        """
        for path in paths:
            node = self._document.find(path)
            if isinstance(node, DatasetNode):
                node.resizable = True

    def size_data_arrays(
        self,
        *,
        integrations: int = 1,
        polarisations: int,
        channels: int,
        bins: int,
    ) -> None:
        """Size the data arrays from the observation's own counts.

        :meth:`_materialize_arrays` falls back to the **schema's** defaults
        (its ``band_parameters`` rows). A real observation declares its counts
        in the metadata, and a resizable dataset's tail shape has to match the
        rows that will be appended to it -- so the caller passes the declared
        numbers here. Call **before** :meth:`write` (non-empty shapes are not
        overwritten).
        """
        params = {
            "integrations": max(integrations, 1),
            "polarisations": max(polarisations, 1),
            "channels": max(channels, 1),
            "bins": max(bins, 1),
        }
        for group in _walk_groups(self._document.root):
            for dataset in group.datasets.values():
                if dataset.sdhdf_class in _DATA_ARRAY_CLASSES:
                    dataset.shape = _default_array_shape(dataset.sdhdf_class, params)

    def _set_table_data(self, node: DatasetNode, rows: Sequence[Mapping[str, object]]) -> None:
        if node.fields is None:
            raise ValueError(f"{node.name!r} is not a table dataset")
        array = fill_rows(node.fields, rows)
        node.data = array
        node.shape = tuple(array.shape)

    def _materialize_arrays(self) -> None:
        params = _band_shape_params(self._schema)
        for group in _walk_groups(self._document.root):
            for dataset in group.datasets.values():
                if dataset.sdhdf_class not in _DATA_ARRAY_CLASSES:
                    continue
                if dataset.dtype is None:
                    dataset.dtype = _DEFAULT_ARRAY_DTYPE
                if not dataset.shape:
                    dataset.shape = _default_array_shape(dataset.sdhdf_class, params)
