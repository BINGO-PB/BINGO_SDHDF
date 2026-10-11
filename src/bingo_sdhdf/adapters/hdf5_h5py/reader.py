"""src/bingo_sdhdf/adapters/hdf5_h5py/reader.py

h5py-backed :class:`~bingo_sdhdf.ports.storage.StorageReaderPort`.

Reads an SDHDF file into a domain :class:`SdhdfDocument`. Structure and
metadata (attribute triplets, dimension labels, table field contracts) are
loaded eagerly; dataset payloads are exposed as
:class:`~bingo_sdhdf.domain.data_model.LazyDataset` handles when ``lazy=True``
so large waterfalls are not materialized unless requested. In lazy mode the
backing HDF5 file stays open while the returned document (and its lazy
handles) are alive.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import h5py
import numpy as np

from bingo_sdhdf.domain.data_model import (
    DatasetNode,
    GroupNode,
    LazyDataset,
    SdhdfDocument,
    TripletAttribute,
)
from bingo_sdhdf.domain.schema_model import DatasetLayout, FieldSchema

# SDHDF attributes that are not ``(description, unit, default)`` triplets:
# HDF5-managed reference/dimension metadata plus the class/description pairs
# promoted to top-level node fields.
_NON_TRIPLET_ATTRS = frozenset(
    {
        "SDHDF_CLASS",
        "SDHDF_DESCRIPTION",
        "DIMENSION_LABELS",
        "DIMENSION_LIST",
        "REFERENCE_LIST",
        "CLASS",
        "NAME",
    }
)


def _decode(value: object) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _norm(text: str) -> str | None:
    """Normalize the literal string ``"None"`` (SDHDF's no-value marker) to
    ``None``."""
    return None if text == "None" else text


def _read_triplets(obj: h5py.Group | h5py.Dataset) -> dict[str, TripletAttribute]:
    """Read every ``(description, unit, default)`` triplet attribute."""
    attributes: dict[str, TripletAttribute] = {}
    for name, value in obj.attrs.items():
        if name in _NON_TRIPLET_ATTRS:
            continue
        dtype = getattr(value, "dtype", None)
        if dtype is None or not getattr(dtype, "names", None):
            continue
        record = value[0]
        attributes[name] = TripletAttribute(
            name=name,
            description=_decode(record["description"]),
            unit=_norm(_decode(record["unit"])),
            value=_norm(_decode(record["default"])),
        )
    return attributes


class Hdf5Reader:
    """Reads SDHDF v4.0 files backed by h5py."""

    def read(self, path: str | Path, *, lazy: bool = True) -> SdhdfDocument:
        path = Path(path)
        f = h5py.File(path, "r")
        try:
            version = _read_header_version(f, path)
            root = _read_group(f, "/", f, lazy)
        except Exception:
            f.close()
            raise
        if not lazy:
            f.close()
        return SdhdfDocument(version=version, root=root)


def _read_header_version(f: h5py.File, path: Path) -> str:
    try:
        header = f["metadata/primary_header"]
        value = header.attrs["HEADER_DEFINITION_VERSION"][0][2]
    except (KeyError, IndexError) as exc:
        raise ValueError(
            f"{path}: not an SDHDF file (missing metadata/primary_header/HEADER_DEFINITION_VERSION)"
        ) from exc
    return _decode(value)


def _read_group(group: h5py.Group, name: str, file: h5py.File, lazy: bool) -> GroupNode:
    sdhdf_class = _decode(group.attrs["SDHDF_CLASS"][0][2])
    description = _decode(group.attrs["SDHDF_DESCRIPTION"][0][2])
    node = GroupNode(
        name=name,
        sdhdf_class=sdhdf_class,
        description=description,
        attributes=_read_triplets(group),
    )
    for child_name, obj in group.items():
        if isinstance(obj, h5py.Group):
            node.groups[child_name] = _read_group(obj, child_name, file, lazy)
        else:
            node.datasets[child_name] = _read_dataset(obj, child_name, file, lazy)
    return node


def _read_dataset(ds: h5py.Dataset, name: str, file: h5py.File, lazy: bool) -> DatasetNode:
    sdhdf_class = _decode(ds.attrs["SDHDF_CLASS"][0][2])
    description = _decode(ds.attrs["SDHDF_DESCRIPTION"][0][2])
    attributes = _read_triplets(ds)

    unit: str | None = None
    unit_attr = ds.attrs.get("UNIT")
    if unit_attr is not None:
        unit = _norm(_decode(unit_attr[0][2]))

    labels = ds.attrs.get("DIMENSION_LABELS")
    dimension_labels = tuple(_decode(v) for v in labels) if labels is not None else ()

    data: LazyDataset | np.ndarray = _make_lazy(file, ds.name) if lazy else file[ds.name][:]

    # Preserve the HDF5 filter so a read-modify-write keeps the compression.
    compression = ds.compression if isinstance(ds.compression, str) else None
    compression_opts = ds.compression_opts if isinstance(ds.compression_opts, int) else None
    # Preserve the layout too: a chunked, resizable waterfall must stay
    # appendable after a read-modify-write (otherwise round-tripping a file
    # silently freezes its shape, which is how real files ended up contiguous).
    layout = _read_layout(ds)

    if ds.dtype.names:
        fields = tuple(_read_field(field_name, ds) for field_name in ds.dtype.names)
        return DatasetNode(
            name=name,
            sdhdf_class=sdhdf_class,
            description=description,
            unit=unit,
            dimension_labels=dimension_labels,
            dtype=None,
            shape=tuple(ds.shape),
            compression=compression,
            compression_opts=compression_opts,
            layout=layout,
            attributes=attributes,
            fields=fields,
            data=data,
        )
    return DatasetNode(
        name=name,
        sdhdf_class=sdhdf_class,
        description=description,
        unit=unit,
        dimension_labels=dimension_labels,
        dtype=_dtype_name(ds.dtype),
        shape=tuple(ds.shape),
        compression=compression,
        compression_opts=compression_opts,
        layout=layout,
        attributes=attributes,
        fields=None,
        data=data,
    )


def _read_layout(ds: h5py.Dataset) -> DatasetLayout | None:
    """Return the dataset's layout, or ``None`` when it is contiguous."""
    if ds.chunks is None or ds.maxshape is None:
        return None
    return DatasetLayout(
        maxshape=tuple(None if size is None else int(size) for size in ds.maxshape),
        chunks=tuple(int(size) for size in ds.chunks),
    )


def _read_field(field_name: str, ds: h5py.Dataset) -> FieldSchema:
    attr = ds.attrs.get(field_name)
    if attr is None:
        return FieldSchema(name=field_name, dtype=str(ds.dtype[field_name]))
    record = attr[0]
    return FieldSchema(
        name=field_name,
        dtype=str(ds.dtype[field_name]),
        description=_decode(record["description"]),
        unit=_norm(_decode(record["unit"])),
        default=_norm(_decode(record["default"])),
    )


def _dtype_name(dtype: np.dtype) -> str:
    """Human-readable dtype string (e.g. ``"float32"``)."""
    name = getattr(dtype, "name", None)
    if isinstance(name, str) and name != "void":
        return name
    return str(dtype)


def _make_lazy(file: h5py.File, name: str) -> LazyDataset:
    def loader() -> np.ndarray:
        # h5py is untyped (no stubs): cast the payload to a concrete ndarray.
        return cast(np.ndarray, file[name][:])

    return LazyDataset(loader)
