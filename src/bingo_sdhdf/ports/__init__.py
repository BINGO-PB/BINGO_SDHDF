"""src/bingo_sdhdf/ports/__init__.py

Ports: abstract interfaces the application layer depends on.

Adapters (in :mod:`bingo_sdhdf.adapters`) implement these protocols; the
application layer and domain layer never import a concrete adapter directly.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf.ports.history import HistoryRecorderPort
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageReaderPort, StorageWriterPort

__all__ = [
    "HistoryRecorderPort",
    "SchemaRepositoryPort",
    "StorageReaderPort",
    "StorageWriterPort",
]
