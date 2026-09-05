"""tests/control/unit/test_control_launch.py

Launch payload (Fase 5): mapping AcquisitionSpec -> Uirapuru app sections,
TOML rendering that round-trips with the real ``uirapuru_record`` parser,
and record CLI argument building.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path

import uirapuru_record.config as record_config

from uirapuru_control.application.launch import (
    build_record_args,
    payload_sections,
    render_payload_toml,
    write_metadata,
)
from uirapuru_control.domain.models import ObservationRequest, build_acquisition_spec


def test_payload_sections_render_and_roundtrip(tmp_path: Path) -> None:
    spec = build_acquisition_spec(
        ObservationRequest(
            name="obs-p", duration_s=2.0, nchannels=64, mode="bram", transport="unix"
        ),
        output_path="/tmp/o.hdf",
    )
    payload = payload_sections(spec)
    assert payload["acquire"]["mode"] == "bram"
    assert payload["record"]["transport"] == "unix"
    assert payload["record"]["duration"] == 2.0

    text = render_payload_toml(payload)
    path = tmp_path / "payload.toml"
    path.write_text(text)

    parsed = record_config.load_config(path)
    assert parsed["acquire"]["mode"] == "bram"
    assert parsed["record"]["transport"] == "unix"
    assert parsed["record"]["duration"] == 2.0
    assert parsed["record"]["nchannels"] == 64


def test_build_record_args() -> None:
    spec = build_acquisition_spec(
        ObservationRequest(
            name="r", duration_s=5.0, nchannels=128, compression="gzip", flush_interval=10
        ),
        output_path="/tmp/r.hdf",
    )
    script = Path("/repo/uirapuru_record.py")
    args = build_record_args(
        spec,
        python="py",
        script=script,
        metadata_path=Path("/tmp/r.metadata.json"),
        db_url="sqlite:///catalog.db",
    )
    assert args[0] == "py"
    assert args[1] == str(script)
    assert "--output" in args and "/tmp/r.hdf" in args
    assert "--metadata" in args and "/tmp/r.metadata.json" in args
    assert "--duration" in args and "5.0" in args
    assert "--nchannels" in args and "128" in args
    assert "--compression" in args and "gzip" in args
    assert "--flush-interval" in args and "10" in args
    assert "--db-url" in args


def test_write_metadata(tmp_path: Path) -> None:
    spec = build_acquisition_spec(
        ObservationRequest(name="m", metadata={"a": 1}),
        output_path=str(tmp_path / "obs.hdf"),
    )
    path = write_metadata(spec, tmp_path / "obs.hdf")
    assert path.name == "obs.metadata.json"
    assert json.loads(path.read_text()) == {"a": 1}
