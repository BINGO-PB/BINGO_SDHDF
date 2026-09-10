"""bingo_sdhdf_files/src/bingo_sdhdf_files/settings.py

Environment-based configuration for Bingo Sdhdf Files.

Reads ``BINGO_SDHDF_FILES_*`` variables (database URL) once, so the rest of
the application stays free of ``os.getenv`` calls and is easy to test with
injected values. The legacy ``BINGO_OPERATIONS_DB_URL`` name (pre-S7) is
still honoured with a deprecation warning. Authentication uses the OS
(machine) user identity, so no application username/password is configured
here.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Canonical environment variable for the catalog connection (S7 rename).
DB_URL_ENV = "BINGO_SDHDF_FILES_DB_URL"
# Legacy pre-S7 name, read as a fallback for a deprecation window.
LEGACY_DB_URL_ENV = "BINGO_OPERATIONS_DB_URL"

# Default name of the observation-metadata template inside an observation
# settings folder (see ``refs/observation_metadata.json`` for the shape).
DEFAULT_METADATA_FILE = "observation_metadata.json"


@dataclass(frozen=True)
class Settings:
    """Resolved Bingo Sdhdf Files configuration."""

    database_url: str | None = None
    metadata_file: str = DEFAULT_METADATA_FILE

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from the environment (legacy names still honoured)."""
        database_url = os.getenv(DB_URL_ENV)
        if database_url is None:
            legacy = os.getenv(LEGACY_DB_URL_ENV)
            if legacy is not None:
                msg = (
                    f"{LEGACY_DB_URL_ENV} is deprecated; use {DB_URL_ENV} instead "
                    "(the legacy value is still honoured for now)."
                )
                logger.warning(msg)
                database_url = legacy
        return cls(database_url=database_url)
