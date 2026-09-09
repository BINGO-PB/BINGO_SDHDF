"""bingo_sdhdf_files/src/bingo_sdhdf_files/adapters/postgres/__init__.py

sqlmodel-backed PostgreSQL/SQLite observation registry.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf_files.adapters.postgres.models import Observation, Project, User
from bingo_sdhdf_files.adapters.postgres.repository import PostgresObservationRegistry

__all__ = ["Observation", "PostgresObservationRegistry", "Project", "User"]
