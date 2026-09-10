"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/main.py

Entry point of the ``bingo-sdhdf-catalog`` console script: validates the
settings and serves the application with uvicorn.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import logging

import uvicorn

from bingo_sdhdf_catalog.config import CatalogSettings

logger = logging.getLogger(__name__)


def main() -> None:
    """Run the catalog GUI (``bingo-sdhdf-catalog``; Ctrl-C stops it)."""
    settings = CatalogSettings.from_env()
    database = settings.require_database_url()
    settings.require_secret_key()
    # Never log credentials: keep only the host/database part of the URL.
    target = database.rsplit("@", 1)[-1]
    msg = f"starting {settings.title!r} on http://{settings.host}:{settings.port} ({target})"
    logger.info(msg)
    uvicorn.run(
        "bingo_sdhdf_catalog.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
    )
