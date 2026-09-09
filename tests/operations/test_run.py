"""tests/operations/test_run.py

The ``run`` use case end-to-end: an observation-settings folder becomes an
empty SDHDF file with metadata (ALT/AZ, auto ``UTC_END``, SHA-256 hashes)
and, when a registry is provided, the observation is opened/closed in the
catalog with its products registered.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bingo_sdhdf import factory as sdhdf_factory
from bingo_sdhdf_files.adapters.postgres import PostgresObservationRegistry
from bingo_sdhdf_files.adapters.sdhdf import BingoSdhdfFileCreator
from bingo_sdhdf_files.application.run import run_observation


def test_run_creates_valid_file_without_registry(observation_folder: Path, tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    result = run_observation(
        folder=observation_folder,
        output=output,
        file_creator=BingoSdhdfFileCreator(),
        beams=2,
        bands=1,
    )
    assert result.registered is False
    assert result.hashes["bitstream.bin"]
    assert result.hashes["diagram.png"]
    assert output.is_file()
    assert sdhdf_factory.validate_sdhdf(output, version="bingo-1.0").ok


def test_run_records_utc_end_and_pointing(observation_folder: Path, tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    run_observation(
        folder=observation_folder,
        output=output,
        file_creator=BingoSdhdfFileCreator(),
        beams=2,
        bands=1,
    )
    document = sdhdf_factory.read_sdhdf(output, lazy=False)
    header = document.find("metadata/primary_header")
    utc_end = header.data["UTC_END"][0].decode()
    assert utc_end and utc_end != "None"
    beam_parameters = document.find("metadata/beam_parameters")
    # ALT/AZ are per-beam: row 0 and row 1 carry their own pointing.
    assert float(beam_parameters.data["ALT"][0]) == 42.0
    assert float(beam_parameters.data["AZ"][0]) == 10.0
    assert float(beam_parameters.data["ALT"][1]) == 43.0
    assert float(beam_parameters.data["AZ"][1]) == 11.0


def test_run_registers_observation_and_products_without_credentials(
    observation_folder: Path, tmp_path: Path
) -> None:
    registry = PostgresObservationRegistry(f"sqlite:///{tmp_path / 'catalog.db'}")
    registry.initialize()
    output = tmp_path / "obs.hdf"
    result = run_observation(
        folder=observation_folder,
        output=output,
        file_creator=BingoSdhdfFileCreator(),
        registry=registry,
        beams=2,
        bands=1,
    )
    assert result.registered is True
    assert result.observation_id is not None
    closed = next(obs for obs in registry.list_observations() if obs.name == "obs-night01")
    assert closed.date_end is not None
    assert closed.products
    assert "obs.hdf" in closed.products
    assert "bitstream.bin" in closed.products
    assert "diagram.png" in closed.products
    # the observer name is recorded from the metadata, no login required
    assert closed.observer == "alice"


def test_run_observer_from_machine_identity(observation_folder: Path, tmp_path: Path) -> None:
    registry = PostgresObservationRegistry(f"sqlite:///{tmp_path / 'catalog.db'}")
    registry.initialize()
    output = tmp_path / "obs.hdf"
    run_observation(
        folder=observation_folder,
        output=output,
        file_creator=BingoSdhdfFileCreator(),
        registry=registry,
        observer="machine-user",
        beams=2,
        bands=1,
    )
    closed = next(obs for obs in registry.list_observations() if obs.name == "obs-night01")
    # the explicit observer (OS machine user) overrides the metadata value
    assert closed.observer == "machine-user"


def test_run_missing_folder_raises(tmp_path: Path) -> None:
    with pytest.raises(NotADirectoryError):
        run_observation(
            folder=tmp_path / "missing",
            output=tmp_path / "obs.hdf",
            file_creator=BingoSdhdfFileCreator(),
        )


def test_run_missing_metadata_raises(tmp_path: Path) -> None:
    folder = tmp_path / "obs-empty"
    folder.mkdir()
    with pytest.raises(FileNotFoundError):
        run_observation(
            folder=folder,
            output=tmp_path / "obs.hdf",
            file_creator=BingoSdhdfFileCreator(),
        )
