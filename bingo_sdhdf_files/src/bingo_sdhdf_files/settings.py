"""bingo_sdhdf_files/src/bingo_sdhdf_files/settings.py

Environment-based configuration for BingoOperations.

Reads ``BINGO_OPERATIONS_*`` variables (database URL) once, so the rest of the
application stays free of ``os.getenv`` calls and is easy to test with
injected values. Authentication uses the OS (machine) user identity, so no
application username/password is configured here.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import os
from dataclasses import dataclass

# Default name of the observation-metadata template inside an observation
# settings folder (see ``refs/observation_metadata.json`` for the shape).
DEFAULT_METADATA_FILE = "observation_metadata.json"


@dataclass(frozen=True)
class Settings:
    """Resolved BingoOperations configuration."""

    database_url: str | None = None
    metadata_file: str = DEFAULT_METADATA_FILE

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from ``BINGO_OPERATIONS_*`` environment variables."""
        return cls(database_url=os.getenv("BINGO_OPERATIONS_DB_URL"))
