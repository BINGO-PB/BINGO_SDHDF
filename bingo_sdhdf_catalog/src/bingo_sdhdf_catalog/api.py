"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/api.py

JSON API (``/api/v1``) over the observation catalog: health, observation
list and observation detail. Session-authenticated with the same signed cookie
as the HTML UI (bearer tokens are future work).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from bingo_sdhdf_catalog.auth import current_username
from bingo_sdhdf_catalog.deps import get_registry
from bingo_sdhdf_files.ports.registry import ObservationRegistryPort

router = APIRouter()


def require_api_user(request: Request) -> str:
    """API authentication: the session cookie (401 when anonymous)."""
    username = current_username(request)
    if username is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="login required")
    return username


@router.get("/health", dependencies=[Depends(require_api_user)])
def health(
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
) -> dict[str, object]:
    """Readiness: the catalog answers a count query."""
    return {"status": "ok", "observations": len(registry.list_observations())}


@router.get("/observations", dependencies=[Depends(require_api_user)])
def observations(
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
) -> list[dict[str, object]]:
    """Every cataloged observation, newest first."""
    return [asdict(info) for info in registry.list_observations()]


@router.get("/observations/{name}", dependencies=[Depends(require_api_user)])
def observation(
    name: str,
    registry: Annotated[ObservationRegistryPort, Depends(get_registry)],
) -> dict[str, object]:
    """A single observation by catalog name (404 when unknown)."""
    for info in registry.list_observations():
        if info.name == name:
            return asdict(info)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail=f"unknown observation {name!r}"
    )
