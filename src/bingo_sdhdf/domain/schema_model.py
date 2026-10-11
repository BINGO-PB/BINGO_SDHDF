"""src/bingo_sdhdf/domain/schema_model.py

Pydantic meta-model describing the SDHDF v4.0 structural schema.

These models describe *the shape of the format itself* (which groups exist,
which datasets/tables they contain, which fields a table has) — not an
in-memory representation of a particular observation's data. They are the
single source of truth consumed by:

- the schema validator (application layer, future Phase 3),
- the h5py read/write adapter (future Phase 2),
- any tooling that needs to introspect the SDHDF v4.0 contract.

Instances are produced by a :class:`~bingo_sdhdf.ports.schema_repository.SchemaRepositoryPort`
implementation (e.g. the JSON-file adapter), never constructed ad hoc from
hardcoded field lists — see CONTRIBUTING.md.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AttributeSchema(BaseModel):
    """The description/unit/default contract of a single SDHDF attribute.

    SDHDF v4.0 stores attributes as arrays of ``(description, unit, default)``
    triplets (see ``refs/sdhdf_template_v4.0.hdf``); this model captures the
    contract for one such attribute so a writer can emit an exact triplet
    without hardcoding attribute names in an adapter.
    """

    model_config = ConfigDict(frozen=True)

    description: str | None = None
    unit: str | None = None
    default: str | None = None


class FieldSchema(BaseModel):
    """A single column of an SDHDF table dataset (``sdhdf_table``).

    ``values`` carries the allowed values for enumerated fields (e.g. the
    BINGO backend ``MODEL`` or ``CONNECTION_TYPE``); ``None`` means the field
    is free-form. A future schema validator can use it to reject out-of-range
    values, and tooling can use it for completion/validation.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    dtype: str
    unit: str | None = None
    description: str | None = None
    default: str | None = None
    values: tuple[str, ...] | None = None


class DatasetLayout(BaseModel):
    """The HDF5 on-disk layout of a dataset.

    Declared in the JSON schema (single source of truth) because it is part of
    the format, not a writer preference: the reference template
    (``refs/sdhdf_template_v4.0.hdf``) gives the waterfall arrays
    ``maxshape=(None, ...)`` with one integration per chunk, i.e. the format is
    *built* for incremental writes. ``maxshape`` is what makes a dataset
    appendable; ``chunks`` is the granularity of that append.
    """

    model_config = ConfigDict(frozen=True)

    #: Per-axis maximum sizes (``None`` = unlimited, i.e. resizable).
    maxshape: tuple[int | None, ...] | None = None
    #: Chunk sizes for the chunked storage layout; ``None`` = contiguous.
    chunks: tuple[int, ...] | None = None

    @property
    def resizable(self) -> bool:
        """True when at least one axis can grow (so appends are possible)."""
        return self.maxshape is not None and any(size is None for size in self.maxshape)


class DatasetSchema(BaseModel):
    """A leaf HDF5 dataset: either a table (has ``fields``) or a data array
    (``sdhdf_waterfall`` / ``sdhdf_frequency`` / ``sdhdf_timestamp`` /
    ``sdhdf_flags`` / ``sdhdf_weights``)."""

    model_config = ConfigDict(frozen=True)

    kind: str = Field(default="dataset", frozen=True)
    sdhdf_class: str
    description: str | None = None
    unit: str | None = None
    #: numpy dtype of a data array (tables carry their dtype in ``fields``).
    dtype: str | None = None
    dimension_labels: tuple[str, ...] = ()
    attributes: dict[str, AttributeSchema] = Field(default_factory=dict)
    fields: tuple[FieldSchema, ...] | None = None
    #: On-disk layout (resizable? chunked?); ``None`` means "whatever h5py
    #: infers", which for an array written in one go is contiguous.
    layout: DatasetLayout | None = None
    # HDF5 dataset filters, declared in the JSON schema (single source of
    # truth) or applied per-write: "gzip" (with ``compression_opts`` as the
    # level) or "bitshuffle" (via the optional ``hdf5plugin`` filter).
    compression: str | None = None
    compression_opts: int | None = None

    @property
    def is_table(self) -> bool:
        return self.fields is not None

    def field(self, name: str) -> FieldSchema:
        """Look up a column by name. Raises ``KeyError`` if absent."""
        if self.fields is not None:
            for f in self.fields:
                if f.name == name:
                    return f
        raise KeyError(f"{self.description or 'dataset'!r} has no field {name!r}")


class GroupSchema(BaseModel):
    """An HDF5 group node (e.g. ``beam``, ``band``, ``metadata``,
    ``configuration``, ``astronomy_data``)."""

    model_config = ConfigDict(frozen=True)

    kind: str = Field(default="group", frozen=True)
    sdhdf_class: str
    description: str | None = None
    repeatable: bool = False
    name_pattern: str | None = None
    attributes: dict[str, AttributeSchema] = Field(default_factory=dict)
    groups: dict[str, GroupSchema] = Field(default_factory=dict)
    datasets: dict[str, DatasetSchema] = Field(default_factory=dict)

    def group(self, key: str) -> GroupSchema:
        return self.groups[key]

    def dataset(self, key: str) -> DatasetSchema:
        return self.datasets[key]


class SdhdfSchema(BaseModel):
    """Top-level structural schema for one SDHDF header-definition version."""

    model_config = ConfigDict(frozen=True)

    version: str
    header_definition: str
    file_format: str
    file_format_version: str
    root: GroupSchema
