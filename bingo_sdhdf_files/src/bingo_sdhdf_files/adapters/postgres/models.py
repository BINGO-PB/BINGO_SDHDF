"""bingo_sdhdf_files/src/bingo_sdhdf_files/adapters/postgres/models.py

SQLModel table models for the observation catalog (from ``.promps/BINGO.erd``).

- ``Project`` — one row per BINGO project.
- ``Users`` — catalog users (ERD ``Users``); ``password_hash`` is an
  application extension of the ERD sketch for authorized access.
- ``Observations`` — one row per observation, with auto-populated
  ``date_end`` (``UTC_END``) and a ``products`` summary.
- ``observation_users`` — many-to-many link (ERD Users ↔ Observations).

Table names follow the ERD; ``users`` avoids the reserved PostgreSQL keyword
``user``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from datetime import datetime

from sqlmodel import Field, SQLModel


class Project(SQLModel, table=True):
    """A BINGO project (ERD ``Project``)."""

    __tablename__ = "project"

    project_id: int | None = Field(default=None, primary_key=True)
    project_name: str = Field(index=True)
    description: str | None = None
    team: str | None = None
    coordinator: str | None = None
    active: bool = True


class User(SQLModel, table=True):
    """A catalog user (ERD ``Users``)."""

    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    # Unique: the OS (machine) user name identifies the catalog user.
    name: str = Field(index=True, unique=True)
    email: str | None = None
    phone: str | None = None
    institution: str | None = None
    stage: str | None = None
    project_id: int | None = Field(default=None, foreign_key="project.project_id")
    # Optional application extension of the ERD sketch: an optional PBKDF2
    # hash for a future GUI login. Current authentication uses the OS user
    # identity (``authorize_machine``), which needs no password.
    password_hash: str | None = None


class Observation(SQLModel, table=True):
    """A cataloged observation (ERD ``Observations``)."""

    __tablename__ = "observations"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    description: str | None = None
    project_id: int | None = Field(default=None, foreign_key="project.project_id")
    observer: str | None = None
    receiver_diagram: str | None = None
    backend_file: str | None = None
    date_start: datetime | None = None
    date_end: datetime | None = None
    # Newline-separated ``kind:path`` product summary registered on close.
    products: str | None = None


class ObservationUser(SQLModel, table=True):
    """Many-to-many link between users and observations (ERD)."""

    __tablename__ = "observation_users"

    observation_id: int = Field(primary_key=True, foreign_key="observations.id")
    user_id: int = Field(primary_key=True, foreign_key="users.id")


def catalog_table_names() -> tuple[str, ...]:
    """Return the catalog table names registered on the sqlmodel metadata.

    Importing this module registers every table, so callers that need the
    complete schema (provisioning/status) can rely on this helper instead of
    importing the model classes individually.
    """
    return tuple(SQLModel.metadata.tables)
