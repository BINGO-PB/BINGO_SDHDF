"""src/bingo_sdhdf/domain/data_model.py

In-memory representation of an SDHDF file's content tree.

Where the schema meta-model (:mod:`bingo_sdhdf.domain.schema_model`) describes
*the shape of the format* (which groups/datasets/fields exist and their
attribute contract), this module holds *actual observation content*: a tree of
typed nodes with concrete attribute values and (lazily loadable) dataset
payloads. These are plain dataclasses rather than frozen Pydantic models
because they represent mutable observation state, not an immutable contract.

Dataset payloads are typed as ``numpy.ndarray | LazyDataset | None`` — the
``LazyDataset`` handle defers materialization of large waterfalls until
requested (see AGENTS.md §3 for the I/O-boundary rationale for numpy types in
the domain).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import numpy as np

from bingo_sdhdf.domain.schema_model import (
    AttributeSchema,
    DatasetSchema,
    FieldSchema,
    GroupSchema,
    SdhdfSchema,
)

__all__ = [
    "DatasetNode",
    "GroupNode",
    "LazyDataset",
    "SdhdfDocument",
    "TripletAttribute",
    "build_document",
]


@dataclass
class TripletAttribute:
    """One SDHDF attribute, stored as a ``(description, unit, value)`` triplet.

    ``value`` holds the SDHDF triplet's third field (the default/value slot,
    e.g. the unit string for the ``UNIT`` attribute).
    """

    name: str
    description: str | None = None
    unit: str | None = None
    value: str | None = None


class LazyDataset:
    """Delayed handle to a dataset payload.

    The payload (a ``numpy`` array) is materialized once, on the first
    :meth:`load` call, via the loader closure supplied by a storage adapter —
    keeping large waterfalls out of memory until they are actually requested.
    """

    def __init__(self, loader: Callable[[], np.ndarray]) -> None:
        self._loader = loader
        self._cache: np.ndarray | None = None

    def load(self) -> np.ndarray:
        """Materialize (once) and return the dataset payload."""
        if self._cache is None:
            self._cache = self._loader()
        return self._cache


@dataclass
class DatasetNode:
    """A leaf dataset: a table (has ``fields``) or a data array."""

    name: str
    sdhdf_class: str
    description: str | None = None
    unit: str | None = None
    dimension_labels: tuple[str, ...] = ()
    dtype: str | None = None
    shape: tuple[int, ...] = ()
    compression: str | None = None
    compression_opts: int | None = None
    attributes: dict[str, TripletAttribute] = field(default_factory=dict)
    fields: tuple[FieldSchema, ...] | None = None
    data: np.ndarray | LazyDataset | None = None
    #: When true the dataset is created **resizable** along axis 0 with chunked
    #: storage, so a growing waterfall can be appended to in place instead of
    #: rewriting the whole file on every flush
    #: (:mod:`bingo_sdhdf.application.streaming`). A non-resizable dataset is
    #: written once, whole.
    resizable: bool = False
    #: Explicit HDF5 chunk shape for a resizable dataset. ``None`` means "one
    #: row per chunk" (the row is the append unit, so a chunk never spans an
    #: append boundary).
    chunk_shape: tuple[int, ...] | None = None


@dataclass
class GroupNode:
    """A group node in the SDHDF content tree."""

    name: str
    sdhdf_class: str
    description: str | None = None
    attributes: dict[str, TripletAttribute] = field(default_factory=dict)
    groups: dict[str, GroupNode] = field(default_factory=dict)
    datasets: dict[str, DatasetNode] = field(default_factory=dict)

    def group(self, key: str) -> GroupNode:
        """Look up a child group by key. Raises ``KeyError`` if absent."""
        return self.groups[key]

    def dataset(self, key: str) -> DatasetNode:
        """Look up a child dataset by key. Raises ``KeyError`` if absent."""
        return self.datasets[key]


@dataclass
class SdhdfDocument:
    """An in-memory SDHDF file: a root group plus its header-definition
    version."""

    version: str
    root: GroupNode

    def find(self, path: str) -> GroupNode | DatasetNode:
        """Look up a node by ``/``-separated path relative to the root.

        Raises:
            KeyError: if any path component is missing.
        """
        node: GroupNode | DatasetNode = self.root
        for part in path.strip("/").split("/"):
            if not part:
                continue
            if isinstance(node, GroupNode):
                if part in node.groups:
                    node = node.groups[part]
                elif part in node.datasets:
                    node = node.datasets[part]
                else:
                    raise KeyError(f"no child {part!r} under {node.name!r}")
            else:
                raise KeyError(f"{part!r} reached a leaf dataset, not a group")
        return node


def build_document(schema: SdhdfSchema, *, beams: int = 1, bands: int = 1) -> SdhdfDocument:
    """Build an empty content tree from a structural schema.

    Repeatable groups (``beam``, ``band``) are instantiated ``beams`` /
    ``bands`` times with instance names (``beam_0``, ``band_0``, ...);
    attribute triplets carry the schema defaults; table fields are copied from
    the schema contract; dataset payloads are left empty (``data=None``) for
    the caller/builder to fill.
    """
    counts = {"beam": beams, "band": bands}
    root = _build_group(schema.root, "/", counts)
    return SdhdfDocument(version=schema.version, root=root)


def _build_group(schema_group: GroupSchema, name: str, counts: Mapping[str, int]) -> GroupNode:
    node = GroupNode(
        name=name,
        sdhdf_class=schema_group.sdhdf_class,
        description=schema_group.description,
        attributes=_build_attributes(schema_group.attributes),
    )
    for key, child in schema_group.groups.items():
        for index in range(counts.get(key, 1)):
            child_name = f"{key}_{index}" if child.repeatable else key
            node.groups[child_name] = _build_group(child, child_name, counts)
    for key, dataset in schema_group.datasets.items():
        node.datasets[key] = _build_dataset(dataset, key)
    return node


def _build_dataset(schema_dataset: DatasetSchema, name: str) -> DatasetNode:
    attributes = _build_attributes(schema_dataset.attributes)
    unit = schema_dataset.unit
    if unit is None and "UNIT" in attributes:
        unit = attributes["UNIT"].value
    return DatasetNode(
        name=name,
        sdhdf_class=schema_dataset.sdhdf_class,
        description=schema_dataset.description,
        unit=unit,
        dimension_labels=schema_dataset.dimension_labels,
        dtype=None,
        shape=(),
        compression=schema_dataset.compression,
        compression_opts=schema_dataset.compression_opts,
        attributes=attributes,
        fields=schema_dataset.fields,
        data=None,
    )


def _build_attributes(
    schema_attributes: Mapping[str, AttributeSchema],
) -> dict[str, TripletAttribute]:
    return {
        name: TripletAttribute(
            name=name,
            description=attr.description,
            unit=attr.unit,
            value=attr.default,
        )
        for name, attr in schema_attributes.items()
    }
