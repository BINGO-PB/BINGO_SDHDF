"""tests/operations/conftest.py

Fixtures for the Bingo Sdhdf Files test suite: a realistic observation-settings
folder (metadata JSON + bitstream/diagram assets) used by the run and CLI
tests.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

_BITSTREAM_CONTENT = b"BITSTREAM-CONTENT-v4.0"
_DIAGRAM_CONTENT = b"DIAGRAM-CONTENT-png"


def write_metadata(path: Path, **overrides: Any) -> dict[str, Any]:
    """Write an observation-metadata template and return the dict."""
    metadata: dict[str, Any] = {
        "version": "1.0",
        "description": "Test observation",
        "project": {
            "REAL_USER": "alice",
            "PROJECT_NAME": "BINGO Survey",
            "PROJECT_DESCRIPTION": "Test project",
        },
        "observation": {
            "OBSERVER": "alice",
            "OBSERVATION_TYPE": "SCAN",
            "UTC_START": "None",
        },
        "instrument": {
            "NAME": "bingo-backend-01",
            "MODEL": "USRP",
            "BITSTREAM_NAME": "bitstream.bin",
        },
        "receiver": {
            "RECEIVER_NAME": "BINGO-1",
            "DIAGRAM_FILE": "diagram.png",
        },
        "telescope": {"TELESCOPE_TYPE": "transit"},
        "beam": {"LABEL": "beam_0", "ALT": 42.0, "AZ": 10.0},
        "beams": [
            {"LABEL": "beam_0", "FEED_ID": "0", "ALT": 42.0, "AZ": 10.0},
            {"LABEL": "beam_1", "FEED_ID": "1", "ALT": 43.0, "AZ": 11.0},
        ],
        "band": {"LABEL": "band_0", "NUMBER_OF_CHANNELS": 1500},
    }
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(metadata.get(key), dict):
            metadata[key].update(value)
        else:
            metadata[key] = value
    path.write_text(json.dumps(metadata))
    return metadata


@pytest.fixture
def observation_folder(tmp_path: Path) -> Path:
    """An observation-settings folder named after the observation."""
    folder = tmp_path / "obs-night01"
    folder.mkdir()
    write_metadata(folder / "observation_metadata.json")
    (folder / "bitstream.bin").write_bytes(_BITSTREAM_CONTENT)
    (folder / "diagram.png").write_bytes(_DIAGRAM_CONTENT)
    return folder
