"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/config.py

Environment-driven settings for the catalog web application (frozen
dataclass): database URL, session secret, HTTP bind address and the list of
administrators allowed to manage users.

The database URL is resolved by ``bingo_sdhdf_files.settings`` so the GUI
accepts exactly the same variables as the CLI (``BINGO_SDHDF_FILES_DB_URL``,
with the deprecated ``BINGO_OPERATIONS_DB_URL`` fallback).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import logging
import os
import secrets
from dataclasses import dataclass

from bingo_sdhdf_files.settings import DB_URL_ENV
from bingo_sdhdf_files.settings import Settings as FilesSettings

logger = logging.getLogger(__name__)

SECRET_ENV = "BINGO_SDHDF_CATALOG_SECRET"
ADMINS_ENV = "BINGO_SDHDF_CATALOG_ADMINS"
HOST_ENV = "BINGO_SDHDF_CATALOG_HOST"
PORT_ENV = "BINGO_SDHDF_CATALOG_PORT"

_EPHEMERAL_SECRET: str | None = None


def _ephemeral_secret() -> str:
    """Return a process-local session key (development default)."""
    global _EPHEMERAL_SECRET
    if _EPHEMERAL_SECRET is None:
        _EPHEMERAL_SECRET = secrets.token_urlsafe(32)
        msg = (
            f"{SECRET_ENV} is not set; using an ephemeral session key "
            "(sessions are invalidated when the server restarts)"
        )
        logger.warning(msg)
    return _EPHEMERAL_SECRET


@dataclass(frozen=True)
class CatalogSettings:
    """Resolved configuration for the catalog GUI."""

    database_url: str | None = None
    secret_key: str | None = None
    title: str = "BINGO SDHDF catalog"
    host: str = "127.0.0.1"
    port: int = 8000
    admins: tuple[str, ...] = ()
    session_max_age_s: int = 8 * 3600

    @classmethod
    def from_env(cls) -> CatalogSettings:
        """Build settings from the environment (legacy DB variable honoured)."""
        admins = tuple(
            part.strip() for part in os.getenv(ADMINS_ENV, "").split(",") if part.strip()
        )
        return cls(
            database_url=FilesSettings.from_env().database_url,
            secret_key=os.getenv(SECRET_ENV),
            host=os.getenv(HOST_ENV, "127.0.0.1"),
            port=int(os.getenv(PORT_ENV, "8000")),
            admins=admins,
        )

    def require_database_url(self) -> str:
        """Return the catalog URL, failing when it is not configured."""
        if not self.database_url:
            raise RuntimeError(f"{DB_URL_ENV} is not set (catalog database URL)")
        return self.database_url

    def require_secret_key(self) -> str:
        """Return the session signing key (ephemeral when not configured)."""
        return self.secret_key or _ephemeral_secret()

    def is_admin(self, username: str) -> bool:
        """True when ``username`` may administer catalog users."""
        return username in self.admins
