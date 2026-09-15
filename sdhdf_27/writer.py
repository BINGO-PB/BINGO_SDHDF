# -*- coding: utf-8 -*-
"""sdhdf_27.writer

Writes a dict tree (as produced by ``sdhdf_27.reader``) to an SDHDF file.

Frozen, minimal scope (Python 2.7 + 3.x compatible). Reproduces the shared
SDHDF v4.0 conventions: ``(description, unit, value)`` triplet attributes and
compound table dtypes. Dimension scales (``make_scale`` / ``attach_scale``)
and per-field attribute contracts are out of scope for this legacy line.
"""

from __future__ import absolute_import, print_function

import h5py
import numpy as np

from sdhdf_27._util import encode


def write_sdhdf(tree, path):
    """Write ``tree`` (a dict tree) as an SDHDF file at ``path``."""
    with h5py.File(path, "w") as f:
        _write_group(f, tree["root"])


def _write_group(h5group, node):
    _write_attributes(h5group, node)
    for name, child in sorted(node.get("groups", {}).items()):
        _write_group(h5group.create_group(name), child)
    for name, dataset in sorted(node.get("datasets", {}).items()):
        _write_dataset(h5group, name, dataset)


def _write_dataset(h5group, name, node):
    if "fields" in node:
        dataset = _write_table(h5group, name, node)
    else:
        dataset = _write_array(h5group, name, node)
    _write_attributes(dataset, node)


def _write_table(h5group, name, node):
    fields = node["fields"]
    dtype = np.dtype([(fname, np.dtype(ftype)) for (fname, ftype) in fields])
    rows = node.get("rows") or []
    data = np.zeros(max(len(rows), 1), dtype=dtype)
    for index, row in enumerate(rows):
        for fname in dtype.names:
            data[index][fname] = _coerce(row.get(fname), dtype[fname])
    return h5group.create_dataset(name, data=data)


def _write_array(h5group, name, node):
    data = node.get("data")
    if data is not None:
        dataset = h5group.create_dataset(name, data=data)
    else:
        dtype = np.dtype(node.get("dtype", "float32"))
        shape = node.get("shape") or (1,)
        dataset = h5group.create_dataset(name, shape=shape, dtype=dtype)
    labels = node.get("dimension_labels") or []
    if labels:
        labels_data = np.asarray(labels, dtype=object)
        try:
            dataset.attrs["DIMENSION_LABELS"] = labels_data
        except TypeError:
            # h5py < 3 refuses object arrays as attributes ("Object dtype
            # dtype('O') has no native HDF5 equivalent"), which is what the
            # Python 2.7 environment gets (h5py 2.10 is the last cp27 wheel).
            # A variable-length string attribute is the very type h5py 3
            # builds from an object array, so readers see no difference.
            dataset.attrs.create(
                "DIMENSION_LABELS", labels_data, dtype=h5py.special_dtype(vlen=str)
            )
    return dataset


def _write_attributes(h5obj, node):
    _write_triplet(h5obj, "SDHDF_CLASS", "SDHDF class name", "None", node.get("sdhdf_class"))
    _write_triplet(
        h5obj, "SDHDF_DESCRIPTION", "SDHDF object description", "None", node.get("description")
    )
    for name, attr in sorted(node.get("attributes", {}).items()):
        _write_triplet(h5obj, name, attr.get("description"), attr.get("unit"), attr.get("value"))


def _write_triplet(h5obj, name, description, unit, value):
    desc = encode(description) if description is not None else b"None"
    uni = encode(unit) if unit is not None else b"None"
    val = encode(value) if value is not None else b"None"
    dtype = np.dtype(
        [
            ("description", "S%d" % len(desc)),
            ("unit", "S%d" % len(uni)),
            ("default", "S%d" % len(val)),
        ]
    )
    h5obj.attrs[name] = np.array([(desc, uni, val)], dtype=dtype)


def _coerce(value, dtype):
    if np.issubdtype(dtype, np.bytes_):
        if value is None:
            return b"None"
        return encode(value)
    if value is None:
        return 0
    return value
