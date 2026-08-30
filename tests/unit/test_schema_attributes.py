"""tests/unit/test_schema_attributes.py

Unit tests for the per-node attribute contract captured in the SDHDF v4.0
schema (the ``(description, unit, default)`` triplets).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.domain import SdhdfSchema


@pytest.fixture
def schema(schemas_dir: Path) -> SdhdfSchema:
    return JsonSchemaRepository(schemas_dir).get("4.0")


def _astronomy_data(schema: SdhdfSchema):
    return schema.root.group("beam").group("band").group("astronomy_data")


def test_waterfall_attributes_exclude_promoted(schema: SdhdfSchema) -> None:
    data = _astronomy_data(schema).dataset("data")
    assert "SDHDF_CLASS" not in data.attributes
    assert "SDHDF_DESCRIPTION" not in data.attributes
    assert "DIMENSION_LIST" not in data.attributes
    assert "DIMENSION_LABELS" not in data.attributes


def test_waterfall_attributes_contract(schema: SdhdfSchema) -> None:
    data = _astronomy_data(schema).dataset("data")
    unit = data.attributes["UNIT"]
    assert unit.description.startswith("Data unit")
    assert unit.default == "counts"
    assert data.attributes["DATA_TYPE"].default == "float32"
    assert data.attributes["TIME"].default == "time"
    assert data.attributes["PHASE_BIN"].default == "bin"


def test_frequency_attributes_and_labels(schema: SdhdfSchema) -> None:
    frequency = _astronomy_data(schema).dataset("frequency")
    assert frequency.unit == "MHz"
    assert frequency.dimension_labels == ("time", "frequency")
    assert frequency.attributes["FRAME"].default == "topocentric"


def test_beam_parameters_equinox_is_dataset_attribute(schema: SdhdfSchema) -> None:
    beam_parameters = schema.root.group("metadata").dataset("beam_parameters")
    equinox = beam_parameters.attributes["EQUINOX"]
    assert equinox.default == "2000"
    assert equinox.unit == "Julian year"
    field_names = [field.name for field in beam_parameters.fields or ()]
    assert "EQUINOX" not in field_names


def test_table_field_contract(schema: SdhdfSchema) -> None:
    band_parameters = schema.root.group("beam").group("metadata").dataset("band_parameters")
    centre_frequency = band_parameters.field("CENTRE_FREQUENCY")
    assert centre_frequency.unit == "MHz"
    assert centre_frequency.description == "Band centre frequency"
    assert centre_frequency.default == "0.0"


def test_placeholder_table_has_no_attributes(schema: SdhdfSchema) -> None:
    instrument = schema.root.group("configuration").dataset("instrument_configuration")
    assert instrument.attributes == {}
    placeholder = instrument.fields[0]
    assert placeholder.name == "0"
