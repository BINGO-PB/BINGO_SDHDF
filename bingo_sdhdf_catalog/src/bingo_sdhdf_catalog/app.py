"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/app.py

Application factory: wires settings, the signed session cookie, the HTML pages
and the JSON API into a FastAPI application.

Tests inject a registry (usually SQLite) so nothing touches the configured
production database.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse, Response
from starlette.middleware.sessions import SessionMiddleware

from bingo_sdhdf_catalog import __version__, api, pages
from bingo_sdhdf_catalog.config import CatalogSettings
from bingo_sdhdf_catalog.deps import NotAuthenticatedError, NotAuthorizedError
from bingo_sdhdf_files.ports.registry import ObservationRegistryPort

SESSION_COOKIE = "bingo_sdhdf_catalog"


def create_app(
    settings: CatalogSettings | None = None,
    registry: ObservationRegistryPort | None = None,
) -> FastAPI:
    """Build the catalog application (composition root of the GUI adapter)."""
    resolved = settings or CatalogSettings.from_env()
    app = FastAPI(
        title=resolved.title,
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.settings = resolved
    if registry is not None:
        app.state.registry = registry
    app.add_middleware(
        SessionMiddleware,
        secret_key=resolved.require_secret_key(),
        session_cookie=SESSION_COOKIE,
        max_age=resolved.session_max_age_s,
        same_site="lax",
    )
    app.include_router(api.router, prefix="/api/v1")
    app.include_router(pages.router)

    @app.exception_handler(NotAuthenticatedError)
    async def _redirect_to_login(request: Request, _exc: NotAuthenticatedError) -> Response:
        target = quote(str(request.url.path), safe="")
        return RedirectResponse(f"/login?next={target}", status_code=303)

    @app.exception_handler(NotAuthorizedError)
    async def _refuse(request: Request, exc: NotAuthorizedError) -> Response:
        return pages.render_error(request, 403, str(exc))

    return app
