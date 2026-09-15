"""uirapuru_telescope/apps/uirapuru_control/src/uirapuru_control/domain/plan.py

Unified observation plan parsed from ``observation.toml`` (Fase 6).

The file is the single source for a whole observing session: which hosts are
involved (skarab controller machine, monitor, scheduler), which SKARAB
devices exist (bitstream, controller software, register parameters, docker),
and a series of observations (mezzanine decimation/integration/n_fft and
channels). ``load_observation_plan`` parses the TOML into validated Pydantic
models and ``build_observation_requests`` maps each observation onto the
existing control-domain :class:`ObservationRequest`.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import tomllib
from pydantic import BaseModel, ConfigDict, Field

from uirapuru_control.domain.models import ObservationRequest, SkarabConfig


class _FrozenModel(BaseModel):
    """Base for plan models: immutable and strict about unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Session(_FrozenModel):
    """Identity of an observing session: one SDHDF file for all observations."""

    name: str = "session"
    output_dir: str = ""


class ControllerHost(_FrozenModel):
    """The machine that runs the SKARAB controller software."""

    ip: str = "127.0.0.1"
    user: str = ""
    protocol: Literal["ssh", "local"] = "local"
    telemetry_port: int | None = Field(default=None, ge=0, le=65535)


class MonitorHost(_FrozenModel):
    """Where the monitor/dashboard serves and listens for telemetry."""

    ip: str = "127.0.0.1"
    tcp_bind: int = Field(default=8123, ge=0, le=65535)
    tcp_listen: int = Field(default=8321, ge=0, le=65535)


class SchedulerHost(_FrozenModel):
    """Where the scheduler (uirapuru_control) runs."""

    ip: str = "127.0.0.1"
    user: str = ""


class Hosts(_FrozenModel):
    """Host topology of a session."""

    controller: ControllerHost = Field(default_factory=ControllerHost)
    monitor: MonitorHost = Field(default_factory=MonitorHost)
    scheduler: SchedulerHost = Field(default_factory=SchedulerHost)


class SkarabDevice(_FrozenModel):
    """A SKARAB board and how it is controlled/connected."""

    mac: str = ""
    control_port: str = "1GbE"
    data_port: str = "40GbE"
    #: where the board's data comes from: the registers (``bram``) or the
    #: board emitting the INAF SPEAD stream itself (``spead``)
    source: Literal["bram", "spead"] = "spead"
    #: UDP port carrying the INAF SPEAD stream to the receiver
    spead_port: int = Field(default=9999, ge=0, le=65535)
    #: transport between the receiver and the recording client
    stream_transport: Literal["udp", "unix"] = "udp"
    bitstream: str = ""
    controller_software: str = ""
    controller_parameters: dict[str, int] = Field(default_factory=dict)
    docker: bool = False


class Mezzanine(_FrozenModel):
    """Spectrometer mezzanine settings of one observation."""

    decimation: int = Field(default=8, ge=1)
    integration: int = Field(default=1, ge=1)
    n_fft: int = Field(default=4096, ge=1)


class Channel(_FrozenModel):
    """One frequency channel band of an observation."""

    id: str = ""
    centre_frequency_mhz: float | None = Field(default=None, ge=0.0)
    bandwidth_mhz: float | None = Field(default=None, ge=0.0)


class Observation(_FrozenModel):
    """One item of the observing series."""

    id: str
    name: str = ""
    #: which load the observation looks at: ``sky`` feeds ``astronomy_data``,
    #: ``hot``/``warm``/``cold`` feed ``calibrator_data``
    mode: Literal["sky", "hot", "warm", "cold"] = "sky"
    start_date: datetime | None = None
    duration_s: float = Field(default=0.0, ge=0.0)
    end_date: datetime | None = None
    description: str = ""
    device: str = "skarab_01"
    mezzanine: Mezzanine = Field(default_factory=Mezzanine)
    channels: tuple[Channel, ...] = ()


class ObservationPlan(_FrozenModel):
    """A full observing session parsed from ``observation.toml``."""

    version: str = "1.0"
    session: Session = Field(default_factory=Session)
    hosts: Hosts = Field(default_factory=Hosts)
    devices: dict[str, SkarabDevice] = Field(default_factory=dict)
    observations: tuple[Observation, ...] = ()
    #: SDHDF metadata groups (``project``/``observation``/``instrument``/...)
    #: carried by the plan itself, replacing an external metadata JSON file
    metadata: dict[str, Any] = Field(default_factory=dict)


def load_observation_plan(path: Path) -> ObservationPlan:
    """Parse an ``observation.toml`` file into a validated plan."""
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    return parse_observation_plan(raw)


def parse_observation_plan(raw: Mapping[str, Any]) -> ObservationPlan:
    """Validate a parsed TOML dict into an :class:`ObservationPlan`.

    ``[hosts.skarab_controller]``/``[hosts.monitor]``/``[hosts.scheduler]``
    are mapped onto the typed host models; ``[devices.<name>]`` and
    ``[[observations]]`` map directly.
    """
    unknown = sorted(
        set(raw) - {"version", "session", "hosts", "devices", "observations", "metadata"}
    )
    if unknown:
        raise ValueError(f"unknown observation plan keys: {', '.join(unknown)}")
    hosts_raw = raw.get("hosts", {})
    data: dict[str, Any] = {
        "version": raw.get("version", "1.0"),
        "session": raw.get("session", {}),
        "hosts": {
            "controller": hosts_raw.get("skarab_controller", {})
            if isinstance(hosts_raw, dict)
            else {},
            "monitor": hosts_raw.get("monitor", {}) if isinstance(hosts_raw, dict) else {},
            "scheduler": hosts_raw.get("scheduler", {}) if isinstance(hosts_raw, dict) else {},
        },
        "devices": raw.get("devices", {}),
        "observations": raw.get("observations", []),
        "metadata": raw.get("metadata", {}),
    }
    plan: ObservationPlan = ObservationPlan.model_validate(data)
    return plan


def build_observation_requests(plan: ObservationPlan) -> list[ObservationRequest]:
    """Map every observation in the plan onto a control-domain request.

    Host/device/mezzanine/channel context is carried in ``metadata``; the
    FPG bitstream and controller register parameters land in
    ``request.skarab`` (register names follow the controller script).
    """
    requests: list[ObservationRequest] = []
    for obs in plan.observations:
        device = plan.devices.get(obs.device, SkarabDevice())
        channels = [channel.model_dump(mode="json", exclude_none=True) for channel in obs.channels]
        context: dict[str, Any] = {
            "session": {"version": plan.version, "device": obs.device},
            "host": {
                "controller": plan.hosts.controller.model_dump(mode="json"),
                "monitor": plan.hosts.monitor.model_dump(mode="json"),
            },
            "device": device.model_dump(mode="json", exclude_none=True),
            "mezzanine": obs.mezzanine.model_dump(mode="json"),
            "channels": channels,
            "description": obs.description,
        }
        # a plan carrying SDHDF metadata groups is the metadata source; without
        # it the session context is carried over (informational only)
        metadata = dict(plan.metadata) if plan.metadata else context
        request = ObservationRequest(
            name=obs.name or f"obs-{obs.id}",
            utc_start=obs.start_date,
            duration_s=obs.duration_s,
            mode=device.source,
            spead_port=device.spead_port,
            calibration_mode=obs.mode,
            skarab=SkarabConfig(fpg=device.bitstream, registers=dict(device.controller_parameters)),
            metadata=metadata,
        )
        requests.append(request)
    return requests
