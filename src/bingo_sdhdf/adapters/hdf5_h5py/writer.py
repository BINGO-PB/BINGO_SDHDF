"""src/bingo_sdhdf/adapters/hdf5_h5py/writer.py

h5py-backed :class:`~bingo_sdhdf.ports.storage.StorageWriterPort`.

Writes a domain :class:`SdhdfDocument` back to an SDHDF file, reproducing the
reference template's conventions (`refs/sdhdf_template_v4.0.hdf`):

- every object carries ``SDHDF_CLASS`` / ``SDHDF_DESCRIPTION`` and its other
  attributes as ``(description, unit, default)`` triplets;
- table datasets use compound HDF5 dtypes with per-field triplet attributes;
- ``DIMENSION_LABELS`` is emitted via h5py's dimension-label API (object
  dtype, matching the template) and dimension scales are wired with
  ``make_scale`` / ``attach_scale`` — the HDF5-managed ``DIMENSION_LIST`` /
  ``REFERENCE_LIST`` / ``CLASS`` attributes are created by h5py, never
  hand-written.

When the schema declares them, ``FILE_CREATED`` (UTC file creation time) and
``FILE_SIZE`` (bytes) are stamped on ``metadata/primary_header``, and data
arrays are written with the declared HDF5 filter (``gzip`` or ``bitshuffle``).
``parallel=True`` uses the HDF5 MPI driver when ``mpi4py`` + a parallel HDF5
build are available, otherwise it falls back to a serial write.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import os
import warnings
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np

from bingo_sdhdf.domain.data_model import (
    DatasetNode,
    GroupNode,
    LazyDataset,
    SdhdfDocument,
    TripletAttribute,
)
from bingo_sdhdf.domain.schema_model import FieldSchema

# The class whose datasets are dimension scales in SDHDF v4.0.
_FREQUENCY_CLASS = "sdhdf_frequency"
# The class whose datasets attach a frequency scale (the waterfall payload).
_WATERFALL_CLASS = "sdhdf_waterfall"
# Path (relative to root) of the primary-header table that may carry the
# auto-stamped FILE_CREATED / FILE_SIZE fields.
_PRIMARY_HEADER_PATH = "metadata/primary_header"
_UTC_FORMAT = "%Y-%m-%dT%H:%M:%S"


class Hdf5Writer:
    """Writes SDHDF v4.0 files backed by h5py."""

    def write(
        self,
        document: SdhdfDocument,
        path: str | Path,
        *,
        parallel: bool = False,
    ) -> None:
        """Write ``document`` to ``path``.

        ``parallel=True`` uses the HDF5 MPI driver when ``mpi4py`` and a
        parallel HDF5 build are available, otherwise it warns and falls back
        to a serial write. ``FILE_CREATED`` and ``FILE_SIZE`` are stamped on
        ``metadata/primary_header`` when the schema declares those fields.
        """
        self._stamp_creation_time(document)
        parallel_used = self._write_document(document, path, parallel=parallel)
        if not parallel_used or _am_root():
            self._stamp_file_size(document, path)

    def append_array(
        self,
        path: str | Path,
        dataset_path: str,
        values: np.ndarray,
        *,
        axis: int = 0,
    ) -> int:
        """Append ``values`` along ``axis`` of an existing resizable dataset.

        Returns the dataset's new length along ``axis``. The dataset has to be
        resizable (created with ``maxshape``; see
        :class:`~bingo_sdhdf.domain.data_model.DatasetNode`), which is what lets
        a growing waterfall be persisted **in place**: only the new rows are
        written, never the ones already on disk -- the whole point of the
        streaming path (:mod:`bingo_sdhdf.application.streaming`).
        """
        data = np.asarray(values)
        with h5py.File(path, "r+") as f:
            dataset = f[dataset_path]
            if not isinstance(dataset, h5py.Dataset):
                raise TypeError(f"{dataset_path!r} in {path} is not a dataset")
            if dataset.maxshape is None or dataset.maxshape[axis] is not None:
                raise ValueError(
                    f"{dataset_path!r} in {path} is not resizable along axis {axis}: "
                    "it was written whole and cannot be appended to"
                )
            start = int(dataset.shape[axis])
            dataset.resize(start + data.shape[axis], axis=axis)
            selection = [slice(None)] * dataset.ndim
            selection[axis] = slice(start, start + data.shape[axis])
            dataset[tuple(selection)] = data
            return int(dataset.shape[axis])

    def write_row(
        self,
        path: str | Path,
        dataset_path: str,
        values: Mapping[str, object],
        *,
        row: int = 0,
    ) -> bool:
        """Write ``values`` into one row of a table dataset **in place**.

        ``values`` maps field names to values; fields the table does not declare
        are ignored, so the schema stays the source of truth. Returns ``False``
        when the table or the row does not exist. This is how the closing facts
        (``UTC_END``, the integration count, the measured integration time) are
        stamped without rewriting the waterfall.
        """
        with h5py.File(path, "r+") as f:
            if dataset_path not in f:
                return False
            dataset = f[dataset_path]
            if not isinstance(dataset, h5py.Dataset) or dataset.shape[0] <= row:
                return False
            if dataset.dtype.names is None:
                return False
            record = dataset[row]
            for name, value in values.items():
                if name in dataset.dtype.names:
                    record[name] = _coerce_field(value, dataset.dtype[name])
            dataset[row] = record
            return True

    def append_row(
        self,
        path: str | Path,
        dataset_path: str,
        values: Mapping[str, object],
    ) -> int:
        """Append one row to a resizable table dataset; return the row count.

        Field values are coerced with the same rule as
        :func:`bingo_sdhdf.application.rows.coerce_value` (absent strings become
        the SDHDF ``"None"`` marker, absent numbers ``0``), so an append never
        has to know the table's dtype contract.
        """
        with h5py.File(path, "r+") as f:
            if dataset_path not in f:
                raise KeyError(f"{dataset_path!r} not in {path}")
            dataset = f[dataset_path]
            if not isinstance(dataset, h5py.Dataset) or dataset.dtype.names is None:
                raise TypeError(f"{dataset_path!r} in {path} is not a table dataset")
            if dataset.maxshape is None or dataset.maxshape[0] is not None:
                raise ValueError(
                    f"{dataset_path!r} in {path} is not resizable: it cannot be appended to"
                )
            start = int(dataset.shape[0])
            dataset.resize(start + 1, axis=0)
            record = dataset[start]
            for name, value in values.items():
                if name in dataset.dtype.names:
                    record[name] = _coerce_field(value, dataset.dtype[name])
            dataset[start] = record
            return int(dataset.shape[0])

    def overwrite_dataset(
        self,
        path: str | Path,
        dataset_path: str,
        values: np.ndarray,
    ) -> bool:
        """Overwrite a fixed-size dataset's payload **in place**.

        The counterpart of :meth:`append_array` for a dataset written once (the
        band's ``frequency`` axis): the values replace what is there, nothing is
        resized and nothing else in the file is touched.
        """
        data = np.asarray(values)
        with h5py.File(path, "r+") as f:
            if dataset_path not in f:
                return False
            dataset = f[dataset_path]
            if not isinstance(dataset, h5py.Dataset):
                return False
            if tuple(dataset.shape) != tuple(data.shape):
                raise ValueError(
                    f"{dataset_path!r} in {path} has shape {dataset.shape}, "
                    f"cannot be overwritten with {data.shape}"
                )
            dataset[...] = data
            return True

    def set_attribute_value(
        self, path: str | Path, dataset_path: str, name: str, value: str
    ) -> bool:
        """Set the value slot of a ``(description, unit, default)`` triplet.

        The triplet's ``default`` field is a fixed-width string, so a value
        wider than the one written at creation would be silently truncated:
        the field is widened here to fit ``value``. Returns ``False`` when the
        dataset or the attribute does not exist.
        """
        text = "" if value is None else str(value)
        with h5py.File(path, "r+") as f:
            if dataset_path not in f:
                return False
            dataset = f[dataset_path]
            if not isinstance(dataset, h5py.Dataset) or name not in dataset.attrs:
                return False
            original = dataset.attrs[name]
            record = original[0] if original.ndim else original
            dtype = np.dtype(
                [
                    ("description", record["description"].dtype),
                    ("unit", record["unit"].dtype),
                    ("default", f"S{max(len(text), 1)}"),
                ]
            )
            dataset.attrs[name] = np.array(
                [(record["description"], record["unit"], text.encode())], dtype=dtype
            )
            return True

    def _write_document(self, document: SdhdfDocument, path: str | Path, *, parallel: bool) -> bool:
        """Write the tree; return ``True`` when an MPI driver was used."""
        if parallel:
            try:
                from mpi4py import MPI
            except ImportError:
                warnings.warn(
                    "parallel write requires mpi4py + a parallel HDF5 build; "
                    "falling back to a serial write",
                    stacklevel=2,
                )
            else:
                with h5py.File(path, "w", driver="mpio", comm=MPI.COMM_WORLD) as f:
                    _write_group(f, document.root)
                    _wire_dimension_scales(f, document.root)
                return True
        with h5py.File(path, "w") as f:
            _write_group(f, document.root)
            _wire_dimension_scales(f, document.root)
        return False

    def _stamp_creation_time(self, document: SdhdfDocument) -> None:
        """Set ``FILE_CREATED`` to the current UTC time when unset."""
        node = _primary_header(document)
        if node is None or node.fields is None or not isinstance(node.data, np.ndarray):
            return
        if not any(field.name == "FILE_CREATED" for field in node.fields):
            return
        current = node.data["FILE_CREATED"][0]
        if current in (b"", b"None", b"0", None):
            now = datetime.now(timezone.utc).strftime(_UTC_FORMAT).encode()
            node.data["FILE_CREATED"][0] = now

    def _stamp_file_size(self, document: SdhdfDocument, path: str | Path) -> None:
        """Best-effort ``FILE_SIZE`` stamp after writing."""
        if not _am_root():
            return
        node = _primary_header(document)
        if node is None or node.fields is None:
            return
        if not any(field.name == "FILE_SIZE" for field in node.fields):
            return
        try:
            with h5py.File(path, "r+") as f:
                ds = f[_PRIMARY_HEADER_PATH]
                rows = ds[:]
                rows["FILE_SIZE"][0] = os.path.getsize(path)
                ds[:] = rows
        except (OSError, KeyError, ValueError):
            # best-effort: e.g. parallel files cannot be reopened serially
            pass


def _primary_header(document: SdhdfDocument) -> DatasetNode | None:
    try:
        node = document.find(_PRIMARY_HEADER_PATH)
    except KeyError:
        return None
    return node if isinstance(node, DatasetNode) else None


def _am_root() -> bool:
    """True outside MPI, or on MPI rank 0."""
    try:
        from mpi4py import MPI
    except ImportError:
        return True
    rank = int(MPI.COMM_WORLD.rank)
    return rank == 0


def _compression_kwargs(node: DatasetNode) -> dict[str, object]:
    """h5py ``create_dataset`` kwargs for the node's declared filter."""
    if node.compression is None:
        return {}
    if node.compression == "gzip":
        return {"compression": "gzip", "compression_opts": node.compression_opts or 4}
    if node.compression == "bitshuffle":
        try:
            import hdf5plugin
        except ImportError:
            warnings.warn(
                "bitshuffle requires hdf5plugin; writing uncompressed",
                stacklevel=2,
            )
            return {}
        bitshuffle_kwargs = hdf5plugin.Bitshuffle()
        return {str(key): value for key, value in bitshuffle_kwargs.items()}
    raise ValueError(f"unsupported compression {node.compression!r}")


def _materialize(data: np.ndarray | LazyDataset | None) -> np.ndarray | None:
    if isinstance(data, LazyDataset):
        return data.load()
    return data


def _write_group(h5group: h5py.Group, node: GroupNode) -> None:
    _write_attributes(h5group, node.sdhdf_class, node.description, node.attributes)
    for name, child in node.groups.items():
        _write_group(h5group.create_group(name), child)
    for name, ds_node in node.datasets.items():
        _write_dataset(h5group, name, ds_node)


def _write_dataset(h5group: h5py.Group, name: str, node: DatasetNode) -> None:
    kwargs = _compression_kwargs(node)
    if node.resizable:
        # a streaming dataset starts empty and grows along axis 0: HDF5 can
        # only resize *chunked* datasets, so the tail dimensions are fixed and
        # the chunk is one row (the append unit). Tables (``history``,
        # ``software_versions``) start empty too and are one-dimensional.
        if node.fields is not None:
            dtype = _build_table_dtype(node.fields)
        elif node.dtype:
            dtype = np.dtype(node.dtype)
        else:
            raise ValueError(f"{name!r}: resizable dataset has no dtype")
        tail = tuple(node.shape[1:]) if node.shape else ()
        chunks = node.chunk_shape or ((1, *tail) if tail else (64,))
        ds = h5group.create_dataset(
            name,
            shape=(0, *tail),
            maxshape=(None, *tail),
            dtype=dtype,
            chunks=chunks,
            **kwargs,
        )
    elif node.fields is not None:
        table_dtype = _build_table_dtype(node.fields)
        data = _materialize(node.data)
        if data is None:
            # an unfilled table (e.g. history before the first append) is
            # written with zero rows, not a spurious placeholder row
            data = np.zeros(node.shape or (0,), dtype=table_dtype)
        ds = h5group.create_dataset(name, data=data, **kwargs)
    else:
        array_dtype = np.dtype(node.dtype) if node.dtype else None
        data = _materialize(node.data)
        if data is not None:
            ds = h5group.create_dataset(name, data=data, **kwargs)
        else:
            if array_dtype is None:
                raise ValueError(f"{name!r}: dataset has no dtype and no data")
            ds = h5group.create_dataset(name, shape=node.shape, dtype=array_dtype, **kwargs)

    _write_attributes(ds, node.sdhdf_class, node.description, node.attributes)

    if "UNIT" not in node.attributes and node.unit is not None:
        _write_triplet(ds, "UNIT", "Data unit", None, node.unit)

    if node.fields is not None:
        _write_field_attributes(ds, node.fields)


def _write_field_attributes(ds: h5py.Dataset, fields: tuple[FieldSchema, ...]) -> None:
    """Write the per-field ``(description, unit, default)`` contract.

    Actual table values live in the dataset payload, not in these attributes;
    placeholder fields with no contract (e.g. the template's ``0`` column) are
    skipped, matching ``refs/sdhdf_template_v4.0.hdf``.
    """
    for field in fields:
        if field.description is None and field.unit is None and field.default is None:
            continue
        _write_triplet(ds, field.name, field.description, field.unit, field.default)


def _write_attributes(
    h5obj: h5py.Group | h5py.Dataset,
    sdhdf_class: str,
    description: str | None,
    attributes: dict[str, TripletAttribute],
) -> None:
    _write_triplet(h5obj, "SDHDF_CLASS", "SDHDF class name", "None", sdhdf_class)
    _write_triplet(h5obj, "SDHDF_DESCRIPTION", "SDHDF object description", "None", description)
    for name, attr in sorted(attributes.items()):
        _write_triplet(h5obj, name, attr.description, attr.unit, attr.value)


def _write_triplet(
    h5obj: h5py.Group | h5py.Dataset,
    name: str,
    description: str | None,
    unit: str | None,
    value: str | None,
) -> None:
    description_text = description if description is not None else "None"
    unit_text = unit if unit is not None else "None"
    value_text = value if value is not None else "None"
    dtype = np.dtype(
        [
            ("description", f"S{len(description_text)}"),
            ("unit", f"S{len(unit_text)}"),
            ("default", f"S{len(value_text)}"),
        ]
    )
    h5obj.attrs[name] = np.array([(description_text, unit_text, value_text)], dtype=dtype)


def _build_table_dtype(fields: tuple[FieldSchema, ...]) -> np.dtype:
    return np.dtype([(field.name, np.dtype(field.dtype)) for field in fields])


def _coerce_field(value: object, dtype: np.dtype) -> object:
    """Coerce a Python value into a numpy field dtype.

    Mirrors :func:`bingo_sdhdf.application.rows.coerce_value` (absent strings
    become the SDHDF ``"None"`` marker, absent numbers ``0``) so the append
    primitives here never have to know the table's dtype contract.
    """
    if np.issubdtype(dtype, np.bytes_):
        if value is None:
            return b"None"
        return value if isinstance(value, bytes) else str(value).encode()
    if value is None:
        return 0
    if isinstance(value, str):
        return float(value)
    return value


def _wire_dimension_scales(h5group: h5py.Group, node: GroupNode) -> None:
    # Pass 1: dimension labels on every dataset, and make frequency scales.
    for name, ds_node in node.datasets.items():
        ds = h5group[name]
        _set_dimension_labels(ds, ds_node.dimension_labels)
        if ds_node.sdhdf_class == _FREQUENCY_CLASS:
            ds.make_scale()
            if "NAME" in ds.attrs:
                del ds.attrs["NAME"]
    # Pass 2: attach the sibling frequency scale to waterfall payloads.
    for name, ds_node in node.datasets.items():
        if ds_node.sdhdf_class != _WATERFALL_CLASS:
            continue
        freq = node.datasets.get("frequency")
        if freq is None or freq.sdhdf_class != _FREQUENCY_CLASS:
            continue
        index = _label_index(ds_node.dimension_labels, "frequency")
        if index is not None:
            h5group[name].dims[index].attach_scale(h5group["frequency"])
    for name, child in node.groups.items():
        _wire_dimension_scales(h5group[name], child)


def _set_dimension_labels(ds: h5py.Dataset, labels: tuple[str, ...]) -> None:
    for index, label in enumerate(labels):
        ds.dims[index].label = label


def _label_index(labels: tuple[str, ...], target: str) -> int | None:
    for index, label in enumerate(labels):
        if label == target:
            return index
    return None
