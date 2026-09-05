"""tests/unit/test_file_metadata.py

Auto-stamped primary-header metadata: ``FILE_CREATED`` (UTC file creation
time) and ``FILE_SIZE`` (bytes), plus the acquisition start ``UTC_START``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

from bingo_sdhdf import factory as sdhdf_factory


def _metadata() -> dict[str, object]:
    return {
        "project": {"REAL_USER": "t", "PROJECT_NAME": "T"},
        "observation": {"OBSERVER": "t", "UTC_START": "2026-09-01T00:00:00"},
        "instrument": {"MODEL": "Skarab"},
        "receiver": {"RECEIVER_NAME": "R1"},
        "telescope": {"TELESCOPE_TYPE": "transit"},
        "beam": {"LABEL": "beam_0"},
        "band": {"LABEL": "band_0"},
    }


def test_file_created_and_size_stamped(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    sdhdf_factory.init_observation(output, metadata=_metadata(), beams=1, bands=1)
    document = sdhdf_factory.read_sdhdf(output, lazy=False)
    header = document.find("metadata/primary_header")

    created = header.data["FILE_CREATED"][0].decode()
    assert created and created != "0"
    assert created.startswith("20")  # YYYY-MM-DD...

    file_size = int(header.data["FILE_SIZE"][0])
    assert file_size > 0
    assert file_size == output.stat().st_size


def test_utc_start_recorded(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    sdhdf_factory.init_observation(
        output,
        metadata=_metadata(),
        beams=1,
        bands=1,
    )
    document = sdhdf_factory.read_sdhdf(output, lazy=False)
    header = document.find("metadata/primary_header")
    assert header.data["UTC_START"][0].decode() == "2026-09-01T00:00:00"


def test_file_created_preserved_on_rewrite(tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    sdhdf_factory.init_observation(output, metadata=_metadata(), beams=1, bands=1)
    first = sdhdf_factory.read_sdhdf(output, lazy=False)
    created = first.find("metadata/primary_header").data["FILE_CREATED"][0]

    # read-modify-write should keep the original creation time
    sdhdf_factory.write_sdhdf(first, output)
    again = sdhdf_factory.read_sdhdf(output, lazy=False)
    assert again.find("metadata/primary_header").data["FILE_CREATED"][0] == created
