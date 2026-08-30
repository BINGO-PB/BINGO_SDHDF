"""tests/unit/test_schema_repository.py

Unit tests for the JSON-backed SDHDF v4.0 schema repository and domain
schema meta-model.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.adapters.json_schema.repository import DEFAULT_SCHEMAS_DIR
from bingo_sdhdf.domain import SdhdfSchema


@pytest.fixture
def repository(schemas_dir: Path) -> JsonSchemaRepository:
    return JsonSchemaRepository(schemas_dir)


def test_default_schemas_dir_resolves_and_contains_schemas() -> None:
    # the default repository (no explicit dir) must resolve to an existing
    # directory holding the structural schemas, in both source and installed
    # layouts (see _default_schemas_dir).
    assert DEFAULT_SCHEMAS_DIR.is_dir()
    assert (DEFAULT_SCHEMAS_DIR / "sdhdf_v4.0.json").is_file()
    assert (DEFAULT_SCHEMAS_DIR / "bingo_sdhdf_v1.0.json").is_file()


def test_default_repository_serves_schemas() -> None:
    repository = JsonSchemaRepository()
    assert {"4.0", "bingo-1.0"} <= set(repository.available_versions())
    assert repository.get("4.0").root.sdhdf_class == "sdhdf_file"


def test_available_versions_includes_v4(repository: JsonSchemaRepository) -> None:
    assert "4.0" in repository.available_versions()


def test_get_unknown_version_raises_key_error(repository: JsonSchemaRepository) -> None:
    with pytest.raises(KeyError):
        repository.get("99.9")


def test_v4_schema_top_level_fields(repository: JsonSchemaRepository) -> None:
    schema = repository.get("4.0")
    assert isinstance(schema, SdhdfSchema)
    assert schema.header_definition == "SDHDF"
    assert schema.file_format == "HDF"
    assert schema.root.sdhdf_class == "sdhdf_file"


def test_v4_schema_beam_is_repeatable(repository: JsonSchemaRepository) -> None:
    schema = repository.get("4.0")
    beam = schema.root.group("beam")
    assert beam.repeatable is True
    assert beam.name_pattern == r"^beam_\d+$"
    assert beam.sdhdf_class == "sdhdf_beam"


def test_v4_schema_band_nested_under_beam(repository: JsonSchemaRepository) -> None:
    schema = repository.get("4.0")
    band = schema.root.group("beam").group("band")
    assert band.sdhdf_class == "sdhdf_band"
    assert set(band.groups) == {"astronomy_data", "calibrator_data", "metadata"}


def test_v4_schema_astronomy_data_datasets(repository: JsonSchemaRepository) -> None:
    schema = repository.get("4.0")
    astronomy_data = schema.root.group("beam").group("band").group("astronomy_data")
    assert set(astronomy_data.datasets) == {"data", "flags", "frequency", "weights"}
    data = astronomy_data.dataset("data")
    assert data.sdhdf_class == "sdhdf_waterfall"
    assert data.unit == "counts"
    assert not data.is_table


def test_v4_schema_band_parameters_table_fields(repository: JsonSchemaRepository) -> None:
    schema = repository.get("4.0")
    band_parameters = schema.root.group("beam").group("metadata").dataset("band_parameters")
    assert band_parameters.is_table
    centre_frequency = band_parameters.field("CENTRE_FREQUENCY")
    assert centre_frequency.unit == "MHz"
    assert centre_frequency.dtype == "float64"
    assert centre_frequency.description == "Band centre frequency"


def test_v4_schema_missing_field_raises_key_error(repository: JsonSchemaRepository) -> None:
    schema = repository.get("4.0")
    band_parameters = schema.root.group("beam").group("metadata").dataset("band_parameters")
    with pytest.raises(KeyError):
        band_parameters.field("NOT_A_REAL_FIELD")


def test_v4_schema_primary_header_present(repository: JsonSchemaRepository) -> None:
    schema = repository.get("4.0")
    primary_header = schema.root.group("metadata").dataset("primary_header")
    assert primary_header.is_table
    telescope = primary_header.field("TELESCOPE")
    assert telescope.description == "Telescope name"
