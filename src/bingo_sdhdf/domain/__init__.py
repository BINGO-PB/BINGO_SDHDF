"""src/bingo_sdhdf/domain/__init__.py

Domain layer: SDHDF v4.0 structural schema meta-model (Pydantic) and the
in-memory content-tree data model (dataclasses).

No imports from :mod:`bingo_sdhdf.adapters` are allowed here — see
CONTRIBUTING.md.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf.domain.data_model import (
    DatasetNode,
    GroupNode,
    LazyDataset,
    SdhdfDocument,
    TripletAttribute,
)
from bingo_sdhdf.domain.schema_model import (
    AttributeSchema,
    DatasetSchema,
    FieldSchema,
    GroupSchema,
    SdhdfSchema,
)

__all__ = [
    "AttributeSchema",
    "DatasetNode",
    "DatasetSchema",
    "FieldSchema",
    "GroupNode",
    "GroupSchema",
    "LazyDataset",
    "SdhdfDocument",
    "SdhdfSchema",
    "TripletAttribute",
]
