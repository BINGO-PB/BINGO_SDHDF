"""tools/generate_v4_schema.py

One-off script: build ``schemas/sdhdf_v4.0.json`` from the canonical
reference template (``refs/sdhdf_template_v4.0.hdf``).

The template is the source of truth for *structure and layout*: besides the
groups/datasets/fields contract, each dataset records its ``dtype`` and its
on-disk ``layout`` (``maxshape``/``chunks``) — the waterfall arrays are
declared resizable with one integration per chunk, so the schema has to carry
that or the writer cannot reproduce it (see docs/adr/0011).

Not part of the installed package. Re-run manually if the template is
updated:

    python tools/generate_v4_schema.py

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import h5py

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = REPO_ROOT / "refs" / "sdhdf_template_v4.0.hdf"
OUTPUT_PATH = REPO_ROOT / "schemas" / "sdhdf_v4.0.json"

# Group names that represent one instance of a repeatable family, mapped to
# (schema key, regex matching real instance names).
REPEATABLE_GROUPS = {
    "beam_0": ("beam", r"^beam_\d+$"),
    "band_0": ("band", r"^band_\d+$"),
}

# Triplet attributes promoted to top-level schema fields (not stored in the
# per-node ``attributes`` contract).
PROMOTED_ATTRS = frozenset({"SDHDF_CLASS", "SDHDF_DESCRIPTION"})
# HDF5-managed or structural attributes never written by hand.
MANAGED_ATTRS = frozenset({"DIMENSION_LABELS", "DIMENSION_LIST", "REFERENCE_LIST", "CLASS"})


def _decode(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _norm(text: str) -> str | None:
    """Normalize the literal string ``"None"`` (SDHDF's no-value marker) to
    ``None``."""
    return None if text == "None" else text


def _class_and_description(obj: h5py.Group | h5py.Dataset) -> tuple[str, str]:
    sdhdf_class = _decode(obj.attrs["SDHDF_CLASS"][0][2])
    description = _decode(obj.attrs["SDHDF_DESCRIPTION"][0][2])
    return sdhdf_class, description


def _build_attributes(
    obj: h5py.Group | h5py.Dataset, *, exclude: frozenset[str] = frozenset()
) -> dict[str, dict[str, str | None]]:
    """Capture the full ``(description, unit, default)`` attribute contract.

    Every triplet attribute on ``obj`` (see ``refs/sdhdf_template_v4.0.hdf``)
    is recorded keyed by its name, so a writer can emit exact triplets without
    hardcoding attribute names in an adapter. Promoted/managed attributes and
    table field names (``exclude``) are skipped.
    """
    attributes: dict[str, dict[str, str | None]] = {}
    for name, value in obj.attrs.items():
        if name in PROMOTED_ATTRS or name in MANAGED_ATTRS or name in exclude:
            continue
        if not (hasattr(value, "dtype") and value.dtype.names):
            continue
        record = value[0]
        attributes[name] = {
            "description": _decode(record["description"]),
            "unit": _norm(_decode(record["unit"])),
            "default": _norm(_decode(record["default"])),
        }
    return attributes


def _build_fields(ds: h5py.Dataset) -> list[dict[str, Any]]:
    fields = []
    for field_name in ds.dtype.names or ():
        entry: dict[str, Any] = {"name": field_name, "dtype": str(ds.dtype[field_name])}
        attr = ds.attrs.get(field_name)
        if attr is not None:
            record = attr[0]
            entry["description"] = _decode(record["description"])
            unit = _decode(record["unit"])
            entry["unit"] = None if unit == "None" else unit
            default = _decode(record["default"])
            entry["default"] = None if default == "None" else default
        fields.append(entry)
    return fields


def _build_layout(ds: h5py.Dataset) -> dict[str, Any] | None:
    """Capture the dataset's on-disk layout, when it is chunked.

    ``maxshape`` is what makes a dataset appendable, and the reference template
    declares the waterfall arrays with ``maxshape=(None, ...)`` and one
    integration per chunk — i.e. the format is *built* for incremental writes —
    so recording the layout here is what lets a writer reproduce it instead of
    writing every dataset contiguously.

    A **contiguous** dataset has no layout to record: its ``maxshape`` is just
    its current shape (the template ships one row per metadata table, which is
    an artefact of the template, not a contract that a file may never hold
    more rows). Returning ``None`` there keeps the schema honest.
    """
    if ds.chunks is None:
        return None
    return {
        "maxshape": [None if size is None else int(size) for size in ds.maxshape],
        "chunks": [int(size) for size in ds.chunks],
    }


def _build_dataset(ds: h5py.Dataset) -> dict[str, Any]:
    sdhdf_class, description = _class_and_description(ds)
    node: dict[str, Any] = {
        "kind": "dataset",
        "sdhdf_class": sdhdf_class,
        "description": description,
        "attributes": {},
    }
    layout = _build_layout(ds)
    if layout is not None:
        node["layout"] = layout
    if ds.dtype.names:
        fields = _build_fields(ds)
        node["fields"] = fields
        node["attributes"] = _build_attributes(ds, exclude=frozenset(f["name"] for f in fields))
    else:
        node["attributes"] = _build_attributes(ds)
        node["dtype"] = str(ds.dtype)
        unit = ds.attrs.get("UNIT")
        if unit is not None:
            node["unit"] = _decode(unit[0][2]) if hasattr(unit[0], "__getitem__") else _decode(unit)
        labels = ds.attrs.get("DIMENSION_LABELS")
        if labels is not None:
            node["dimension_labels"] = [_decode(v) for v in labels]
    return node


def _build_group(group: h5py.Group) -> dict[str, Any]:
    sdhdf_class, description = _class_and_description(group)
    node: dict[str, Any] = {
        "kind": "group",
        "sdhdf_class": sdhdf_class,
        "description": description,
        "attributes": _build_attributes(group),
        "groups": {},
        "datasets": {},
    }
    for name, obj in group.items():
        if isinstance(obj, h5py.Group):
            key, pattern = REPEATABLE_GROUPS.get(name, (name, None))
            child = _build_group(obj)
            if pattern:
                child["repeatable"] = True
                child["name_pattern"] = pattern
            node["groups"][key] = child
        else:
            node["datasets"][name] = _build_dataset(obj)
    return node


def main() -> None:
    with h5py.File(TEMPLATE_PATH, "r") as f:
        header = f["metadata/primary_header"]
        schema = {
            "version": _decode(header.attrs["HEADER_DEFINITION_VERSION"][0][2]),
            "header_definition": _decode(header.attrs["HEADER_DEFINITION"][0][2]),
            "file_format": _decode(header.attrs["FILE_FORMAT"][0][2]),
            "file_format_version": _decode(header.attrs["FILE_FORMAT_VERSION"][0][2]),
            "root": _build_group(f),
        }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
