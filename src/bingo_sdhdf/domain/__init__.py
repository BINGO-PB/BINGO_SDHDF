"""src/bingo_sdhdf/domain/__init__.py

Domain layer: SDHDF v4.0 structural schema meta-model (Pydantic).

No imports from :mod:`bingo_sdhdf.adapters` are allowed here — see
CONTRIBUTING.md.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf.domain.schema_model import (
    DatasetSchema,
    FieldSchema,
    GroupSchema,
    SdhdfSchema,
)

__all__ = [
    "DatasetSchema",
    "FieldSchema",
    "GroupSchema",
    "SdhdfSchema",
]
