"""tests/control/unit/test_control_config.py

Configuration layer of uirapuru_control: defaults, TOML-file overrides, CLI
(section) overrides, unknown-key rejection and the shipped example file.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from uirapuru_control.config import Settings, load_settings

_PARTIAL = """\
[control]
verbose = true

[scheduler]
poll_interval_s = 2.0

[launcher]
kind = "ssh"
host = "acq-01.lan"

[metrics]
port = 9200

[telemetry]
socket_path = "/tmp/ctl.sock"
"""


def test_defaults_apply_when_no_file() -> None:
    settings = load_settings()
    assert settings.control.verbose is False
    assert settings.scheduler.poll_interval_s == 0.5
    assert settings.scheduler.stop_timeout_s == 30.0
    assert settings.launcher.kind == "local"
    assert settings.metrics.host == "127.0.0.1"
    assert settings.metrics.port == 9100
    assert settings.telemetry.kind == "unix"
    assert isinstance(settings, Settings)


def test_file_overrides_defaults(write_config) -> None:
    path = write_config(_PARTIAL)
    settings = load_settings(path)
    assert settings.control.verbose is True
    assert settings.scheduler.poll_interval_s == 2.0
    assert settings.launcher.kind == "ssh"
    assert settings.launcher.host == "acq-01.lan"
    # keys absent from the file keep the defaults
    assert settings.scheduler.stop_timeout_s == 30.0
    assert settings.metrics.host == "127.0.0.1"
    assert settings.metrics.port == 9200
    assert settings.telemetry.kind == "unix"
    assert settings.telemetry.socket_path == "/tmp/ctl.sock"


def test_cli_overrides_win_over_file(write_config) -> None:
    path = write_config(_PARTIAL)
    overrides = {"launcher": {"host": "acq-02.lan"}}
    settings = load_settings(path, overrides=overrides)
    assert settings.launcher.host == "acq-02.lan"
    # other file values and defaults are preserved
    assert settings.launcher.kind == "ssh"
    assert settings.metrics.port == 9200
    assert settings.scheduler.poll_interval_s == 2.0


def test_unknown_section_rejected(write_config) -> None:
    path = write_config("[bogus]\nx = 1\n")
    with pytest.raises(ValidationError):
        load_settings(path)


def test_unknown_key_rejected(write_config) -> None:
    path = write_config("[metrics]\nport = 9200\nbogus = 1\n")
    with pytest.raises(ValidationError):
        load_settings(path)


def test_invalid_enum_rejected(write_config) -> None:
    path = write_config('[launcher]\nkind = "ftp"\n')
    with pytest.raises(ValidationError):
        load_settings(path)


def test_example_config_loads(example_config: Path) -> None:
    settings = load_settings(example_config)
    assert settings.control.verbose is True
    assert settings.launcher.kind == "local"
    assert settings.metrics.port == 9100
    assert settings.telemetry.kind == "unix"
