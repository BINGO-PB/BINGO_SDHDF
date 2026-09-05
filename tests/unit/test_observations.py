"""tests/unit/test_observations.py

Unit tests for the observation-metadata template loader and dataset
initializer: system-info collection, template→table mapping, and file
creation.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.application.observations import (
    build_observation,
    collect_system_info,
    init_observation,
    load_observation_metadata,
)
from bingo_sdhdf.domain.data_model import DatasetNode
from bingo_sdhdf.factory import default_writer, read_sdhdf, validate_sdhdf

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = REPO / "refs" / "observation_metadata.json"


@pytest.fixture
def repository(schemas_dir: Path) -> JsonSchemaRepository:
    return JsonSchemaRepository(schemas_dir)


def test_load_reference_template() -> None:
    metadata = load_observation_metadata(TEMPLATE)
    assert metadata["project"]["PROJECT_NAME"] == "BINGO Survey"
    assert metadata["instrument"]["MODEL"] == "USRP"
    assert metadata["observation"]["PROJECT_ID"] == "BS-001"
    assert "numpy" in metadata["other_python_libraries"]


def test_load_observation_metadata_rejects_non_object(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(["not", "an", "object"]))
    with pytest.raises(ValueError, match="JSON object"):
        load_observation_metadata(bad)


def test_collect_system_info_controller_keys() -> None:
    info = collect_system_info()
    expected = {
        "HOSTNAME",
        "USER",
        "OS",
        "KERNEL",
        "CPU",
        "PYTHON",
        "GCC",
        "IP",
        "MAC",
        "HDF_VERSION",
        "NUMPY_VERSION",
        "ASTROPY_VERSION",
    }
    assert expected <= set(info)
    assert all(isinstance(value, str) for value in info.values())


def test_build_observation_maps_known_fields(repository: JsonSchemaRepository) -> None:
    metadata = load_observation_metadata(TEMPLATE)
    system = collect_system_info()
    builder = build_observation(metadata, system, schema_repository=repository, beams=28, bands=2)
    document = builder.document

    primary = document.find("metadata/primary_header")
    assert isinstance(primary, DatasetNode) and primary.data is not None
    assert primary.data["PROJECT_ID"][0] == b"BS-001"
    assert primary.data["PROJECT_NAME"][0] == b"BINGO Survey"
    assert primary.data["NUMBER_OF_BEAMS"][0] == 28

    instrument = document.find("configuration/instrument_configuration")
    assert instrument.data is not None
    assert instrument.data["MODEL"][0] == b"USRP"
    assert instrument.data["CONNECTION_TYPE"][0] == b"10GbE"

    controller = document.find("configuration/controller_configuration")
    assert controller.data is not None
    assert controller.data["HOSTNAME"][0] == system["HOSTNAME"].encode()
    assert controller.data["PYTHON"][0] == system["PYTHON"].encode()
    assert controller.data["OTHER_PYTHON_LIBRARIES"][0].startswith(b"numpy=")

    band_parameters = document.find("beam_0/metadata/band_parameters")
    assert band_parameters.data is not None
    assert band_parameters.data["CENTRE_FREQUENCY"][0] == 1120.0
    assert band_parameters.data["NUMBER_OF_CHANNELS"][0] == 1500


def test_build_observation_ignores_unknown_keys(repository: JsonSchemaRepository) -> None:
    metadata = {
        "project": {"PROJECT_NAME": "Test", "NOT_A_FIELD": "x"},
        "observation": {},
        "instrument": {"MODEL": "Skarab", "BOGUS": 1},
        "other_python_libraries": ["numpy"],
        "other_c_libraries": [],
    }
    builder = build_observation(metadata, {}, schema_repository=repository)
    controller = builder.document.find("configuration/controller_configuration")
    assert isinstance(controller, DatasetNode) and controller.data is not None
    # sentinel values are skipped, unknown keys are ignored, no crash
    assert builder.document.find("metadata/primary_header").data["PROJECT_NAME"][0] == b"Test"


def test_init_observation_creates_valid_file(
    repository: JsonSchemaRepository, tmp_path: Path
) -> None:
    output = tmp_path / "obs.hdf"
    init_observation(
        output,
        metadata_path=TEMPLATE,
        schema_repository=repository,
        writer=default_writer(),
        beams=28,
        bands=2,
    )
    document = read_sdhdf(output, lazy=False)
    assert document.version == "4.0"
    assert set(document.root.groups) >= {"beam_0", "beam_27"}

    report = validate_sdhdf(output, version="bingo-1.0")
    assert report.ok, report.errors

    controller = document.find("configuration/controller_configuration")
    assert isinstance(controller, DatasetNode) and controller.data is not None
    assert controller.data["HOSTNAME"][0] == collect_system_info()["HOSTNAME"].encode()


def test_init_observation_requires_metadata_source(
    repository: JsonSchemaRepository, tmp_path: Path
) -> None:
    with pytest.raises(ValueError, match="metadata_path or metadata"):
        init_observation(
            tmp_path / "x.hdf",
            schema_repository=repository,
            writer=default_writer(),
        )


def test_build_observation_per_beam_alt_az(repository: JsonSchemaRepository) -> None:
    metadata = {
        "project": {"PROJECT_NAME": "BINGO Survey"},
        "observation": {},
        "beams": [
            {"LABEL": "beam_0", "FEED_ID": "0", "ALT": 42.0, "AZ": 10.0},
            {"LABEL": "beam_1", "FEED_ID": "1", "ALT": 43.0, "AZ": 11.0},
        ],
    }
    builder = build_observation(metadata, {}, schema_repository=repository, beams=2, bands=1)
    beam_parameters = builder.document.find("metadata/beam_parameters")
    assert isinstance(beam_parameters, DatasetNode) and beam_parameters.data is not None
    assert float(beam_parameters.data["ALT"][0]) == 42.0
    assert float(beam_parameters.data["AZ"][0]) == 10.0
    assert float(beam_parameters.data["ALT"][1]) == 43.0
    assert float(beam_parameters.data["AZ"][1]) == 11.0
    assert beam_parameters.data["FEED_ID"][1] == b"1"


def test_build_observation_falls_back_to_beam_group(repository: JsonSchemaRepository) -> None:
    metadata = {
        "project": {"PROJECT_NAME": "BINGO Survey"},
        "observation": {},
        "beam": {"LABEL": "beam_0", "ALT": 42.0, "AZ": 10.0},
    }
    builder = build_observation(metadata, {}, schema_repository=repository, beams=2, bands=1)
    beam_parameters = builder.document.find("metadata/beam_parameters")
    assert isinstance(beam_parameters, DatasetNode) and beam_parameters.data is not None
    # without a ``beams`` list only row 0 gets the single beam's pointing
    assert float(beam_parameters.data["ALT"][0]) == 42.0
    assert float(beam_parameters.data["ALT"][1]) == 0.0
