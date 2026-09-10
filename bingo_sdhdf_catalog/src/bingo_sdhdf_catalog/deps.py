"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/deps.py

FastAPI dependencies shared by the HTML pages and the JSON API: settings and
registry access, the signed-in user, administrator gating and CSRF checks.

The registry is built lazily from the configured database URL and cached on
``app.state``; tests inject a registry (usually SQLite) into ``create_app``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from fastapi import HTTPException, Request, status

from bingo_sdhdf_catalog.auth import csrf_token, current_username, verify_csrf
from bingo_sdhdf_catalog.config import CatalogSettings
from bingo_sdhdf_files.factory import registry_from_url
from bingo_sdhdf_files.ports.registry import ObservationRegistryPort


class NotAuthenticatedError(Exception):
    """An HTML page needs a signed-in user (handled as a redirect to /login)."""


class NotAuthorizedError(Exception):
    """The signed-in user may not perform the action (handled as HTML 403)."""


def get_settings(request: Request) -> CatalogSettings:
    """Return the settings stored on the application by ``create_app``."""
    settings = getattr(request.app.state, "settings", None)
    assert isinstance(settings, CatalogSettings)
    return settings


def get_registry(request: Request) -> ObservationRegistryPort:
    """Return the catalog registry, building and initializing it on demand."""
    registry = getattr(request.app.state, "registry", None)
    if registry is None:
        registry = registry_from_url(get_settings(request).require_database_url())
        registry.initialize()
        request.app.state.registry = registry
    return registry


def require_user(request: Request) -> str:
    """Return the signed-in user name, or redirect anonymous visitors."""
    username = current_username(request)
    if username is None:
        raise NotAuthenticatedError("login required")
    return username


def require_admin(request: Request) -> str:
    """Return the signed-in administrator, or refuse the request."""
    username = require_user(request)
    if not get_settings(request).is_admin(username):
        raise NotAuthorizedError(f"{username!r} is not a catalog administrator")
    return username


def check_csrf(request: Request) -> None:
    """Dependency for state-changing forms: validate the CSRF token."""
    token = request.query_params.get("csrf")
    if not verify_csrf(request, token):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid CSRF token")


def template_context(request: Request) -> dict[str, object]:
    """Common template variables (title, user, CSRF token, active page)."""
    settings = get_settings(request)
    return {
        "title": settings.title,
        "user": current_username(request),
        "csrf": csrf_token(request),
        "is_admin": settings.is_admin(current_username(request) or ""),
        "version": _version(),
    }


def _version() -> str:
    from bingo_sdhdf_catalog import __version__

    return __version__
