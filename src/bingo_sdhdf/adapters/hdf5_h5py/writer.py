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
# The class of the per-integration time scale (BINGO extension, ADR-0011): the
# ``TIME`` dimension of a waterfall, in seconds since the file's ``UTC_START``.
_TIMESTAMP_CLASS = "sdhdf_timestamp"
# The class whose datasets attach a frequency scale (the waterfall payload).
_WATERFALL_CLASS = "sdhdf_waterfall"
# (dataset name, class, dimension label) of the scales a waterfall attaches.
_WATERFALL_SCALES = (
    ("frequency", _FREQUENCY_CLASS, "frequency"),
    ("time", _TIMESTAMP_CLASS, "time"),
)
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


def _layout_kwargs(node: DatasetNode) -> dict[str, object]:
    """h5py ``create_dataset`` kwargs for the schema-declared on-disk layout.

    ``maxshape`` is what makes a dataset *appendable*: the reference template
    declares the waterfall arrays resizable with one integration per chunk, so
    honouring the schema here is what keeps a file writable in chunks instead
    of forcing a full rewrite (ADR-0011).
    """
    layout = node.layout
    if layout is None:
        return {}
    kwargs: dict[str, object] = {}
    if layout.maxshape is not None:
        kwargs["maxshape"] = layout.maxshape
    if layout.chunks is not None:
        kwargs["chunks"] = layout.chunks
    return kwargs


def _write_dataset(h5group: h5py.Group, name: str, node: DatasetNode) -> None:
    kwargs = _compression_kwargs(node)
    kwargs.update(_layout_kwargs(node))
    if node.fields is not None:
        table_dtype = _build_table_dtype(node.fields)
        data = _materialize(node.data)
        if data is None:
            # an unfilled table (e.g. history before the first append) is
            # written with zero rows, not a spurious placeholder row
            data = np.zeros(node.shape or (0,), dtype=table_dtype)
        ds = h5group.create_dataset(name, data=data, **kwargs)
    else:
        array_dtype: np.dtype | None = np.dtype(node.dtype) if node.dtype else None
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


def _wire_dimension_scales(h5group: h5py.Group, node: GroupNode) -> None:
    # Pass 1: dimension labels on every dataset, and make the scales.
    for name, ds_node in node.datasets.items():
        ds = h5group[name]
        _set_dimension_labels(ds, ds_node.dimension_labels)
        if ds_node.sdhdf_class in (_FREQUENCY_CLASS, _TIMESTAMP_CLASS):
            ds.make_scale()
            if "NAME" in ds.attrs:
                del ds.attrs["NAME"]
    # Pass 2: attach the declared sibling scales to waterfall payloads.
    for name, ds_node in node.datasets.items():
        if ds_node.sdhdf_class != _WATERFALL_CLASS:
            continue
        for scale_name, scale_class, label in _WATERFALL_SCALES:
            scale = node.datasets.get(scale_name)
            if scale is None or scale.sdhdf_class != scale_class:
                continue
            index = _label_index(ds_node.dimension_labels, label)
            if index is not None:
                h5group[name].dims[index].attach_scale(h5group[scale_name])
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
