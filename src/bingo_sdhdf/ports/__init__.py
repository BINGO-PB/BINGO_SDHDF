"""Ports: abstract interfaces the application layer depends on.

Adapters (in :mod:`bingo_sdhdf.adapters`) implement these protocols; the
application layer and domain layer never import a concrete adapter directly.
"""

from __future__ import annotations

from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort

__all__ = ["SchemaRepositoryPort"]
