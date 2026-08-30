# -*- coding: utf-8 -*-
"""sdhdf_27.reader

Reads an SDHDF file into a plain dict tree.

This is the frozen legacy line (Python 2.7 + 3.x compatible): it shares the
JSON schemas in ``schemas/`` with the modern ``bingo_sdhdf`` package, so both
lines stay interoperable at the file-format level. No type annotations, no
f-strings, no dataclasses — only constructs that run on Python 2.7 and 3.x.

The returned tree is a plain nested dict:

    {
      "version": "4.0",
      "root": {
        "name": "/", "sdhdf_class": "sdhdf_file", "description": "...",
        "attributes": {NAME: {"value", "unit", "description"}},
        "groups": {NAME: <group tree>},
        "datasets": {
          NAME: {"sdhdf_class", "description", "attributes",
                 "fields": [(name, dtype)], "rows": [ {field: value} ]}
            | {"sdhdf_class", "description", "attributes", "dtype",
               "dimension_labels": [...], "data": numpy array}
        }
      }
    }
"""

from __future__ import absolute_import, print_function

import h5py
import numpy as np

from sdhdf_27._util import decode

_PROMOTED = ("SDHDF_CLASS", "SDHDF_DESCRIPTION")


def read_sdhdf(path):
    """Read the SDHDF file at ``path`` into a dict tree."""
    with h5py.File(path, "r") as f:
        version = _header_version(f)
        root = _read_group(f, "/")
    return {"version": version, "root": root}


def _header_version(f):
    header = f["metadata/primary_header"]
    return decode(header.attrs["HEADER_DEFINITION_VERSION"][0][2])


def _read_group(group, name):
    node = {
        "name": name,
        "sdhdf_class": decode(group.attrs["SDHDF_CLASS"][0][2]),
        "description": decode(group.attrs["SDHDF_DESCRIPTION"][0][2]),
        "attributes": _read_attributes(group),
        "groups": {},
        "datasets": {},
    }
    for child_name, obj in group.items():
        if isinstance(obj, h5py.Group):
            node["groups"][child_name] = _read_group(obj, child_name)
        else:
            node["datasets"][child_name] = _read_dataset(obj, child_name)
    return node


def _read_dataset(ds, name):
    node = {
        "name": name,
        "sdhdf_class": decode(ds.attrs["SDHDF_CLASS"][0][2]),
        "description": decode(ds.attrs["SDHDF_DESCRIPTION"][0][2]),
        "attributes": _read_attributes(ds),
    }
    if ds.dtype.names:
        node["fields"] = [(field, str(ds.dtype[field])) for field in ds.dtype.names]
        node["rows"] = _read_rows(ds)
    else:
        node["dtype"] = ds.dtype.name
        node["dimension_labels"] = _read_dimension_labels(ds)
        node["data"] = ds[...]
    return node


def _read_attributes(obj):
    attributes = {}
    for name, value in obj.attrs.items():
        if name in _PROMOTED:
            continue
        dtype = getattr(value, "dtype", None)
        if dtype is None or not getattr(dtype, "names", None):
            continue
        if tuple(dtype.names) != ("description", "unit", "default"):
            # HDF5-managed metadata (e.g. REFERENCE_LIST) is not a triplet.
            continue
        record = value[0]
        attributes[name] = {
            "value": decode(record["default"]),
            "unit": decode(record["unit"]),
            "description": decode(record["description"]),
        }
    return attributes


def _read_rows(ds):
    rows = []
    for record in ds[...]:
        row = {}
        for name in ds.dtype.names:
            value = record[name]
            row[name] = decode(value) if isinstance(value, bytes) else value
        rows.append(row)
    return rows


def _read_dimension_labels(ds):
    labels = ds.attrs.get("DIMENSION_LABELS")
    if labels is None:
        return []
    return [decode(value) for value in labels]
