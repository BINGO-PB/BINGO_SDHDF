"""tests/operations/test_repository.py

sqlmodel-backed observation registry against SQLite: schema creation,
machine-user (OS identity) authorization without auto-registration, project
ensure, and the observation lifecycle (open → close with auto ``UTC_END``
and products).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from bingo_sdhdf_files.adapters.postgres import PostgresObservationRegistry
from bingo_sdhdf_files.ports.registry import ObservationDraft, ProductDraft

# SQLite stores naive datetimes (no timezone), so the tests use naive UTC.


@pytest.fixture
def registry(tmp_path: Path) -> PostgresObservationRegistry:
    instance = PostgresObservationRegistry(f"sqlite:///{tmp_path / 'catalog.db'}")
    instance.initialize()
    return instance


def test_create_and_authorize_machine(registry: PostgresObservationRegistry) -> None:
    created = registry.create_user(name="alice", email="alice@bingo.org")
    assert created.id > 0
    assert created.email == "alice@bingo.org"
    user = registry.authorize_machine(username="alice")
    assert user.name == "alice"
    assert user.id == created.id


def test_create_user_with_optional_password(registry: PostgresObservationRegistry) -> None:
    created = registry.create_user(name="bob", password="s3cret")
    # OS identity is the authentication; the optional password is stored hashed
    assert registry.authorize_machine(username="bob").id == created.id


def test_authorize_machine_no_auto_register(registry: PostgresObservationRegistry) -> None:
    # an OS user that was never registered is denied — no auto-registration
    with pytest.raises(ValueError, match="not registered"):
        registry.authorize_machine(username="ghost")


def test_ensure_project_get_or_create(registry: PostgresObservationRegistry) -> None:
    first = registry.ensure_project(name="BINGO Survey", description="Main survey")
    second = registry.ensure_project(name="BINGO Survey")
    assert first == second


def test_observation_lifecycle(registry: PostgresObservationRegistry) -> None:
    project_id = registry.ensure_project(name="BINGO Survey")
    user = registry.create_user(name="alice", project_id=project_id)
    opened = registry.register_observation(
        ObservationDraft(
            name="obs-1",
            project_id=project_id,
            observer="alice",
            observer_user_id=user.id,
            date_start=datetime(2026, 8, 31, 12, 0, 0),
        )
    )
    assert opened.date_start is not None

    products = [
        ProductDraft(
            kind="sdhdf", name="obs-1.hdf", path="/x/obs-1.hdf", sha256="abc", size_bytes=3
        )
    ]
    closed = registry.close_observation(
        name="obs-1",
        utc_end=datetime(2026, 8, 31, 13, 0, 0),
        products=products,
    )
    assert closed.date_end == datetime(2026, 8, 31, 13, 0, 0)
    assert "obs-1.hdf" in (closed.products or "")

    names = [obs.name for obs in registry.list_observations()]
    assert "obs-1" in names


def test_close_unknown_observation(registry: PostgresObservationRegistry) -> None:
    with pytest.raises(KeyError):
        registry.close_observation(
            name="nope", utc_end=datetime(2026, 8, 31, 13, 0, 0), products=[]
        )
