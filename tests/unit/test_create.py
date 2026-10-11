"""tests/unit/test_create.py

Unit tests for schema-driven document building and the SdhdfBuilder
(no file I/O).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import importlib.metadata
from pathlib import Path

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.domain.data_model import DatasetNode, GroupNode


@pytest.fixture
def repository(schemas_dir: Path) -> JsonSchemaRepository:
    return JsonSchemaRepository(schemas_dir)


def test_build_document_tree_structure(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0")
    document = builder.document
    assert document.version == "bingo-1.0"
    beam = document.find("beam_0")
    assert isinstance(beam, GroupNode)
    assert beam.sdhdf_class == "sdhdf_beam"
    assert set(beam.groups) == {"band_0", "metadata"}
    controller = document.find("configuration/controller_configuration")
    assert isinstance(controller, DatasetNode)
    assert controller.fields is not None
    names = [field.name for field in controller.fields]
    assert "IP" in names and "OTHER_PYTHON_LIBRARIES" in names


def test_build_document_instantiates_beams_and_bands(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0", beams=2, bands=2)
    document = builder.document
    assert set(document.root.groups) >= {"beam_0", "beam_1"}
    beam = document.root.group("beam_0")
    assert set(beam.groups) >= {"band_0", "band_1"}


def test_fill_defaults_rows(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0", beams=2, bands=2)
    builder.fill_defaults()
    primary = builder.document.find("metadata/primary_header")
    assert isinstance(primary, DatasetNode)
    assert primary.shape == (1,)
    assert primary.data is not None and primary.data["INSTRUMENT"][0] == b"BINGO"
    band_parameters = builder.document.find("beam_0/metadata/band_parameters")
    assert isinstance(band_parameters, DatasetNode)
    assert band_parameters.shape == (2,)
    assert band_parameters.data is not None
    assert band_parameters.data["NUMBER_OF_CHANNELS"][0] == 1500
    beam_parameters = builder.document.find("metadata/beam_parameters")
    assert isinstance(beam_parameters, DatasetNode)
    assert beam_parameters.shape == (2,)


def test_set_rows_merges_existing_rows(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0")
    builder.set_row("configuration/controller_configuration", {"IP": "10.0.0.1"})
    builder.set_row("configuration/controller_configuration", {"MAC": "aa:bb:cc:dd:ee:ff"})
    controller = builder.document.find("configuration/controller_configuration")
    assert isinstance(controller, DatasetNode)
    assert controller.data is not None
    assert controller.data["IP"][0] == b"10.0.0.1"
    assert controller.data["MAC"][0] == b"aa:bb:cc:dd:ee:ff"


def test_set_rows_unknown_field_raises(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0")
    with pytest.raises(ValueError, match="has no field"):
        builder.set_row("configuration/controller_configuration", {"NOT_A_FIELD": "x"})


def test_set_rows_on_non_table_raises(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0")
    with pytest.raises(ValueError, match="not a table"):
        builder.set_row("beam_0/band_0/astronomy_data/data", {"x": 1})


def test_set_other_libraries_uses_resolver(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0")
    builder.set_other_libraries(
        python=["numpy"],
        c=["hdf5"],
        config={"c": {"hdf5": "1.14.3"}},
    )
    controller = builder.document.find("configuration/controller_configuration")
    assert isinstance(controller, DatasetNode)
    assert controller.data is not None
    expected = f"numpy={importlib.metadata.version('numpy')}"
    assert controller.data["OTHER_PYTHON_LIBRARIES"][0] == expected.encode()
    assert controller.data["OTHER_C_LIBRARIES"][0] == b"hdf5=1.14.3"


def test_materialize_arrays_sets_dtype_and_shape(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0")
    data = builder.document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(data, DatasetNode)
    # the dtype is the schema's (single source of truth), the shape is derived
    # from band_parameters
    assert data.dtype == "float32" and data.shape == ()
    builder._materialize_arrays()
    assert data.dtype == "float32"
    assert data.shape == (1, 2, 1500, 1)
    frequency = builder.document.find("beam_0/band_0/astronomy_data/frequency")
    assert isinstance(frequency, DatasetNode)
    assert frequency.shape == (1, 1500)
    time_axis = builder.document.find("beam_0/band_0/astronomy_data/time")
    assert isinstance(time_axis, DatasetNode)
    assert time_axis.dtype == "float64"
    assert time_axis.shape == (1,)


def test_set_table_data_on_non_table_raises(repository: JsonSchemaRepository) -> None:
    builder = SdhdfBuilder(repository, "bingo-1.0")
    data = builder.document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(data, DatasetNode)
    with pytest.raises(ValueError, match="is not a table dataset"):
        builder._set_table_data(data, [])


def test_default_array_shape_for_data_classes() -> None:
    from bingo_sdhdf.application.create import _default_array_shape

    params = {"integrations": 2, "polarisations": 2, "channels": 4, "bins": 8}
    assert _default_array_shape("sdhdf_frequency", params) == (2, 4)
    assert _default_array_shape("sdhdf_waterfall", params) == (2, 2, 4, 8)
    assert _default_array_shape("sdhdf_flags", params) == (2, 2, 4, 8)
    assert _default_array_shape("sdhdf_weights", params) == (2, 2, 4, 8)


def test_band_shape_params_fallback_without_band_parameters() -> None:
    from bingo_sdhdf.application.create import _band_shape_params
    from bingo_sdhdf.domain.schema_model import GroupSchema, SdhdfSchema

    schema = SdhdfSchema(
        version="test-1.0",
        header_definition="SDHDF",
        file_format="HDF5",
        file_format_version="4.0",
        root=GroupSchema(name="root", sdhdf_class="sdhdf_file", description="root"),
    )
    assert _band_shape_params(schema) == {
        "integrations": 1,
        "polarisations": 1,
        "channels": 1,
        "bins": 1,
    }


def test_int_default_missing_field_returns_zero() -> None:
    from bingo_sdhdf.application.create import _int_default
    from bingo_sdhdf.domain.schema_model import DatasetSchema

    dataset = DatasetSchema(name="bp", sdhdf_class="sdhdf_table", fields=())
    assert _int_default(dataset, "NOT_A_FIELD") == 0


def test_int_default_none_default_returns_zero() -> None:
    from bingo_sdhdf.application.create import _int_default
    from bingo_sdhdf.domain.schema_model import DatasetSchema, FieldSchema

    dataset = DatasetSchema(
        name="bp",
        sdhdf_class="sdhdf_table",
        fields=(FieldSchema(name="N", dtype="int64", default=None),),
    )
    assert _int_default(dataset, "N") == 0
