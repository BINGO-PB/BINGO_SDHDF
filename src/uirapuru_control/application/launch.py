"""src/uirapuru_control/application/launch.py

Builds the acquisition payload (Fase 5): maps an :class:`AcquisitionSpec`
onto the configuration sections/command line understood by the Uirapuru apps
(``uirapuru_acquire`` / ``uirapuru_record``), renders a TOML payload and
renders the record CLI arguments. The launchers (local/SSH) consume this
module, keeping the exact flags in one place.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from uirapuru_control.domain.models import AcquisitionSpec

ACQUIRE_SCRIPT_REL = Path("uirapuru_acquire/uirapuru_acquire.py")
RECORD_SCRIPT_REL = Path("uirapuru_record/uirapuru_record.py")
ORCHESTRATOR_SCRIPT_REL = Path("uirapuru_orchestrator/uirapuru_orchestrator.py")


def payload_sections(spec: AcquisitionSpec) -> dict[str, dict[str, object]]:
    """Map an AcquisitionSpec onto the Uirapuru app config sections.

    Sections mirror the ones the apps parse (``uirapuru_acquire`` /
    ``uirapuru_record`` TOML loaders) so a rendered payload round-trips with
    their ``load_config`` parsers.
    """
    return {
        "acquire": {
            "mode": spec.mode,
            "transport": spec.transport,
            "nchannels": spec.nchannels,
        },
        "record": {
            "transport": spec.transport,
            "unix_socket": spec.unix_socket,
            "nchannels": spec.nchannels,
            "duration": spec.duration_s,
            "flush_interval": spec.flush_interval,
            "compression": spec.compression,
        },
    }


def _format_value(value: object) -> str:
    """Format a scalar/list for the TOML subset used by the Uirapuru apps."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, int | float):
        return str(value)
    if isinstance(value, list | tuple):
        items = ", ".join(_format_value(item) for item in value)
        return f"[{items}]"
    raise TypeError(f"unsupported TOML value: {value!r}")


def render_payload_toml(payload: Mapping[str, Mapping[str, object]]) -> str:
    """Render a payload into the TOML subset parsed by the Uirapuru apps."""
    lines: list[str] = []
    for section, values in payload.items():
        lines.append(f"[{section}]")
        for key, value in values.items():
            if value is None:
                continue
            lines.append(f"{key} = {_format_value(value)}")
        lines.append("")
    return "\n".join(lines)


def build_record_args(
    spec: AcquisitionSpec,
    *,
    python: str,
    script: Path,
    metadata_path: Path,
    db_url: str | None = None,
) -> list[str]:
    """Build the ``uirapuru_record`` CLI arguments for ``spec``."""
    args = [
        python,
        str(script),
        "--output",
        spec.output_path,
        "--metadata",
        str(metadata_path),
    ]
    if spec.transport == "unix":
        args += ["--transport", "unix", "--unix-socket", spec.unix_socket]
    if spec.duration_s and spec.duration_s > 0:
        args += ["--duration", str(spec.duration_s)]
    args += ["--nchannels", str(spec.nchannels)]
    if spec.flush_interval is not None:
        args += ["--flush-interval", str(spec.flush_interval)]
    if spec.compression:
        args += ["--compression", spec.compression]
    if db_url:
        args += ["--db-url", db_url]
    return args


def write_metadata(spec: AcquisitionSpec, output_path: Path) -> Path:
    """Write ``spec.metadata`` next to the output SDHDF file.

    Returns the metadata JSON path consumed by ``uirapuru_record --metadata``.
    """
    metadata = output_path.with_suffix(".metadata.json")
    metadata.write_text(json.dumps(spec.metadata or {}, indent=2))
    return metadata
