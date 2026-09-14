"""bingo_sdhdf_files/src/bingo_sdhdf_files/application/run.py

The ``run`` use case: turn an observation-settings folder into an empty SDHDF
file (with metadata and hashes) and, when a registry is available, register
the observation and its products.

Depends only on ports — the SDHDF creator and the observation registry are
injected (see :mod:`bingo_sdhdf_files.factory` for the defaults).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from bingo_sdhdf_files.application.hashing import sha256_file
from bingo_sdhdf_files.ports.registry import (
    ObservationAlreadyClosedError,
    ObservationDraft,
    ObservationRegistryPort,
    ProductDraft,
)
from bingo_sdhdf_files.ports.sdhdf import SdhdfFileCreatorPort
from bingo_sdhdf_files.settings import DEFAULT_METADATA_FILE

_UTC_FORMAT = "%Y-%m-%dT%H:%M:%S"


@dataclass(frozen=True)
class RunResult:
    """Outcome of :func:`run_observation`."""

    output: Path
    observation_name: str
    registered: bool
    observation_id: int | None = None
    hashes: dict[str, str] = field(default_factory=dict)


def _asset_name(assets: list[ProductDraft], kind: str) -> str | None:
    """Name of the first asset of ``kind``, or ``None``."""
    for asset in assets:
        if asset.kind == kind:
            return asset.name
    return None


def _now_utc() -> str:
    """Current UTC time in the SDHDF ``YYYY-MM-DD-hh:mm:ss`` shape."""
    return datetime.now(timezone.utc).strftime(_UTC_FORMAT)


def _group(metadata: Mapping[str, object], key: str) -> dict[str, object]:
    value = metadata.get(key, {})
    return dict(value) if isinstance(value, dict) else {}


def _hash_asset(
    metadata: dict[str, object],
    *,
    group: str,
    name_field: str,
    hash_field: str,
    kind: str,
    folder: Path,
) -> ProductDraft | None:
    """Hash ``folder/<name_field>`` and record it under ``hash_field``.

    Returns a :class:`ProductDraft` for the asset, or ``None`` when the
    referenced file name is absent (``None``/empty).
    """
    values = _group(metadata, group)
    file_name = values.get(name_field)
    if not isinstance(file_name, str) or not file_name or file_name == "None":
        return None
    asset_path = folder / file_name
    if not asset_path.is_file():
        raise FileNotFoundError(f"missing {name_field} asset: {asset_path}")
    digest = sha256_file(asset_path)
    values[hash_field] = digest
    metadata[group] = values
    return ProductDraft(
        kind=kind,
        name=file_name,
        path=str(asset_path),
        sha256=digest,
        size_bytes=asset_path.stat().st_size,
    )


def _normalize_timestamps(metadata: dict[str, object]) -> tuple[str, str]:
    """Set ``UTC_START`` (if unset) and auto-populate ``UTC_END``."""
    observation = _group(metadata, "observation")
    now = _now_utc()
    start = observation.get("UTC_START")
    if not isinstance(start, str) or start in ("", "None"):
        start = now
    observation["UTC_START"] = start
    observation["UTC_END"] = now
    metadata["observation"] = observation
    return start, now


def _product_for(path: Path) -> ProductDraft:
    return ProductDraft(
        kind="sdhdf",
        name=path.name,
        path=str(path),
        sha256=sha256_file(path),
        size_bytes=path.stat().st_size,
    )


def run_observation(
    *,
    folder: str | Path,
    output: str | Path,
    file_creator: SdhdfFileCreatorPort,
    registry: ObservationRegistryPort | None = None,
    observer: str | None = None,
    beams: int = 28,
    bands: int = 1,
    metadata_file: str = DEFAULT_METADATA_FILE,
    force: bool = False,
) -> RunResult:
    """Create an empty SDHDF file for the observation in ``folder``.

    The folder holds ``metadata_file`` (an observation-metadata template, see
    ``refs/observation_metadata.json``) plus the ``BITSTREAM`` and
    ``DIAGRAM_FILE`` assets whose SHA-256 digests are computed and recorded in
    the metadata. When ``registry`` is provided, the observation is opened and
    closed in the catalog **automatically on close** (no database
    authentication is required) — ``UTC_END`` is auto-populated and the
    observation products are registered by the application.

    ``observer`` (typically the OS machine user) takes precedence over the
    metadata ``project.REAL_USER``/``observation.OBSERVER`` for attribution.
    When the metadata carries a ``beams`` list, each entry fills the
    corresponding ``beam_parameters`` row (per-beam ``ALT``/``AZ``) and the
    list length drives the number of beam instances created.

    Catalog policy (S10): a *closed* observation is delivered data. Re-running
    the same observation is refused (before anything is written) unless
    ``force`` is set, in which case the products are merged, never dropped.
    """
    folder_path = Path(folder)
    if not folder_path.is_dir():
        raise NotADirectoryError(folder_path)
    output_path = Path(output)

    metadata_path = folder_path / metadata_file
    if not metadata_path.is_file():
        raise FileNotFoundError(metadata_path)
    metadata = json.loads(metadata_path.read_text())
    if not isinstance(metadata, dict):
        raise ValueError(f"{metadata_path}: observation metadata must be a JSON object")

    beam_list = metadata.get("beams")
    if isinstance(beam_list, list) and beam_list:
        beams = len(beam_list)

    assets: list[ProductDraft] = []
    for group, name_field, hash_field, kind in (
        ("instrument", "BITSTREAM_NAME", "BITSTREAM_HASH", "bitstream"),
        ("receiver", "DIAGRAM_FILE", "DIAGRAM_HASH", "diagram"),
    ):
        asset = _hash_asset(
            metadata,
            group=group,
            name_field=name_field,
            hash_field=hash_field,
            kind=kind,
            folder=folder_path,
        )
        if asset is not None:
            assets.append(asset)

    observation_name = folder_path.name
    if registry is not None and not force and registry.is_closed(name=observation_name):
        raise ObservationAlreadyClosedError(
            f"observation {observation_name!r} is already closed; re-register it explicitly (force)"
        )

    start, end = _normalize_timestamps(metadata)

    file_creator.create(path=output_path, metadata=metadata, beams=beams, bands=bands)

    registered = False
    observation_id: int | None = None
    if registry is not None:
        project = _group(metadata, "project")
        candidates = (
            observer,
            project.get("REAL_USER"),
            _group(metadata, "observation").get("OBSERVER"),
        )
        observer_name = next(
            (
                candidate
                for candidate in candidates
                if isinstance(candidate, str) and candidate not in ("", "None")
            ),
            None,
        )
        project_id = registry.ensure_project(
            name=str(project.get("PROJECT_NAME") or "BINGO Survey"),
            description=str(project.get("PROJECT_DESCRIPTION") or None),
        )
        opened = registry.register_observation(
            ObservationDraft(
                name=observation_name,
                description=str(metadata.get("description") or None),
                project_id=project_id,
                observer=observer_name,
                receiver_diagram=_asset_name(assets, "diagram"),
                backend_file=_asset_name(assets, "bitstream"),
                date_start=datetime.fromisoformat(start),
            ),
            force=force,
        )
        closed = registry.close_observation(
            name=observation_name,
            utc_end=datetime.fromisoformat(end),
            products=[*assets, _product_for(output_path)],
            force=force,
        )
        registered = True
        observation_id = opened.id or closed.id

    return RunResult(
        output=output_path,
        observation_name=observation_name,
        registered=registered,
        observation_id=observation_id,
        hashes={asset.name: asset.sha256 for asset in assets},
    )
