"""src/bingo_sdhdf/application/observations.py

Observation-metadata template loader and dataset initializer.

Loads a JSON observation-metadata template (see ``refs/observation_metadata.json``),
collects live facts about the acquisition host (hostname, user, OS, kernel,
CPU, Python, GCC, IP, MAC, library versions), and builds an SDHDF file whose
rows are initialized from that data through :class:`SdhdfBuilder` — keeping
the schema as the single source of truth for which fields exist.

This is a workflow helper for the BINGO collaboration, not part of the core
ports/adapters contract.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import getpass
import importlib.metadata
import json
import platform
import re
import shutil
import socket
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import h5py
import numpy as np

from bingo_sdhdf.application.create import BandShape, SdhdfBuilder
from bingo_sdhdf.domain.data_model import DatasetNode
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageWriterPort

# Values equal to this sentinel in a template mark fields that are managed by
# the live system collector; they are left at the schema default unless
# collect_system_info() provides a real value.
_SYSTEM_SENTINEL = "[system]"


def load_observation_metadata(path: str | Path) -> dict[str, object]:
    """Load the observation-metadata template at ``path`` as a dict.

    Raises:
        ValueError: if the file is not a JSON object.
    """
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError(f"{path}: observation metadata must be a JSON object")
    return data


def _gcc_version() -> str:
    """Best-effort GCC version (e.g. ``13.3.0``) or ``"unknown"``."""
    if shutil.which("gcc") is None:
        return "unknown"
    try:
        result = subprocess.run(["gcc", "--version"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    first = result.stdout.splitlines()[0] if result.stdout.splitlines() else ""
    match = re.search(r"\d+(?:\.\d+)+", first)
    return match.group(0) if match else (first.strip() or "unknown")


def _mac_address() -> str:
    """Best-effort first non-loopback MAC from ``/sys/class/net``."""
    try:
        for path in sorted(Path("/sys/class/net").glob("*/address")):
            value = path.read_text().strip()
            if value and value != "00:00:00:00:00:00" and not value.startswith("fe"):
                return value
    except OSError:
        pass
    return "None"


def _ip_address() -> str:
    """Best-effort host IP, or ``"None"``."""
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "None"


def _installed_version(distribution: str) -> str:
    """Installed version of ``distribution``, or ``"unknown"``."""
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def collect_system_info() -> dict[str, str]:
    """Collect live facts about the acquisition host for the controller row.

    Every key maps to a known ``controller_configuration`` field. Best-effort:
    values that cannot be determined (e.g. no ``gcc``, no MAC) fall back to
    ``"None"``/``"unknown"``.
    """
    return {
        "HOSTNAME": socket.gethostname(),
        "USER": getpass.getuser(),
        "OS": platform.system(),
        "KERNEL": platform.release(),
        "CPU": platform.processor() or platform.machine(),
        "PYTHON": sys.version.split()[0],
        "GCC": _gcc_version(),
        "IP": _ip_address(),
        "MAC": _mac_address(),
        "HDF_VERSION": h5py.__version__,
        "NUMPY_VERSION": np.__version__,
        "ASTROPY_VERSION": _installed_version("astropy"),
    }


def _group(metadata: Mapping[str, object], key: str) -> dict[str, object]:
    value = metadata.get(key, {})
    return value if isinstance(value, dict) else {}


def _sequence(metadata: Mapping[str, object], key: str) -> list[str]:
    value = metadata.get(key, ())
    if isinstance(value, list | tuple):
        return [str(item) for item in value]
    return []


def _coerce_row_value(value: object) -> str | int | float | bytes | None:
    """Coerce a JSON value to the row-value union accepted by ``set_row``."""
    if isinstance(value, str | int | float | bytes) or value is None:
        return value
    return str(value)


def _fill_table(builder: SdhdfBuilder, path: str, values: Mapping[str, object]) -> None:
    """Fill ``path``'s row with the subset of ``values`` that are known fields.

    Unknown keys are ignored (the schema, via the document's field list, is
    the source of truth) and system sentinel values are skipped.
    """
    node = builder.document.find(path)
    if not isinstance(node, DatasetNode):
        return
    known = {field.name for field in node.fields or ()}
    row = {
        key: _coerce_row_value(value)
        for key, value in values.items()
        if key in known and value != _SYSTEM_SENTINEL
    }
    if row:
        builder.set_row(path, row)


def _beam_row(
    values: Mapping[str, object], known: set[str]
) -> dict[str, str | int | float | bytes | None]:
    """Coerce a per-beam metadata entry into a ``beam_parameters`` row."""
    return {
        key: _coerce_row_value(value)
        for key, value in values.items()
        if key in known and value != _SYSTEM_SENTINEL
    }


def _fill_beam_parameters(builder: SdhdfBuilder, metadata: Mapping[str, object]) -> None:
    """Fill the ``beam_parameters`` rows with per-beam pointing (ALT/AZ).

    Prefers ``metadata["beams"]`` — a list of per-beam dicts carrying e.g.
    ``LABEL``/``FEED_ID``/``ALT``/``AZ`` — when its length matches the
    instanced beam count. Otherwise the single ``metadata["beam"]`` group is
    merged into row 0, preserving the instanced row count.
    """
    node = builder.document.find("metadata/beam_parameters")
    if not isinstance(node, DatasetNode):
        return
    current = node.data if isinstance(node.data, np.ndarray) else None
    known = {field.name for field in node.fields or ()}
    beams = metadata.get("beams")
    if isinstance(beams, list) and beams:
        rows = [_beam_row(entry, known) for entry in beams if isinstance(entry, dict)]
        if rows and current is not None and current.shape[0] == len(rows):
            builder.set_rows("metadata/beam_parameters", rows)
            return
    values = _beam_row(_group(metadata, "beam"), known)
    if values and current is not None:
        rows = [values, *({} for _ in range(current.shape[0] - 1))]
        builder.set_rows("metadata/beam_parameters", rows)


def build_observation(
    metadata: Mapping[str, object],
    system_info: Mapping[str, str],
    *,
    schema_repository: SchemaRepositoryPort,
    version: str = "bingo-1.0",
    beams: int = 1,
    bands: int = 1,
    compression: str | None = None,
    compression_opts: int | None = None,
    band_shape: BandShape | None = None,
) -> SdhdfBuilder:
    """Build an :class:`SdhdfBuilder` initialized from ``metadata`` (an
    observation-metadata template) and ``system_info`` (live controller facts
    from :func:`collect_system_info`).

    ``beams``/``bands`` control how many ``beam_{n}``/``band_{n}`` instances
    are created, and ``primary_header.NUMBER_OF_BEAMS`` is set to ``beams`` to
    stay consistent with the instancing. ``compression`` (e.g. ``"gzip"``)
    applies the HDF5 filter to the data-array datasets. ``band_shape`` declares
    the dimensions the *data* will have (channels/polarisations/bins), so the
    file is born consistent with what will be written into it.
    """
    builder = SdhdfBuilder(
        schema_repository,
        version=version,
        beams=beams,
        bands=bands,
        compression=compression,
        compression_opts=compression_opts,
        band_shape=band_shape,
    )
    builder.fill_defaults()

    _fill_table(builder, "metadata/primary_header", _group(metadata, "project"))
    _fill_table(builder, "metadata/primary_header", _group(metadata, "observation"))
    _fill_table(builder, "metadata/primary_header", {"NUMBER_OF_BEAMS": beams})
    _fill_table(builder, "configuration/instrument_configuration", _group(metadata, "instrument"))
    _fill_table(builder, "configuration/receiver_configuration", _group(metadata, "receiver"))
    _fill_table(builder, "configuration/telescope_configuration", _group(metadata, "telescope"))
    _fill_table(builder, "configuration/controller_configuration", _group(metadata, "controller"))
    _fill_table(builder, "configuration/controller_configuration", system_info)
    _fill_table(builder, "beam_0/metadata/band_parameters", _group(metadata, "band"))
    _fill_beam_parameters(builder, metadata)

    python_libs = _sequence(metadata, "other_python_libraries")
    c_libs = _sequence(metadata, "other_c_libraries")
    builder.set_other_libraries(python=python_libs, c=c_libs)

    return builder


def init_observation(
    path: str | Path,
    *,
    metadata_path: str | Path | None = None,
    metadata: Mapping[str, object] | None = None,
    schema_repository: SchemaRepositoryPort,
    writer: StorageWriterPort,
    version: str = "bingo-1.0",
    beams: int = 1,
    bands: int = 1,
    include_system: bool = True,
    compression: str | None = None,
    compression_opts: int | None = None,
    band_shape: BandShape | None = None,
) -> None:
    """Create an SDHDF file at ``path`` from an observation-metadata template.

    Provide exactly one of ``metadata_path`` (path to a JSON template) or
    ``metadata`` (a dict). When ``include_system`` is true (default), live
    controller facts are collected with :func:`collect_system_info` and merged
    into the controller row. ``compression`` (e.g. ``"gzip"``) applies the
    HDF5 filter to the data-array datasets. ``band_shape`` declares the data
    dimensions the recording will produce (see :class:`BandShape`).
    """
    if metadata is None:
        if metadata_path is None:
            raise ValueError("provide metadata_path or metadata")
        metadata = load_observation_metadata(metadata_path)
    system_info = collect_system_info() if include_system else {}
    builder = build_observation(
        metadata,
        system_info,
        schema_repository=schema_repository,
        version=version,
        beams=beams,
        bands=bands,
        compression=compression,
        compression_opts=compression_opts,
        band_shape=band_shape,
    )
    builder.write(path, writer=writer)
