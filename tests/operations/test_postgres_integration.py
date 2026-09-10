"""tests/operations/test_postgres_integration.py

Catalog integration against a real PostgreSQL server (S7): schema
provisioning/status, the OS-identity user flow and the full ``run`` → close
cycle (UTC_END, hashed products) exercised over ``postgresql+psycopg://``.

Marked ``postgres``: the shared ``postgres_url`` fixture skips these tests
unless ``BINGO_TEST_POSTGRES_URL`` points at a **dedicated test database**
(``clean_postgres_catalog`` drops and recreates the catalog tables). In CI the
``postgres`` job runs ``pytest -m postgres``; locally use the docker container
``postgres_container`` (see docs/user-guide/database-access.md § Provisioning).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel, create_engine, select
from typer.testing import CliRunner

from bingo_sdhdf_files.adapters.postgres import PostgresObservationRegistry
from bingo_sdhdf_files.adapters.postgres.models import Observation, catalog_table_names
from bingo_sdhdf_files.adapters.postgres.schema import initialize_schema, schema_status
from bingo_sdhdf_files.application.run import run_observation
from bingo_sdhdf_files.cli.main import app
from bingo_sdhdf_files.factory import default_file_creator

pytestmark = pytest.mark.postgres

_runner = CliRunner()


def test_schema_status_ready_after_init(clean_postgres_catalog: str) -> None:
    tables = initialize_schema(clean_postgres_catalog)
    assert set(tables) == set(catalog_table_names())

    status = schema_status(clean_postgres_catalog)
    assert status.connected is True
    assert status.dialect == "postgresql"
    assert status.missing == ()
    assert status.ready is True
    assert set(status.counts) == set(tables)
    assert set(status.counts.values()) == {0}


def test_schema_status_reports_missing_tables(clean_postgres_catalog: str) -> None:
    engine = create_engine(clean_postgres_catalog)
    SQLModel.metadata.drop_all(engine)
    engine.dispose()

    status = schema_status(clean_postgres_catalog)
    assert status.connected is True
    assert status.ready is False
    assert set(status.missing) == set(catalog_table_names())


def test_cli_db_init_and_status(clean_postgres_catalog: str) -> None:
    init = _runner.invoke(app, ["db", "init", "--db-url", clean_postgres_catalog])
    assert init.exit_code == 0, init.output
    assert "catalog schema ready" in init.output

    status = _runner.invoke(app, ["db", "status", "--db-url", clean_postgres_catalog])
    assert status.exit_code == 0, status.output
    assert "dialect: postgresql" in status.output
    assert "catalog schema OK" in status.output


def test_users_authorize_machine_over_postgres(clean_postgres_catalog: str) -> None:
    registry = PostgresObservationRegistry(clean_postgres_catalog)
    registry.initialize()

    created = registry.create_user(name="alice", email="alice@bingo.org")
    assert created.id is not None
    assert registry.authorize_machine("alice").name == "alice"

    with pytest.raises(ValueError, match="not registered"):
        registry.authorize_machine("bob")


def test_run_registers_observation_with_utc_end_and_products(
    clean_postgres_catalog: str, observation_folder: Path, tmp_path: Path
) -> None:
    registry = PostgresObservationRegistry(clean_postgres_catalog)
    registry.initialize()
    registry.create_user(name="alice")

    output = tmp_path / "obs-night01.hdf"
    result = run_observation(
        folder=observation_folder,
        output=output,
        file_creator=default_file_creator(),
        registry=registry,
        observer="alice",
        bands=1,
    )

    assert result.registered is True
    assert output.is_file()
    assert set(result.hashes) == {"bitstream.bin", "diagram.png"}

    listed = registry.list_observations()
    assert [item.name for item in listed] == ["obs-night01"]
    registered = listed[0]
    assert registered.date_end is not None
    assert registered.observer == "alice"
    assert registered.products is not None
    for kind in ("bitstream", "diagram", "sdhdf"):
        assert f"{kind}:" in registered.products

    engine = create_engine(clean_postgres_catalog)
    with Session(engine) as session:
        row = session.exec(select(Observation).where(Observation.name == "obs-night01")).one()
        assert row.date_start is not None
        assert row.date_end is not None
        assert row.date_end >= row.date_start
    engine.dispose()
