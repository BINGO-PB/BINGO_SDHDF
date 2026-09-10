"""tests/catalog/test_catalog_app.py

Catalog GUI (FastAPI) over SQLite with an injected registry: login/logout,
observation browsing (list filters + detail), user administration (admin only),
CSRF enforcement and the JSON API.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bingo_sdhdf_catalog.app import create_app
from bingo_sdhdf_catalog.config import CatalogSettings
from bingo_sdhdf_files.adapters.postgres import PostgresObservationRegistry
from bingo_sdhdf_files.ports.registry import ObservationDraft, ProductDraft

_SECRET = "test-session-secret"
_CSRF_RE = re.compile(r'action="[^"]*\?csrf=([^"&]+)"')


def _csrf(html: str) -> str:
    match = _CSRF_RE.search(html)
    assert match is not None, "no CSRF token in the page"
    return match.group(1)


@pytest.fixture
def registry(tmp_path: Path) -> PostgresObservationRegistry:
    instance = PostgresObservationRegistry(f"sqlite:///{tmp_path / 'catalog.db'}")
    instance.initialize()
    instance.create_user(name="alice", password="s3cret")
    instance.create_user(name="bob", password="pw")
    return instance


@pytest.fixture
def client(registry: PostgresObservationRegistry) -> TestClient:
    settings = CatalogSettings(secret_key=_SECRET, admins=("alice",), title="Test catalog")
    app = create_app(settings=settings, registry=registry)
    return TestClient(app, follow_redirects=False)


def _login(client: TestClient, username: str = "alice", password: str = "s3cret") -> None:
    response = client.post(
        "/login", data={"username": username, "password": password, "next": "/observations"}
    )
    assert response.status_code == 303, response.text


def _seed_observation(
    registry: PostgresObservationRegistry,
    *,
    name: str = "obs-night01",
    observer: str = "alice",
    close: bool = True,
) -> None:
    registry.ensure_project(name="BINGO Survey")
    registry.register_observation(
        ObservationDraft(name=name, observer=observer, date_start=datetime(2026, 8, 31, 12, 0, 0))
    )
    if close:
        registry.close_observation(
            name=name,
            utc_end=datetime(2026, 8, 31, 13, 0, 0),
            products=[
                ProductDraft(
                    kind="sdhdf",
                    name=f"{name}.hdf",
                    path=f"/data/{name}.hdf",
                    sha256="abc",
                    size_bytes=3,
                )
            ],
        )


def test_index_redirects_to_observations(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/observations"


def test_anonymous_visitor_is_sent_to_login(client: TestClient) -> None:
    response = client.get("/observations")
    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=%2Fobservations"


def test_bad_credentials_keep_the_login_page(client: TestClient) -> None:
    response = client.post(
        "/login", data={"username": "alice", "password": "wrong", "next": "/observations"}
    )
    assert response.status_code == 200
    assert "invalid credentials" in response.text


def test_login_list_filters_and_logout(
    client: TestClient, registry: PostgresObservationRegistry
) -> None:
    _seed_observation(registry, name="obs-closed", observer="alice")
    _seed_observation(registry, name="obs-open", observer="bob", close=False)
    _login(client)

    listing = client.get("/observations")
    assert listing.status_code == 200
    assert "obs-closed" in listing.text and "obs-open" in listing.text

    closed_only = client.get("/observations", params={"status": "closed"})
    assert "obs-closed" in closed_only.text
    assert "obs-open" not in closed_only.text

    by_observer = client.get("/observations", params={"observer": "bob"})
    assert "obs-open" in by_observer.text
    assert "obs-closed" not in by_observer.text

    by_name = client.get("/observations", params={"q": "closed"})
    assert "obs-closed" in by_name.text
    assert "obs-open" not in by_name.text

    detail = client.get("/observations/obs-closed")
    assert detail.status_code == 200
    assert "obs-closed.hdf" in detail.text
    assert "sdhdf" in detail.text

    missing = client.get("/observations/nope")
    assert missing.status_code == 404
    assert "unknown observation" in missing.text

    csrf = _csrf(listing.text)
    logged_out = client.post(f"/logout?csrf={csrf}")
    assert logged_out.status_code == 303
    assert client.get("/observations").status_code == 303


def test_users_page_is_admin_only(client: TestClient) -> None:
    _login(client, username="bob", password="pw")
    assert client.get("/users").status_code == 403


def test_admin_adds_user_and_sets_password(client: TestClient) -> None:
    _login(client)
    page = client.get("/users")
    assert page.status_code == 200
    csrf = _csrf(page.text)

    added = client.post(
        f"/users/add?csrf={csrf}",
        data={"name": "carol", "email": "carol@bingo.org", "password": "temp"},
    )
    assert added.status_code == 200
    assert "user &#39;carol&#39; added" in added.text or "carol" in added.text

    duplicate = client.post(
        f"/users/add?csrf={csrf}", data={"name": "carol", "email": "", "password": ""}
    )
    assert duplicate.status_code == 200
    assert "already exists" in duplicate.text

    changed = client.post(
        f"/users/passwd?csrf={csrf}",
        data={"name": "carol", "password": "new", "clear": ""},
    )
    assert changed.status_code == 200
    assert "password updated" in changed.text

    cleared = client.post(
        f"/users/passwd?csrf={csrf}",
        data={"name": "carol", "password": "", "clear": "on"},
    )
    assert cleared.status_code == 200
    assert "password cleared" in cleared.text


def test_state_changing_forms_require_csrf(client: TestClient) -> None:
    _login(client)
    assert client.post("/users/add", data={"name": "x"}).status_code == 400


def test_json_api_requires_session_and_lists_observations(
    client: TestClient, registry: PostgresObservationRegistry
) -> None:
    _seed_observation(registry)
    assert client.get("/api/v1/observations").status_code == 401
    assert client.get("/api/v1/health").status_code == 401

    _login(client)
    listing = client.get("/api/v1/observations")
    assert listing.status_code == 200
    assert [item["name"] for item in listing.json()] == ["obs-night01"]

    detail = client.get("/api/v1/observations/obs-night01")
    assert detail.status_code == 200
    assert detail.json()["observer"] == "alice"
    assert client.get("/api/v1/observations/nope").status_code == 404

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "observations": 1}


def test_health_page(client: TestClient, registry: PostgresObservationRegistry) -> None:
    _seed_observation(registry)
    _login(client)
    page = client.get("/health")
    assert page.status_code == 200
    assert "Closed" in page.text
