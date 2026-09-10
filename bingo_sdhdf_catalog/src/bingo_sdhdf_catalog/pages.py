"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/pages.py

Server-rendered HTML pages (Jinja2): login, observation list/detail, user
administration and a health page.

Forms are plain HTML — no build step and no CDN, so the GUI works on an
isolated telescope LAN. State-changing forms carry the session CSRF token in
the action query string (``action="/users/add?csrf={{ csrf }}"``).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from bingo_sdhdf_catalog.auth import login, logout
from bingo_sdhdf_catalog.deps import (
    check_csrf,
    get_registry,
    require_admin,
    require_user,
    template_context,
)
from bingo_sdhdf_files.ports.registry import ObservationInfo, ObservationRegistryPort

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(include_in_schema=False)


def _render(
    request: Request,
    template: str,
    context: dict[str, object] | None = None,
    **extra: object,
) -> HTMLResponse:
    """Render ``template`` with the shared context (title, user, CSRF)."""
    payload: dict[str, object] = dict(context or {})
    payload.update(extra)
    payload.update(template_context(request))
    return templates.TemplateResponse(request, template, payload)


def render_error(request: Request, status_code: int, message: str) -> HTMLResponse:
    """Render the error page with a real HTTP status code."""
    context: dict[str, object] = {"status_code": status_code, "message": message}
    context.update(template_context(request))
    return templates.TemplateResponse(request, "error.html", context, status_code=status_code)


def _parse_products(products: str | None) -> list[dict[str, str]]:
    """Split the ``kind:path`` product summary into rows for the template."""
    rows: list[dict[str, str]] = []
    for line in (products or "").splitlines():
        entry = line.strip()
        if not entry:
            continue
        kind, _, path = entry.partition(":")
        rows.append({"kind": kind, "path": path, "name": Path(path).name})
    return rows


def _filter_observations(
    items: Sequence[ObservationInfo], *, q: str, observer: str, status_filter: str
) -> list[ObservationInfo]:
    """Apply the list-page filters (name substring, observer, open/closed)."""
    needle = q.strip().casefold()
    observer_needle = observer.strip().casefold()
    selected: list[ObservationInfo] = []
    for item in items:
        if needle and needle not in item.name.casefold():
            continue
        if observer_needle and observer_needle not in (item.observer or "").casefold():
            continue
        closed = item.date_end is not None
        if status_filter == "closed" and not closed:
            continue
        if status_filter == "open" and closed:
            continue
        selected.append(item)
    return selected


@router.get("/")
def index() -> RedirectResponse:
    """Send visitors to the observation list."""
    return RedirectResponse("/observations", status_code=303)


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request, next: str = "/observations") -> HTMLResponse:
    """Render the sign-in form."""
    return _render(request, "login.html", {"next_path": next, "error": None})


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
    username: Annotated[str, Form()],
    password: Annotated[str, Form()],
    next: Annotated[str, Form()] = "/observations",
) -> Response:
    """Verify the catalog password and start a session."""
    try:
        user = registry.authenticate(username=username, password=password)
    except ValueError:
        return _render(request, "login.html", {"next_path": next, "error": "invalid credentials"})
    login(request, user.name)
    return RedirectResponse(next, status_code=303)


@router.post("/logout", dependencies=[Depends(require_user), Depends(check_csrf)])
def logout_submit(request: Request) -> RedirectResponse:
    """Drop the session."""
    logout(request)
    return RedirectResponse("/login", status_code=303)


@router.get("/observations", response_class=HTMLResponse)
def observations_page(
    request: Request,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
    _user: Annotated[str, Depends(require_user)],
    q: str = "",
    observer: str = "",
    status_filter: Annotated[str, Query(alias="status")] = "",
) -> HTMLResponse:
    """List the catalog with the optional filters."""
    items = _filter_observations(
        registry.list_observations(), q=q, observer=observer, status_filter=status_filter
    )
    return _render(
        request,
        "observations.html",
        {"observations": items, "q": q, "observer": observer, "status_filter": status_filter},
    )


@router.get("/observations/{name}", response_class=HTMLResponse)
def observation_page(
    name: str,
    request: Request,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
    _user: Annotated[str, Depends(require_user)],
) -> HTMLResponse:
    """Show one observation and its registered products."""
    for info in registry.list_observations():
        if info.name == name:
            return _render(
                request,
                "observation.html",
                {"observation": info, "products": _parse_products(info.products)},
            )
    return render_error(request, 404, f"unknown observation {name!r}")


@router.get("/users", response_class=HTMLResponse)
def users_page(
    request: Request,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
    _admin: Annotated[str, Depends(require_admin)],
) -> HTMLResponse:
    """Administrator view: list users and offer add/passwd forms."""
    return _render(
        request,
        "users.html",
        {"users": registry.list_users(), "message": None, "error": None},
    )


@router.post(
    "/users/add",
    response_class=HTMLResponse,
    dependencies=[Depends(check_csrf), Depends(require_admin)],
)
def users_add(
    request: Request,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
    name: Annotated[str, Form()],
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Register a catalog user (optionally with a password)."""
    try:
        registry.create_user(name=name, email=email or None, password=password or None)
    except ValueError as exc:
        return _render(
            request,
            "users.html",
            {"users": registry.list_users(), "message": None, "error": str(exc)},
        )
    return _render(
        request,
        "users.html",
        {"users": registry.list_users(), "message": f"user {name!r} added", "error": None},
    )


@router.post(
    "/users/passwd",
    response_class=HTMLResponse,
    dependencies=[Depends(check_csrf), Depends(require_admin)],
)
def users_passwd(
    request: Request,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
    name: Annotated[str, Form()],
    password: Annotated[str, Form()] = "",
    clear: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Set or clear the optional password of a catalog user."""
    clear_flag = clear.strip().lower() in {"on", "true", "1"}
    if not password and not clear_flag:
        message = "pass a password or tick 'clear'"
        return _render(
            request,
            "users.html",
            {"users": registry.list_users(), "message": None, "error": message},
        )
    try:
        user = registry.set_password(name=name, password=None if clear_flag else password)
    except ValueError as exc:
        return _render(
            request,
            "users.html",
            {"users": registry.list_users(), "message": None, "error": str(exc)},
        )
    state = "cleared" if clear_flag else "updated"
    return _render(
        request,
        "users.html",
        {
            "users": registry.list_users(),
            "message": f"password {state} for {user.name!r}",
            "error": None,
        },
    )


@router.get("/health", response_class=HTMLResponse)
def health_page(
    request: Request,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
    _user: Annotated[str, Depends(require_user)],
) -> HTMLResponse:
    """Small status page: catalog reachability and observation counts."""
    items = registry.list_observations()
    closed = sum(1 for item in items if item.date_end is not None)
    return _render(
        request,
        "health.html",
        {"total": len(items), "open": len(items) - closed, "closed": closed},
    )
