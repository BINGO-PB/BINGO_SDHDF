"""src/bingo_sdhdf/ports/schema_repository.py

Port for loading the SDHDF structural schema.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from typing import Protocol

from bingo_sdhdf.domain.schema_model import SdhdfSchema


class SchemaRepositoryPort(Protocol):
    """Provides :class:`~bingo_sdhdf.domain.schema_model.SdhdfSchema`
    instances by version string."""

    def get(self, version: str) -> SdhdfSchema:
        """Return the schema for ``version`` (e.g. ``"4.0"``).

        Raises:
            KeyError: if no schema is registered for ``version``.
        """
        ...

    def available_versions(self) -> tuple[str, ...]:
        """Return all versions this repository can provide."""
        ...
