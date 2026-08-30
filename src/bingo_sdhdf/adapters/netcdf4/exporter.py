"""src/bingo_sdhdf/adapters/netcdf4/exporter.py

netCDF4 export adapter: writes an SDHDF content tree
(:class:`~bingo_sdhdf.domain.data_model.SdhdfDocument`) to a NETCDF4 file.

This adapter is optional — ``netCDF4`` is imported lazily (project extra
``netcdf``). Mapping:

- groups -> nested netCDF4 groups;
- data arrays -> variables with one per-axis dimension each;
- tables -> a netCDF4 group per table holding a ``row`` dimension and one
  variable per column (netCDF4-python has no compound types; string columns
  become variable-length ``str`` variables);
- SDHDF ``(description, unit, value)`` triplets -> flat netCDF4 attributes
  (``NAME`` = value, plus ``NAME_unit`` / ``NAME_description`` when set);
  the ``"None"`` no-value marker is skipped.

The netCDF4 objects are untyped (no stubs), so the group/root/variable handles
are typed ``Any`` at this I/O boundary (see AGENTS.md §3).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from bingo_sdhdf.domain.data_model import DatasetNode, GroupNode, LazyDataset, SdhdfDocument

_NO_VALUE = ("None", "")

__all__ = ["NetcdfExporter"]


class NetcdfExporter:
    """Exports an SDHDF document to a NETCDF4 file."""

    def export(self, document: SdhdfDocument, path: str | Path) -> None:
        import netCDF4  # lazy import: netCDF4 is an optional dependency

        with netCDF4.Dataset(str(path), "w", format="NETCDF4") as root:
            _export_group(root, document.root)


def _export_group(nc_group: Any, node: GroupNode) -> None:
    _write_attributes(nc_group, node)
    for name in sorted(node.groups):
        child = nc_group.createGroup(name)
        _export_group(child, node.groups[name])
    for name in sorted(node.datasets):
        _export_dataset(nc_group, name, node.datasets[name])


def _export_dataset(nc_group: Any, name: str, node: DatasetNode) -> None:
    data = _materialize(node.data)
    if node.fields is not None:
        _export_table(nc_group, name, node, data)
    else:
        _export_array(nc_group, name, node, data)


def _export_table(nc_group: Any, name: str, node: DatasetNode, data: np.ndarray | None) -> None:
    group = nc_group.createGroup(name)
    _write_attributes(group, node)
    rows = data.shape[0] if data is not None else 1
    group.createDimension("row", rows)
    for field in node.fields or ():
        values = data[field.name] if data is not None else None
        _export_field(group, field.name, field.dtype, values)


def _export_field(group: Any, name: str, dtype: str, values: np.ndarray | None) -> None:
    numpy_dtype = np.dtype(dtype)
    if np.issubdtype(numpy_dtype, np.bytes_) or np.issubdtype(numpy_dtype, np.str_):
        variable = group.createVariable(name, str, ("row",))
        if values is not None:
            variable[:] = np.array([_to_str(value) for value in values], dtype=object)
    else:
        variable = group.createVariable(name, numpy_dtype.name, ("row",))
        if values is not None:
            variable[:] = values


def _export_array(nc_group: Any, name: str, node: DatasetNode, data: np.ndarray | None) -> None:
    shape = data.shape if data is not None else node.shape
    dimensions = tuple(f"{name}_d{index}" for index in range(len(shape)))
    for index, size in enumerate(shape):
        nc_group.createDimension(dimensions[index], size)
    dtype = node.dtype or (str(data.dtype) if data is not None else "float32")
    variable = nc_group.createVariable(name, dtype, dimensions)
    if data is not None:
        variable[:] = data
    _write_attributes(variable, node)


def _write_attributes(nc_obj: Any, node: GroupNode | DatasetNode) -> None:
    _set_attribute(nc_obj, "SDHDF_CLASS", node.sdhdf_class)
    _set_attribute(nc_obj, "SDHDF_DESCRIPTION", node.description)
    for name in sorted(node.attributes):
        attr = node.attributes[name]
        _set_attribute(nc_obj, name, attr.value)
        _set_attribute(nc_obj, f"{name}_unit", attr.unit)
        _set_attribute(nc_obj, f"{name}_description", attr.description)


def _set_attribute(nc_obj: Any, name: str, value: str | None) -> None:
    if value is None or value in _NO_VALUE:
        return
    nc_obj.setncattr(name, value)


def _materialize(data: np.ndarray | LazyDataset | None) -> np.ndarray | None:
    if isinstance(data, LazyDataset):
        return data.load()
    return data


def _to_str(value: object) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)
