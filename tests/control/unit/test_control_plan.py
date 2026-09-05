"""tests/control/unit/test_control_plan.py

Unified observation plan (Fase 6-config): parse ``examples/observation.toml``
into validated Pydantic models and map each observation onto control-domain
requests (hosts/devices/mezzanine/channels + SKARAB registers).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from uirapuru_control.domain.plan import (
    build_observation_requests,
    load_observation_plan,
    parse_observation_plan,
)


def test_example_plan_loads(repo_root: Path) -> None:
    plan = load_observation_plan(repo_root / "examples" / "observation.toml")

    assert plan.version == "1.0"
    assert plan.hosts.controller.ip == "192.168.10.1"
    assert plan.hosts.controller.user == "bingo"
    assert plan.hosts.controller.protocol == "ssh"
    assert plan.hosts.controller.telemetry_port == 1234
    assert plan.hosts.monitor.tcp_bind == 8123
    assert plan.hosts.monitor.tcp_listen == 8321
    assert plan.hosts.scheduler.ip == "127.0.0.1"

    device = plan.devices["skarab_01"]
    assert device.bitstream == "inpe_decimation8_1k_fix.fpg"
    assert device.docker is True
    assert device.controller_parameters["acc_len"] == 366210
    assert device.controller_parameters["fft_shift"] == 1023

    assert len(plan.observations) == 2
    first = plan.observations[0]
    assert first.name == "uirapuru_first_light_01"
    assert first.duration_s == 3600.0
    assert first.mezzanine.decimation == 8
    assert first.mezzanine.n_fft == 4096
    assert len(first.channels) == 3
    assert first.channels[0].centre_frequency_mhz == 980.0


def test_build_requests_from_plan(repo_root: Path) -> None:
    plan = load_observation_plan(repo_root / "examples" / "observation.toml")
    requests = build_observation_requests(plan)

    assert len(requests) == 2
    first = requests[0]
    assert first.name == "uirapuru_first_light_01"
    assert first.duration_s == 3600.0
    # SKARAB config from the device: fpg + controller registers
    assert first.skarab.fpg == "inpe_decimation8_1k_fix.fpg"
    assert first.skarab.registers["acc_len"] == 366210
    assert first.skarab.registers["fft_shift"] == 1023
    # context carried in metadata
    assert first.metadata["host"]["controller"]["ip"] == "192.168.10.1"
    assert first.metadata["device"]["docker"] is True
    assert first.metadata["mezzanine"]["n_fft"] == 4096
    assert len(first.metadata["channels"]) == 3


def test_parse_invalid_host_protocol() -> None:
    with pytest.raises(ValidationError):
        parse_observation_plan({"hosts": {"skarab_controller": {"protocol": "ftp"}}})


def test_parse_unknown_top_level_rejected() -> None:
    with pytest.raises(ValueError):
        parse_observation_plan({"bogus": 1})


def test_parse_unknown_device_field_rejected() -> None:
    with pytest.raises(ValidationError):
        parse_observation_plan({"devices": {"skarab_01": {"not_a_field": 1}}})


def test_parse_empty_plan() -> None:
    plan = parse_observation_plan({})
    assert plan.version == "1.0"
    assert plan.devices == {}
    assert plan.observations == ()
    assert build_observation_requests(plan) == []
