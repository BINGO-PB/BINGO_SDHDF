"""src/bingo_sdhdf/ports/history.py

Port for recording processing history and software versions.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from typing import Protocol


class HistoryRecorderPort(Protocol):
    """Records provenance rows into an SDHDF document's metadata tables."""

    def record_history(
        self,
        *,
        process: str,
        description: str | None = None,
        arguments: str | None = None,
        host: str | None = None,
        log: str | None = None,
        date: str | None = None,
    ) -> None:
        """Append a row to ``metadata/history``."""
        ...

    def record_software_version(
        self,
        *,
        process: str,
        software: str,
        description: str | None = None,
        version: str | None = None,
    ) -> None:
        """Append a row to ``metadata/software_versions``."""
        ...
