"""src/bingo_operations/adapters/postgres/__init__.py

sqlmodel-backed PostgreSQL/SQLite observation registry.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_operations.adapters.postgres.models import Observation, Project, User
from bingo_operations.adapters.postgres.repository import PostgresObservationRegistry

__all__ = ["Observation", "PostgresObservationRegistry", "Project", "User"]
