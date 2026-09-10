"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/auth.py

Session authentication helpers for the catalog GUI: sign-in/sign-out and the
CSRF token embedded in every HTML form.

Sessions live in the signed cookie installed by ``SessionMiddleware``; the
user name is stored there after ``ObservationRegistryPort.authenticate``
verifies the catalog password (see the S10 password policy).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import secrets
from typing import Any

from starlette.requests import Request

_USERNAME_KEY = "username"
_CSRF_KEY = "csrf"


def session_store(request: Request) -> dict[str, Any]:
    """Return the session mapping (``SessionMiddleware`` populates it)."""
    session = request.scope.setdefault("session", {})
    assert isinstance(session, dict)
    return session


def login(request: Request, username: str) -> str:
    """Start a session for ``username`` and return a fresh CSRF token."""
    store = session_store(request)
    token = secrets.token_urlsafe(32)
    store[_USERNAME_KEY] = username
    store[_CSRF_KEY] = token
    return token


def logout(request: Request) -> None:
    """Drop the whole session (user and CSRF token)."""
    session_store(request).clear()


def current_username(request: Request) -> str | None:
    """Return the signed-in user name, or ``None`` when anonymous."""
    username = session_store(request).get(_USERNAME_KEY)
    return username if isinstance(username, str) else None


def csrf_token(request: Request) -> str:
    """Return the session CSRF token, creating it on first use."""
    store = session_store(request)
    token = store.get(_CSRF_KEY)
    if not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        store[_CSRF_KEY] = token
    return token


def verify_csrf(request: Request, token: str | None) -> bool:
    """Constant-time check of a submitted token against the session."""
    expected = session_store(request).get(_CSRF_KEY)
    if not isinstance(expected, str) or not isinstance(token, str):
        return False
    return secrets.compare_digest(expected, token)
