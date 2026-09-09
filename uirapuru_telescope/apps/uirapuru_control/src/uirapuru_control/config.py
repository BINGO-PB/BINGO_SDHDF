"""uirapuru_telescope/apps/uirapuru_control/src/uirapuru_control/config.py

Typed TOML configuration for the uirapuru_control application, validated with
Pydantic. Precedence is ``defaults < TOML file < CLI overrides``; a partial
file keeps the defaults for the sections/keys it does not mention.

Sections map to the application's subsystems (control, scheduler, launcher,
metrics, telemetry) and are consumed by the CLI/composition root.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

import tomllib
from pydantic import BaseModel, ConfigDict, Field


class _FrozenModel(BaseModel):
    """Base for configuration models: immutable and strict about unknown keys."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ControlConfig(_FrozenModel):
    """Top-level control options (logging/state)."""

    log_dir: str = "/var/log/uirapuru"
    state_path: str = "/var/lib/uirapuru/control_state.json"
    pid_file: str = "/tmp/uirapuru_control.pid"
    verbose: bool = False


class SchedulerConfig(_FrozenModel):
    """Scheduler/state-machine timing and supervision policy."""

    poll_interval_s: float = 0.5
    stop_timeout_s: float = 30.0
    max_restarts: int = 3
    restart_backoff_s: float = 5.0


class LauncherConfig(_FrozenModel):
    """How the acquisition-software process is spawned (local or via SSH)."""

    kind: Literal["local", "ssh"] = "local"
    host: str = ""
    user: str = ""
    identity_file: str = ""
    remote_repo: str = ""
    record_python: str = "python3"
    acquire_python: str = "python2.7"
    connect_timeout_s: float = 10.0


class MetricsConfig(_FrozenModel):
    """HTTP metrics/monitor endpoint (started together with the scheduler)."""

    host: str = "127.0.0.1"
    port: int = 9100


class TelemetryConfig(_FrozenModel):
    """Inbound telemetry channel from the acquisition process."""

    kind: Literal["unix", "udp"] = "unix"
    socket_path: str = "/tmp/uirapuru_control_telemetry.sock"
    host: str = "127.0.0.1"
    port: int = 9101


class Settings(_FrozenModel):
    """Resolved configuration for the whole uirapuru_control application."""

    control: ControlConfig = Field(default_factory=ControlConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
    launcher: LauncherConfig = Field(default_factory=LauncherConfig)
    metrics: MetricsConfig = Field(default_factory=MetricsConfig)
    telemetry: TelemetryConfig = Field(default_factory=TelemetryConfig)


def _read_toml(path: Path) -> dict[str, Any]:
    """Read a TOML file into a plain nested dict."""
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _deep_merge(*mappings: Mapping[str, Any]) -> dict[str, Any]:
    """Deep-merge nested mappings; later sources win per key."""
    merged: dict[str, Any] = {}
    for mapping in mappings:
        for key, value in mapping.items():
            existing = merged.get(key)
            if isinstance(existing, dict) and isinstance(value, dict):
                merged[key] = _deep_merge(existing, value)
            else:
                merged[key] = value
    return merged


def load_settings(
    path: Path | None = None,
    overrides: Mapping[str, Mapping[str, Any]] | None = None,
) -> Settings:
    """Load settings as ``defaults < TOML file < CLI overrides``.

    ``overrides`` is a nested mapping of section -> key -> value, typically
    built from parsed CLI options. A missing ``path`` yields pure defaults.
    """
    file_section = _read_toml(path) if path is not None else {}
    merged = _deep_merge(Settings().model_dump(mode="json"), file_section, overrides or {})
    settings: Settings = Settings.model_validate(merged)
    return settings
