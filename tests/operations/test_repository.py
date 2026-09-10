"""tests/operations/test_repository.py

sqlmodel-backed observation registry against SQLite: schema creation,
machine-user (OS identity) authorization without auto-registration, project
ensure, the observation lifecycle (open → close with auto ``UTC_END`` and
products) and the catalog policy (a closed observation needs an explicit
``force`` to be re-opened/re-closed, and products are then merged).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from sqlmodel import Session, create_engine, select

from bingo_sdhdf_files.adapters.postgres import PostgresObservationRegistry
from bingo_sdhdf_files.adapters.postgres.models import User
from bingo_sdhdf_files.ports.registry import (
    ObservationAlreadyClosedError,
    ObservationDraft,
    ProductDraft,
)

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


def _product(name: str, kind: str = "sdhdf") -> ProductDraft:
    return ProductDraft(kind=kind, name=name, path=f"/x/{name}", sha256="abc", size_bytes=3)


def _closed_observation(registry: PostgresObservationRegistry, name: str) -> None:
    registry.ensure_project(name="BINGO Survey")
    registry.register_observation(ObservationDraft(name=name))
    registry.close_observation(
        name=name,
        utc_end=datetime(2026, 8, 31, 13, 0, 0),
        products=[_product(f"{name}.hdf")],
    )


def test_is_closed_tracks_the_lifecycle(registry: PostgresObservationRegistry) -> None:
    assert registry.is_closed(name="obs-2") is False
    registry.register_observation(ObservationDraft(name="obs-2"))
    assert registry.is_closed(name="obs-2") is False
    registry.close_observation(
        name="obs-2", utc_end=datetime(2026, 8, 31, 13, 0, 0), products=[_product("a")]
    )
    assert registry.is_closed(name="obs-2") is True


def test_close_twice_is_refused_without_force(registry: PostgresObservationRegistry) -> None:
    _closed_observation(registry, "obs-3")
    with pytest.raises(ObservationAlreadyClosedError, match="already closed"):
        registry.close_observation(
            name="obs-3",
            utc_end=datetime(2026, 8, 31, 14, 0, 0),
            products=[_product("obs-3.hdf")],
        )


def test_reopen_closed_observation_requires_force(
    registry: PostgresObservationRegistry,
) -> None:
    _closed_observation(registry, "obs-4")
    with pytest.raises(ObservationAlreadyClosedError, match="is closed"):
        registry.register_observation(ObservationDraft(name="obs-4"))

    reopened = registry.register_observation(
        ObservationDraft(name="obs-4", observer="alice"), force=True
    )
    assert reopened.observer == "alice"


def test_force_close_merges_products(registry: PostgresObservationRegistry) -> None:
    _closed_observation(registry, "obs-5")
    merged = registry.close_observation(
        name="obs-5",
        utc_end=datetime(2026, 8, 31, 14, 0, 0),
        products=[_product("obs-5.nc", kind="netcdf"), _product("obs-5.hdf")],
        force=True,
    )
    # existing entries first, duplicates skipped
    assert (merged.products or "").splitlines() == [
        "sdhdf:/x/obs-5.hdf",
        "netcdf:/x/obs-5.nc",
    ]
    assert merged.date_end == datetime(2026, 8, 31, 14, 0, 0)


def test_set_password_and_authenticate(registry: PostgresObservationRegistry) -> None:
    registry.create_user(name="carol", password="s3cret")
    assert registry.authenticate(username="carol", password="s3cret").name == "carol"

    with pytest.raises(ValueError, match="invalid credentials"):
        registry.authenticate(username="carol", password="wrong")
    with pytest.raises(ValueError, match="invalid credentials"):
        registry.authenticate(username="ghost", password="s3cret")

    registry.set_password(name="carol", password="new")
    assert registry.authenticate(username="carol", password="new").name == "carol"
    with pytest.raises(ValueError, match="invalid credentials"):
        registry.authenticate(username="carol", password="s3cret")

    registry.set_password(name="carol", password=None)  # clear
    with pytest.raises(ValueError, match="invalid credentials"):
        registry.authenticate(username="carol", password="new")

    with pytest.raises(ValueError, match="unknown user"):
        registry.set_password(name="nobody", password="x")


def test_password_is_stored_hashed(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'catalog.db'}"
    instance = PostgresObservationRegistry(url)
    instance.initialize()
    instance.create_user(name="dave", password="s3cret")

    engine = create_engine(url)
    with Session(engine) as session:
        user = session.exec(select(User).where(User.name == "dave")).one()
        assert user.password_hash is not None
        assert "s3cret" not in user.password_hash
        iterations, salt_hex, digest_hex = user.password_hash.split("$")
        assert int(iterations) > 0
        assert len(bytes.fromhex(salt_hex)) == 16
        assert len(bytes.fromhex(digest_hex)) == 32
    engine.dispose()
