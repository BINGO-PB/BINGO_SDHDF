"""tests/catalog/test_catalog_postgres.py

The catalog GUI against a real PostgreSQL server (``postgres`` marker): login
with a catalog password and browse observations through the same code paths as
the SQLite tests.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from bingo_sdhdf_catalog.app import create_app
from bingo_sdhdf_catalog.config import CatalogSettings
from bingo_sdhdf_files.adapters.postgres import PostgresObservationRegistry
from bingo_sdhdf_files.ports.registry import ObservationDraft

pytestmark = pytest.mark.postgres

_SECRET = "postgres-session-secret"


def test_gui_over_postgres(clean_postgres_catalog: str) -> None:
    registry = PostgresObservationRegistry(clean_postgres_catalog)
    registry.create_user(name="alice", password="s3cret")
    registry.register_observation(ObservationDraft(name="obs-pg", observer="alice"))

    settings = CatalogSettings(secret_key=_SECRET, admins=("alice",))
    client = TestClient(create_app(settings=settings, registry=registry), follow_redirects=False)

    assert client.get("/").status_code == 303
    login = client.post(
        "/login", data={"username": "alice", "password": "s3cret", "next": "/observations"}
    )
    assert login.status_code == 303

    listing = client.get("/api/v1/observations")
    assert listing.status_code == 200
    assert [item["name"] for item in listing.json()] == ["obs-pg"]
    assert client.get("/observations/obs-pg").status_code == 200
