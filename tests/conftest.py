"""tests/conftest.py

Shared pytest fixtures for the BINGO_SDHDF test suite.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

# Real-PostgreSQL integration tests (S7/S8) read their DSN from this variable;
# the default test matrix runs with SQLite only and skips them.
POSTGRES_ENV = "BINGO_TEST_POSTGRES_URL"

# Make the repo root importable so the legacy ``sdhdf_27`` package (outside
# ``src/``) can be imported by the legacy tests.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture
def schemas_dir() -> Path:
    return REPO_ROOT / "schemas"


@pytest.fixture
def template_path() -> Path:
    return REPO_ROOT / "refs" / "sdhdf_template_v4.0.hdf"


@pytest.fixture(scope="session")
def postgres_url() -> str:
    """DSN of a real PostgreSQL server for integration tests.

    Skips the requesting test when ``BINGO_TEST_POSTGRES_URL`` is unset (the
    default matrix uses SQLite only). Refuses databases whose name carries no
    ``test`` marker, because :func:`clean_postgres_catalog` drops their tables.
    """
    url = os.getenv(POSTGRES_ENV)
    if not url:
        pytest.skip(f"set {POSTGRES_ENV} to a dedicated '*test*' database to run PostgreSQL tests")
    database = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if "test" not in database:
        pytest.fail(
            f"{POSTGRES_ENV} must target a dedicated '*test*' database (got {database!r}); "
            "refusing to drop tables there"
        )
    return url


@pytest.fixture
def clean_postgres_catalog(postgres_url: str) -> Iterator[str]:
    """A PostgreSQL catalog with an empty schema (tables dropped afterwards)."""
    from sqlmodel import SQLModel, create_engine

    # Importing the models registers the tables on ``SQLModel.metadata``.
    from bingo_sdhdf_files.adapters.postgres.models import catalog_table_names  # noqa: F401

    engine = create_engine(postgres_url)
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    engine.dispose()
    yield postgres_url
    engine = create_engine(postgres_url)
    SQLModel.metadata.drop_all(engine)
    engine.dispose()
