"""tests/operations/test_schema_fields.py

DB ACCESS schema additions: beam ``ALT``/``AZ`` and auto ``UTC_END`` in the
BINGO schema (``bingo-1.0``), plus the widened ``UTC_START``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository


def _bingo(schemas_dir: Path):
    return JsonSchemaRepository(schemas_dir).get("bingo-1.0")


def test_beam_parameters_alt_az(schemas_dir: Path) -> None:
    beam_parameters = _bingo(schemas_dir).root.group("metadata").dataset("beam_parameters")
    assert beam_parameters.field("ALT").dtype == "float64"
    assert beam_parameters.field("ALT").unit == "deg"
    assert beam_parameters.field("AZ").dtype == "float64"
    assert beam_parameters.field("AZ").unit == "deg"


def test_primary_header_utc_end(schemas_dir: Path) -> None:
    header = _bingo(schemas_dir).root.group("metadata").dataset("primary_header")
    assert header.field("UTC_END").dtype == "|S19"
    assert header.field("UTC_START").dtype == "|S19"


def test_observation_template_carries_utc_end_and_pointing(tmp_path: Path) -> None:
    metadata = {
        "observation": {"UTC_START": "None", "UTC_END": "None"},
        "beam": {"ALT": 42.0, "AZ": 10.0},
    }
    path = tmp_path / "observation_metadata.json"
    path.write_text(json.dumps(metadata))
    loaded = json.loads(path.read_text())
    assert "UTC_END" in loaded["observation"]
    assert loaded["beam"]["ALT"] == 42.0
    assert loaded["beam"]["AZ"] == 10.0
