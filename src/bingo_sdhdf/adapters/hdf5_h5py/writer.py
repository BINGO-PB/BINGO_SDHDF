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

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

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


class Hdf5Writer:
    """Writes SDHDF v4.0 files backed by h5py."""

    def write(self, document: SdhdfDocument, path: str | Path) -> None:
        with h5py.File(path, "w") as f:
            _write_group(f, document.root)
            _wire_dimension_scales(f, document.root)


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
    if node.fields is not None:
        table_dtype = _build_table_dtype(node.fields)
        data = _materialize(node.data)
        if data is None:
            data = np.zeros(node.shape or (1,), dtype=table_dtype)
        ds = h5group.create_dataset(name, data=data)
    else:
        array_dtype: np.dtype | None = np.dtype(node.dtype) if node.dtype else None
        data = _materialize(node.data)
        if data is not None:
            ds = h5group.create_dataset(name, data=data)
        else:
            if array_dtype is None:
                raise ValueError(f"{name!r}: dataset has no dtype and no data")
            ds = h5group.create_dataset(name, shape=node.shape, dtype=array_dtype)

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
