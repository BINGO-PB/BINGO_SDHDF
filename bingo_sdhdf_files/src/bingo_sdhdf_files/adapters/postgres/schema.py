"""bingo_sdhdf_files/src/bingo_sdhdf_files/adapters/postgres/schema.py

Catalog schema lifecycle: provision (``init``) and inspect (``status``) the
sqlmodel tables against a PostgreSQL or SQLite database.

Kept free of application logic so the CLI can offer explicit provisioning
(``bingo-sdhdf-files db init``) instead of relying on the implicit
``create_all`` performed by ``run``/``users add``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlmodel import SQLModel, create_engine, inspect

from bingo_sdhdf_files.adapters.postgres.models import catalog_table_names


@dataclass(frozen=True)
class SchemaStatus:
    """Result of inspecting the catalog schema on a live database."""

    dialect: str
    database: str | None
    connected: bool
    counts: dict[str, int]
    missing: tuple[str, ...]

    @property
    def ready(self) -> bool:
        """True when the database is reachable and every table exists."""
        return self.connected and not self.missing


def initialize_schema(database_url: str) -> tuple[str, ...]:
    """Create the catalog tables on ``database_url`` (idempotent).

    Returns the expected table names, taken from the sqlmodel metadata.
    """
    engine = create_engine(database_url)
    try:
        SQLModel.metadata.create_all(engine)
    finally:
        engine.dispose()
    return catalog_table_names()


def schema_status(database_url: str) -> SchemaStatus:
    """Inspect ``database_url``: connectivity, table presence and row counts."""
    engine = create_engine(database_url)
    try:
        expected = catalog_table_names()
        with engine.connect() as connection:
            existing = set(inspect(connection).get_table_names())
            counts = {
                name: int(connection.exec_driver_sql(f'SELECT COUNT(*) FROM "{name}"').scalar_one())
                for name in expected
                if name in existing
            }
        return SchemaStatus(
            dialect=engine.dialect.name,
            database=engine.url.database,
            connected=True,
            counts=counts,
            missing=tuple(name for name in expected if name not in existing),
        )
    finally:
        engine.dispose()
