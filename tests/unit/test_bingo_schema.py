"""tests/unit/test_bingo_schema.py

Unit tests for the BINGO SDHDF schema variant (``bingo-1.0``): BINGO defaults,
extended/replaced tables, structural identity with the base v4.0 schema, and
generator reproducibility (no schema drift).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.domain import GroupSchema, SdhdfSchema

_BINGO = "bingo-1.0"


@pytest.fixture
def repository(schemas_dir: Path) -> JsonSchemaRepository:
    return JsonSchemaRepository(schemas_dir)


@pytest.fixture
def bingo(repository: JsonSchemaRepository) -> SdhdfSchema:
    return repository.get(_BINGO)


@pytest.fixture
def base(repository: JsonSchemaRepository) -> SdhdfSchema:
    return repository.get("4.0")


def _load_tool(tools_dir: Path) -> ModuleType:
    path = tools_dir / "generate_bingo_schema.py"
    spec = importlib.util.spec_from_file_location("generate_bingo_schema", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tree_summary(schema: SdhdfSchema) -> dict[str, tuple[str, str]]:
    """Map every group/dataset path to its (kind, sdhdf_class)."""
    summary: dict[str, tuple[str, str]] = {}

    def walk(node: GroupSchema, path: str) -> None:
        summary[path] = (node.kind, node.sdhdf_class)
        for name, child in node.groups.items():
            walk(child, f"{path}/{name}")
        for name, dataset in node.datasets.items():
            summary[f"{path}/{name}"] = (dataset.kind, dataset.sdhdf_class)

    walk(schema.root, "")
    return summary


def test_bingo_version_registered(repository: JsonSchemaRepository) -> None:
    assert _BINGO in repository.available_versions()
    assert isinstance(repository.get(_BINGO), SdhdfSchema)


def test_bingo_top_level_fields(bingo: SdhdfSchema) -> None:
    assert bingo.version == _BINGO
    assert bingo.header_definition == "SDHDF"
    assert bingo.file_format == "HDF"
    assert bingo.file_format_version == "5.0"


def test_primary_header_bingo_defaults(bingo: SdhdfSchema) -> None:
    header = bingo.root.group("metadata").dataset("primary_header")
    expected = {
        "INSTRUMENT": "BINGO",
        "OBSERVER": "BINGO",
        "PROJECT_ID": "BINGO",
        "RECEIVER": "BINGO",
        "TELESCOPE": "BINGO",
        "OBSERVATION_TYPE": "SCAN",
        "CALIBRATION_MODE": "ON",
        "NUMBER_OF_BEAMS": "28",
    }
    for name, default in expected.items():
        assert header.field(name).default == default


def test_beam_parameters_bingo_extensions(bingo: SdhdfSchema) -> None:
    beam_parameters = bingo.root.group("metadata").dataset("beam_parameters")
    # one band by default: BINGO runs a single receiver + backend (review
    # 2026-09-14); more bands are valid when other receivers/backends are added
    assert beam_parameters.field("NUMBER_OF_BANDS").default == "1"
    feed_id = beam_parameters.field("FEED_ID")
    assert feed_id.dtype == "|S4"
    beam_fwhm = beam_parameters.field("BEAM_FWHM")
    assert beam_fwhm.dtype == "float64"
    assert beam_fwhm.unit == "arcmin"


def test_band_parameters_bingo_defaults(bingo: SdhdfSchema) -> None:
    band_parameters = bingo.root.group("beam").group("metadata").dataset("band_parameters")
    expected = {
        "CENTRE_FREQUENCY": "1120.0",
        "LOW_FREQUENCY": "980.0",
        "HIGH_FREQUENCY": "1260.0",
        # channels in band = spectral channels (SDHDF v4.0 semantics)
        "NUMBER_OF_CHANNELS": "1500",
        "NUMBER_OF_POLARISATIONS": "2",
        # correlator products: each feed's linear pols against a reference chain
        "POLARISATION_TYPE": "XRYR",
        "REQUESTED_INTEGRATION_TIME": "1.0",
        "NUMBER_OF_BINS": "1",
    }
    for name, default in expected.items():
        assert band_parameters.field(name).default == default
    channel_width = band_parameters.field("CHANNEL_WIDTH")
    assert channel_width.unit == "kHz"
    assert channel_width.dtype == "float64"


def test_calibrator_band_parameters_match(bingo: SdhdfSchema) -> None:
    band = bingo.root.group("beam").group("metadata").dataset("band_parameters")
    calibrator = bingo.root.group("beam").group("metadata").dataset("calibrator_band_parameters")
    assert [f.name for f in calibrator.fields or ()] == [f.name for f in band.fields or ()]
    assert calibrator.field("CENTRE_FREQUENCY").default == "1120.0"
    assert calibrator.field("CHANNEL_WIDTH").unit == "kHz"


@pytest.mark.parametrize(
    ("dataset_name", "expected_fields"),
    [
        (
            "telescope_configuration",
            ["TELESCOPE_TYPE", "APERTURE", "MOUNT_TYPE", "FOCAL_PLANE_FEEDS"],
        ),
        (
            "receiver_configuration",
            [
                "RECEIVER_NAME",
                "RECEIVER_TEMPERATURE",
                "NOISE_DIODE_TEMPERATURE",
                "NUMBER_OF_FEEDS",
                "NUMBER_OF_POLARISATIONS",
                "DIAGRAM_FILE",
                "DIAGRAM_HASH",
            ],
        ),
        (
            "instrument_configuration",
            [
                "NAME",
                "MODEL",
                "SN",
                "BITSTREAM_NAME",
                "BITSTREAM_HASH",
                "CONNECTION_TYPE",
                "CORRELATOR_TYPE",
                # FFT_LENGTH is the single spectral-channel field for BINGO
                "FFT_LENGTH",
                "CHANNEL_BANDWIDTH",
                "DUMP_TIME",
            ],
        ),
        (
            "controller_configuration",
            [
                "IP",
                "MAC",
                "HOSTNAME",
                "USER",
                "OS",
                "CPU",
                "KERNEL",
                "PYTHON",
                "GCC",
                "ACQUISITION_SOFTWARE_NAME",
                "ACQUISITION_SOFTWARE_VERSION",
                "ACQUISITION_SOFTWARE_HASH",
                "HDF_VERSION",
                "ASTROPY_VERSION",
                "NUMPY_VERSION",
                "OTHER_PYTHON_LIBRARIES",
                "OTHER_C_LIBRARIES",
            ],
        ),
    ],
)
def test_configuration_tables_replaced(
    bingo: SdhdfSchema, dataset_name: str, expected_fields: list[str]
) -> None:
    dataset = bingo.root.group("configuration").dataset(dataset_name)
    names = [field.name for field in dataset.fields or ()]
    assert "0" not in names
    assert names == expected_fields


def test_backend_bitstream_and_connection(bingo: SdhdfSchema) -> None:
    instrument = bingo.root.group("configuration").dataset("instrument_configuration")
    assert instrument.field("BITSTREAM_NAME").dtype == "|S64"
    assert instrument.field("BITSTREAM_HASH").dtype == "|S64"
    assert instrument.field("BITSTREAM_HASH").description == "SHA256 hash of the bitstream file"
    assert instrument.field("CONNECTION_TYPE").dtype == "|S16"
    assert instrument.field("SN").dtype == "|S32"


def test_backend_model_and_connection_enums(bingo: SdhdfSchema) -> None:
    instrument = bingo.root.group("configuration").dataset("instrument_configuration")
    assert instrument.field("MODEL").values == ("Skarab", "USRP", "Callisto", "SDR", "Other")
    assert instrument.field("CONNECTION_TYPE").values == (
        "1GbE",
        "10GbE",
        "40GbE",
        "USB",
        "SERIAL",
        "PCIe",
        "Other",
    )
    # free-form fields carry no enum
    assert instrument.field("BITSTREAM_NAME").values is None
    assert instrument.field("SN").values is None


def test_receiver_diagram_contract(bingo: SdhdfSchema) -> None:
    receiver = bingo.root.group("configuration").dataset("receiver_configuration")
    assert receiver.field("DIAGRAM_FILE").dtype == "|S128"
    assert receiver.field("DIAGRAM_HASH").dtype == "|S64"


def test_primary_header_project_fields(bingo: SdhdfSchema) -> None:
    header = bingo.root.group("metadata").dataset("primary_header")
    for name in ("PROJECT_ID", "REAL_USER", "PROJECT_NAME", "PROJECT_DESCRIPTION", "PROJECT_PI"):
        assert header.field(name).name == name
    assert header.field("REAL_USER").dtype == "|S32"
    assert header.field("PROJECT_DESCRIPTION").dtype == "|S256"


def test_observation_parameters_replaced(bingo: SdhdfSchema) -> None:
    observation = (
        bingo.root.group("beam").group("band").group("metadata").dataset("observation_parameters")
    )
    names = [field.name for field in observation.fields or ()]
    assert "0" not in names
    assert names == ["UTC", "INTEGRATION_TIME", "SYSTEM_TEMPERATURE"]


# BINGO-specific datasets added on top of the v4.0 tree.
_BINGO_ONLY_PATHS = {
    "/configuration/controller_configuration",
    # the per-integration time axis (seconds since UTC_START): v4.0 names the
    # time dimension but carries no scale for it (see docs/adr/0011)
    "/beam/band/astronomy_data/time",
    "/beam/band/calibrator_data/time",
}


def test_structure_is_identical_to_base(bingo: SdhdfSchema, base: SdhdfSchema) -> None:
    bingo_summary = _tree_summary(bingo)
    base_summary = _tree_summary(base)
    for path in _BINGO_ONLY_PATHS:
        assert path in bingo_summary, f"expected BINGO-only path {path}"
        del bingo_summary[path]
    assert bingo_summary == base_summary


def test_data_contracts_inherited(bingo: SdhdfSchema, base: SdhdfSchema) -> None:
    for group_path in (
        "beam/band/astronomy_data",
        "beam/band/calibrator_data",
    ):
        bingo_group = bingo.root
        base_group = base.root
        for part in group_path.split("/"):
            bingo_group = bingo_group.group(part)
            base_group = base_group.group(part)
        # the only BINGO addition is the time scale
        assert set(bingo_group.datasets) - set(base_group.datasets) == {"time"}
        for dataset_name in base_group.datasets:
            assert (
                bingo_group.dataset(dataset_name).sdhdf_class
                == base_group.dataset(dataset_name).sdhdf_class
            )
            assert (
                bingo_group.dataset(dataset_name).dimension_labels
                == base_group.dataset(dataset_name).dimension_labels
            )


def test_time_scale_is_declared(bingo: SdhdfSchema) -> None:
    """The time axis carries MJD values, one per integration (ADR-0011)."""
    for group_path in ("beam/band/astronomy_data", "beam/band/calibrator_data"):
        group = bingo.root
        for part in group_path.split("/"):
            group = group.group(part)
        time_axis = group.dataset("time")
        assert time_axis.sdhdf_class == "sdhdf_timestamp"
        assert time_axis.dtype == "float64"
        # seconds since UTC_START: a float64 MJD cannot resolve a sub-second
        # cadence monotonically (ADR-0011)
        assert time_axis.unit == "s"
        assert time_axis.attributes["UNIT"].default == "s"
        assert time_axis.attributes["EPOCH"].default == "UTC_START"
        assert time_axis.attributes["TIME_SYSTEM"].default == "UTC"
        assert time_axis.dimension_labels == ("time",)
        assert time_axis.layout is not None and time_axis.layout.resizable


def test_growable_datasets_are_declared_resizable(bingo: SdhdfSchema) -> None:
    """A session appends to these; a contiguous dataset cannot grow."""
    metadata = bingo.root.group("metadata")
    for name in ("history", "software_versions"):
        layout = metadata.dataset(name).layout
        assert layout is not None and layout.resizable
    waterfall = bingo.root.group("beam").group("band").group("astronomy_data").dataset("data")
    assert waterfall.layout is not None
    assert waterfall.layout.maxshape == (None, None, None, None)
    assert waterfall.layout.chunks == (1, 2, 1024, 1)


def test_observation_status_is_declared(bingo: SdhdfSchema) -> None:
    header = bingo.root.group("metadata").dataset("primary_header")
    status = header.field("OBSERVATION_STATUS")
    assert status.default == "open"
    assert status.values == ("open", "closed", "aborted")


def test_history_and_software_versions_unchanged(bingo: SdhdfSchema, base: SdhdfSchema) -> None:
    for name in ("history", "software_versions", "schedule"):
        bingo_ds = bingo.root.group("metadata").dataset(name)
        base_ds = base.root.group("metadata").dataset(name)
        assert [f.name for f in bingo_ds.fields or ()] == [f.name for f in base_ds.fields or ()]


def test_generated_schema_is_reproducible(schemas_dir: Path) -> None:
    tools_dir = schemas_dir.parent / "tools"
    tool = _load_tool(tools_dir)
    base_data = json.loads((schemas_dir / "sdhdf_v4.0.json").read_text())
    derived = dict(base_data)
    tool._apply(derived)
    committed = json.loads((schemas_dir / "bingo_sdhdf_v1.0.json").read_text())
    assert derived == committed
