"""src/bingo_operations/adapters/env.py

Secret-store adapter reading the database URL from the environment via
``settings.Settings``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_operations.settings import Settings


class EnvSecretStore:
    """Exposes the database URL from the environment."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings if settings is not None else Settings.from_env()

    def database_url(self) -> str | None:
        return self._settings.database_url
