"""tools/generate_bingo_schema.py

One-off script: derive ``schemas/bingo_sdhdf_v1.0.json`` from the base SDHDF
v4.0 schema (``schemas/sdhdf_v4.0.json``) by applying BINGO-specific defaults
and metadata extensions.

The BINGO schema inherits the full v4.0 tree and only:

- sets BINGO-typical defaults on standard fields (``primary_header``,
  ``beam_parameters``, ``band_parameters``);
- replaces the placeholder configuration and observation tables (whose only
  column in v4.0 is ``"0"``, with no contract) with real BINGO fields:
  backend (name/model/serial, bitstream, connection type), receiver
  (incl. diagram file + hash) and observation parameters;
- adds a ``controller_configuration`` table describing the acquisition
  controller (host/network, OS and toolchain, acquisition software and
  library versions);
- adds BINGO fields to ``beam_parameters`` / ``band_parameters`` and
  project metadata (real user, project) to ``primary_header``;
- adds the **per-integration time axis** (``time``, seconds since the
  observation's ``UTC_START``) next to ``frequency`` and the
  ``OBSERVATION_STATUS`` lifecycle flag, and makes the datasets a session grows
  (waterfalls, ``history``, ``software_versions``,
  ``observation_parameters``) resizable/chunked so they can be *appended* to
  instead of rewritten (see ``docs/adr/0011``).

BINGO files therefore stay valid SDHDF v4.0 while carrying BINGO metadata.
See ``docs/bingo_schema.md`` for the full proposal (status: for review).

Re-run manually if the base schema changes:

    python tools/generate_bingo_schema.py

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BASE_PATH = REPO_ROOT / "schemas" / "sdhdf_v4.0.json"
OUTPUT_PATH = REPO_ROOT / "schemas" / "bingo_sdhdf_v1.0.json"

BINGO_VERSION = "bingo-1.0"

# Paths (relative to the schema root) to the datasets the BINGO spec touches.
_PRIMARY_HEADER = ["root", "groups", "metadata", "datasets", "primary_header"]
_BEAM_PARAMETERS = ["root", "groups", "metadata", "datasets", "beam_parameters"]
_BAND_PARAMETERS = ["root", "groups", "beam", "groups", "metadata", "datasets", "band_parameters"]
_CAL_BAND_PARAMETERS = [
    "root",
    "groups",
    "beam",
    "groups",
    "metadata",
    "datasets",
    "calibrator_band_parameters",
]
_OBSERVATION_PARAMETERS = [
    "root",
    "groups",
    "beam",
    "groups",
    "band",
    "groups",
    "metadata",
    "datasets",
    "observation_parameters",
]
_CAL_OBSERVATION_PARAMETERS = [
    "root",
    "groups",
    "beam",
    "groups",
    "band",
    "groups",
    "metadata",
    "datasets",
    "calibrator_observation_parameters",
]
_TELESCOPE_CONFIGURATION = [
    "root",
    "groups",
    "configuration",
    "datasets",
    "telescope_configuration",
]
_RECEIVER_CONFIGURATION = [
    "root",
    "groups",
    "configuration",
    "datasets",
    "receiver_configuration",
]
_INSTRUMENT_CONFIGURATION = [
    "root",
    "groups",
    "configuration",
    "datasets",
    "instrument_configuration",
]
_CONFIGURATION = ["root", "groups", "configuration"]
_HISTORY = ["root", "groups", "metadata", "datasets", "history"]
_SOFTWARE_VERSIONS = ["root", "groups", "metadata", "datasets", "software_versions"]
_ASTRONOMY_DATA = ["root", "groups", "beam", "groups", "band", "groups", "astronomy_data"]
_CALIBRATOR_DATA = ["root", "groups", "beam", "groups", "band", "groups", "calibrator_data"]
_ASTRONOMY_FREQUENCY = _ASTRONOMY_DATA + ["datasets", "frequency"]
_CALIBRATOR_FREQUENCY = _CALIBRATOR_DATA + ["datasets", "frequency"]

# The per-integration time axis: SDHDF v4.0 names the axis (``TIME``) and
# carries the ``frequency`` scale, but nothing carries the *time* values, so a
# waterfall cannot be turned into a time series. BINGO adds the missing scale
# right next to ``frequency`` (ADR-0011).
#
# The scale is stored as **seconds since ``UTC_START``** (float64), not as MJD
# days: the acquisition cadence is sub-second, and a float64 MJD at ~6e4 days
# only resolves ~1 us — far too coarse for a monotonic axis once a recorder
# rounds the UNIX->MJD conversion. Seconds-from-origin keeps full float64
# resolution (1e-11 s near a 1 day session) and stays bounded, while ``EPOCH``
# states where the origin is so the axis is still self-describing.
_TIME_ATTRIBUTES: dict[str, dict[str, str | None]] = {
    "DATA_TYPE": {"description": "Data type", "unit": None, "default": "float64"},
    "TIME": {
        "description": "Integrations, data array dimension 0",
        "unit": None,
        "default": "time",
    },
    "TIME_SYSTEM": {
        "description": "Time system of the time axis",
        "unit": None,
        "default": "UTC",
    },
    "EPOCH": {
        "description": "Origin of the time axis (the file's UTC_START)",
        "unit": None,
        "default": "UTC_START",
    },
    "UNIT": {"description": "Data unit", "unit": None, "default": "s"},
}


def _field(
    name: str,
    dtype: str,
    *,
    unit: str | None = None,
    default: str | None = None,
    description: str | None = None,
    values: tuple[str, ...] | None = None,
) -> dict[str, str | list[str] | None]:
    field: dict[str, str | list[str] | None] = {
        "name": name,
        "dtype": dtype,
        "unit": unit,
        "default": default,
        "description": description,
    }
    if values is not None:
        field["values"] = list(values)
    return field


# (dataset path, field name, default) — override a standard field's default.
FIELD_DEFAULTS: list[tuple[list[str], str, str]] = [
    (_PRIMARY_HEADER, "CALIBRATION_MODE", "ON"),
    (_PRIMARY_HEADER, "INSTRUMENT", "BINGO"),
    (_PRIMARY_HEADER, "OBSERVER", "BINGO"),
    (_PRIMARY_HEADER, "OBSERVATION_TYPE", "SCAN"),
    (_PRIMARY_HEADER, "PROJECT_ID", "BINGO"),
    (_PRIMARY_HEADER, "RECEIVER", "BINGO"),
    (_PRIMARY_HEADER, "TELESCOPE", "BINGO"),
    (_PRIMARY_HEADER, "NUMBER_OF_BEAMS", "28"),
    # BINGO runs a single receiver + backend: one band by default. More bands are
    # valid when other receivers/backends are attached (schema review 2026-09-14).
    (_BEAM_PARAMETERS, "NUMBER_OF_BANDS", "1"),
    (_BAND_PARAMETERS, "CENTRE_FREQUENCY", "1120.0"),
    (_BAND_PARAMETERS, "LOW_FREQUENCY", "980.0"),
    (_BAND_PARAMETERS, "HIGH_FREQUENCY", "1260.0"),
    # Channels in band = spectral channels (SDHDF v4.0 semantics); the RF chains
    # entering the backend are part of the acquisition plan, not of the file.
    (_BAND_PARAMETERS, "NUMBER_OF_CHANNELS", "1500"),
    (_BAND_PARAMETERS, "NUMBER_OF_POLARISATIONS", "2"),
    # BINGO correlates the two linear pols of each feed against a reference
    # chain (X R, Y R) — schema review 2026-09-14.
    (_BAND_PARAMETERS, "POLARISATION_TYPE", "XRYR"),
    (_BAND_PARAMETERS, "REQUESTED_INTEGRATION_TIME", "1.0"),
    (_BAND_PARAMETERS, "NUMBER_OF_BINS", "1"),
    (_CAL_BAND_PARAMETERS, "CENTRE_FREQUENCY", "1120.0"),
    (_CAL_BAND_PARAMETERS, "LOW_FREQUENCY", "980.0"),
    (_CAL_BAND_PARAMETERS, "HIGH_FREQUENCY", "1260.0"),
    (_CAL_BAND_PARAMETERS, "NUMBER_OF_CHANNELS", "1500"),
    (_CAL_BAND_PARAMETERS, "NUMBER_OF_POLARISATIONS", "2"),
    (_CAL_BAND_PARAMETERS, "POLARISATION_TYPE", "XRYR"),
    (_CAL_BAND_PARAMETERS, "REQUESTED_INTEGRATION_TIME", "1.0"),
    (_CAL_BAND_PARAMETERS, "NUMBER_OF_BINS", "1"),
]

# (dataset path, field name, dtype) — widen a standard field's dtype so the
# BINGO default fits (``|S4`` cannot hold the 5-char "BINGO"), and so the
# history/provenance tables can hold real process names, hosts and logs.
FIELD_DTYPES: list[tuple[list[str], str, str]] = [
    (_PRIMARY_HEADER, "INSTRUMENT", "|S8"),
    (_PRIMARY_HEADER, "OBSERVER", "|S8"),
    (_PRIMARY_HEADER, "PROJECT_ID", "|S8"),
    (_PRIMARY_HEADER, "RECEIVER", "|S8"),
    (_PRIMARY_HEADER, "TELESCOPE", "|S8"),
    (_PRIMARY_HEADER, "UTC_START", "|S19"),
    (_HISTORY, "DATE", "|S19"),
    (_HISTORY, "PROCESS", "|S64"),
    (_HISTORY, "PROCESS_DESCRIPTION", "|S256"),
    (_HISTORY, "PROCESS_ARGUMENTS", "|S256"),
    (_HISTORY, "PROCESSING_HOST", "|S64"),
    (_HISTORY, "PROCESS_LOG", "|S256"),
    (_SOFTWARE_VERSIONS, "PROCESS", "|S64"),
    (_SOFTWARE_VERSIONS, "SOFTWARE", "|S64"),
    (_SOFTWARE_VERSIONS, "SOFTWARE_DESCRIPTION", "|S256"),
    (_SOFTWARE_VERSIONS, "SOFTWARE_VERSION", "|S32"),
]

# (dataset path, fields...) — append BINGO fields to an existing table.
ADD_FIELDS: list[tuple[list[str], list[dict[str, str | None]]]] = [
    (
        _PRIMARY_HEADER,
        [
            _field("REAL_USER", "|S32", description="Real (human) observer name"),
            _field("PROJECT_NAME", "|S64", description="Project name"),
            _field("PROJECT_DESCRIPTION", "|S256", description="Project description"),
            _field("PROJECT_PI", "|S64", description="Principal investigator"),
            _field(
                "UTC_END",
                "|S19",
                unit="YYYY-MM-DD-hh:mm:ss",
                description="UTC time the observation ended (auto-populated on close)",
            ),
            _field(
                "OBSERVATION_STATUS",
                "|S8",
                default="open",
                values=("open", "closed", "aborted"),
                description=(
                    "File lifecycle: open (being acquired), closed (finished), "
                    "aborted (interrupted; see the repair path)"
                ),
            ),
            _field(
                "FILE_CREATED",
                "|S19",
                unit="YYYY-MM-DD-hh:mm:ss",
                default="0",
                description="UTC time the file was created (stamped on write)",
            ),
            _field(
                "FILE_SIZE",
                "int64",
                default="0",
                description="File size in bytes (stamped on write)",
            ),
        ],
    ),
    (
        _BEAM_PARAMETERS,
        [
            _field("FEED_ID", "|S4", description="Feed horn identifier (0-27)"),
            _field(
                "BEAM_FWHM",
                "float64",
                unit="arcmin",
                default="0.0",
                description="Beam full width at half maximum",
            ),
            _field(
                "ALT",
                "float64",
                unit="deg",
                default="0.0",
                description="Beam altitude (elevation) at observation time",
            ),
            _field(
                "AZ",
                "float64",
                unit="deg",
                default="0.0",
                description="Beam azimuth at observation time",
            ),
        ],
    ),
    (
        _BAND_PARAMETERS,
        [
            _field(
                "CHANNEL_WIDTH",
                "float64",
                unit="kHz",
                default="0.0",
                description="Frequency channel width",
            )
        ],
    ),
    (
        _CAL_BAND_PARAMETERS,
        [
            _field(
                "CHANNEL_WIDTH",
                "float64",
                unit="kHz",
                default="0.0",
                description="Frequency channel width",
            )
        ],
    ),
]

# (dataset path, fields...) — replace the placeholder ``"0"`` column with real
# BINGO fields.
REPLACE_FIELDS: list[tuple[list[str], list[dict[str, str | None]]]] = [
    (
        _TELESCOPE_CONFIGURATION,
        [
            _field(
                "TELESCOPE_TYPE",
                "|S16",
                default="transit",
                description="Telescope type (transit, alt-az, equatorial)",
            ),
            _field(
                "APERTURE",
                "float64",
                unit="m",
                default="0.0",
                description="Primary reflector aperture",
            ),
            _field(
                "MOUNT_TYPE",
                "|S16",
                default="fixed",
                description="Mount type (fixed, steerable)",
            ),
            _field(
                "FOCAL_PLANE_FEEDS",
                "int64",
                default="28",
                description="Number of feed horns in the focal plane",
            ),
        ],
    ),
    (
        _RECEIVER_CONFIGURATION,
        [
            _field("RECEIVER_NAME", "|S16", default="BINGO Receiver", description="Receiver name"),
            _field(
                "RECEIVER_TEMPERATURE",
                "float64",
                unit="K",
                default="0.0",
                description="Receiver noise temperature",
            ),
            _field(
                "NOISE_DIODE_TEMPERATURE",
                "float64",
                unit="K",
                default="0.0",
                description="Noise diode equivalent temperature",
            ),
            _field("NUMBER_OF_FEEDS", "int64", default="28", description="Number of feed horns"),
            _field(
                "NUMBER_OF_POLARISATIONS",
                "int64",
                default="2",
                description="Number of polarisations per feed",
            ),
            _field("DIAGRAM_FILE", "|S128", description="Receiver diagram file name"),
            _field("DIAGRAM_HASH", "|S64", description="SHA256 hash of the receiver diagram file"),
        ],
    ),
    (
        _INSTRUMENT_CONFIGURATION,
        [
            _field("NAME", "|S32", description="Backend name"),
            _field(
                "MODEL",
                "|S32",
                values=("Skarab", "USRP", "Callisto", "SDR", "Other"),
                description="Backend model (Skarab, USRP, Callisto, SDR, Other)",
            ),
            _field("SN", "|S32", description="Backend serial number"),
            _field(
                "BITSTREAM_NAME",
                "|S64",
                description="FPGA bitstream file name (declares the processing chain)",
            ),
            _field("BITSTREAM_HASH", "|S64", description="SHA256 hash of the bitstream file"),
            _field(
                "CONNECTION_TYPE",
                "|S16",
                values=("1GbE", "10GbE", "40GbE", "USB", "SERIAL", "PCIe", "Other"),
                description="Physical connection between backend and controller",
            ),
            _field(
                "CORRELATOR_TYPE",
                "|S16",
                default="BINGO Correlator",
                description="Digital backend correlator",
            ),
            _field(
                "FFT_LENGTH",
                "int64",
                default="0",
                description=(
                    "FFT length in spectral channels (single carrier of the "
                    "spectral channel count for BINGO; schema review 2026-09-14)"
                ),
            ),
            _field(
                "CHANNEL_BANDWIDTH",
                "float64",
                unit="Hz",
                default="0.0",
                description="Spectral channel bandwidth",
            ),
            _field(
                "DUMP_TIME",
                "float64",
                unit="s",
                default="1.0",
                description="Integration dump time",
            ),
        ],
    ),
    (
        _OBSERVATION_PARAMETERS,
        [
            _field(
                "UTC",
                "|S19",
                unit="YYYY-MM-DD-hh:mm:ss",
                description="UTC time of integration",
            ),
            _field(
                "INTEGRATION_TIME",
                "float64",
                unit="s",
                default="0.0",
                description="Integration time",
            ),
            _field(
                "SYSTEM_TEMPERATURE",
                "float64",
                unit="K",
                default="0.0",
                description="System temperature",
            ),
        ],
    ),
    (
        _CAL_OBSERVATION_PARAMETERS,
        [
            _field(
                "UTC",
                "|S19",
                unit="YYYY-MM-DD-hh:mm:ss",
                description="UTC time of integration",
            ),
            _field(
                "INTEGRATION_TIME",
                "float64",
                unit="s",
                default="0.0",
                description="Integration time",
            ),
            _field(
                "SYSTEM_TEMPERATURE",
                "float64",
                unit="K",
                default="0.0",
                description="System temperature",
            ),
        ],
    ),
]

# (parent group path, dataset name, sdhdf_class, description, fields...) — add
# a BINGO-specific table to the base tree.
ADD_DATASETS: list[tuple[list[str], str, str, str, list[dict[str, str | None]]]] = [
    (
        _CONFIGURATION,
        "controller_configuration",
        "sdhdf_table",
        "Acquisition controller configuration",
        [
            _field("IP", "|S16", description="Controller IP address"),
            _field("MAC", "|S32", description="Controller MAC address"),
            _field("HOSTNAME", "|S64", description="Controller hostname"),
            _field("USER", "|S32", description="Controller user account"),
            _field("OS", "|S32", description="Operating system"),
            _field("CPU", "|S128", description="CPU model"),
            _field("KERNEL", "|S64", description="Kernel version"),
            _field("PYTHON", "|S32", description="Python version"),
            _field("GCC", "|S32", description="GCC version"),
            _field("ACQUISITION_SOFTWARE_NAME", "|S64", description="Acquisition software name"),
            _field(
                "ACQUISITION_SOFTWARE_VERSION",
                "|S32",
                description="Acquisition software version",
            ),
            _field(
                "ACQUISITION_SOFTWARE_HASH",
                "|S64",
                description="Acquisition software source hash",
            ),
            _field("HDF_VERSION", "|S32", description="HDF5 library version"),
            _field("ASTROPY_VERSION", "|S32", description="Astropy version"),
            _field("NUMPY_VERSION", "|S32", description="NumPy version"),
            _field(
                "OTHER_PYTHON_LIBRARIES",
                "|S256",
                description="Other Python libraries, engine-filled KEY=VALUE pairs",
            ),
            _field(
                "OTHER_C_LIBRARIES",
                "|S256",
                description="Other C libraries, engine-filled KEY=VALUE pairs",
            ),
        ],
    ),
]

# (parent group path, name, sdhdf_class, dtype, unit, description, dimension
# labels, attributes, layout) — add a BINGO *data array* (no ``fields``).
ADD_ARRAYS: list[
    tuple[
        list[str],
        str,
        str,
        str,
        str | None,
        str,
        list[str],
        dict[str, dict[str, str | None]],
        dict[str, list[int | None]],
    ]
] = [
    (
        _ASTRONOMY_DATA,
        "time",
        "sdhdf_timestamp",
        "float64",
        "s",
        "Seconds since UTC_START (UTC) of the centre of each integration",
        ["time"],
        _TIME_ATTRIBUTES,
        {"maxshape": [None], "chunks": [1024]},
    ),
    (
        _CALIBRATOR_DATA,
        "time",
        "sdhdf_timestamp",
        "float64",
        "s",
        "Seconds since UTC_START (UTC) of the centre of each integration",
        ["time"],
        _TIME_ATTRIBUTES,
        {"maxshape": [None], "chunks": [1024]},
    ),
]

# (dataset path, layout) — make a dataset appendable. A contiguous dataset
# cannot grow, so a resizable (chunked) layout is what lets the engine add
# integrations — and history/software rows — without rewriting the whole file
# (ADR-0011 §incremental). ``history`` keeps one row per chunk: the append
# granularity is what the writer and the recorder work in.
SET_LAYOUT: list[tuple[list[str], dict[str, list[int | None]]]] = [
    (_HISTORY, {"maxshape": [None], "chunks": [1]}),
    (_SOFTWARE_VERSIONS, {"maxshape": [None], "chunks": [1]}),
    (_ASTRONOMY_FREQUENCY, {"maxshape": [None, None], "chunks": [1, 1500]}),
    (_CALIBRATOR_FREQUENCY, {"maxshape": [None, None], "chunks": [1, 1500]}),
    (_OBSERVATION_PARAMETERS, {"maxshape": [None], "chunks": [256]}),
    (_CAL_OBSERVATION_PARAMETERS, {"maxshape": [None], "chunks": [256]}),
]


def _get(schema: dict[str, object], path: list[str]) -> dict[str, object]:
    node: dict[str, object] = schema
    for part in path:
        child = node[part]
        if not isinstance(child, dict):
            raise KeyError(f"{part!r} in {path!r} is not a JSON object")
        node = child
    return node


def _set_field_default(dataset: dict[str, object], name: str, default: str) -> None:
    fields = dataset["fields"]
    if not isinstance(fields, list):
        raise ValueError(f"dataset {name!r} has no field list")
    for field in fields:
        if isinstance(field, dict) and field.get("name") == name:
            field["default"] = default
            return
    raise KeyError(f"no field {name!r} in dataset")


def _set_field_dtype(dataset: dict[str, object], name: str, dtype: str) -> None:
    fields = dataset["fields"]
    if not isinstance(fields, list):
        raise ValueError(f"dataset {name!r} has no field list")
    for field in fields:
        if isinstance(field, dict) and field.get("name") == name:
            field["dtype"] = dtype
            return
    raise KeyError(f"no field {name!r} in dataset")


def _extend_fields(dataset: dict[str, object], new_fields: list[dict[str, str | None]]) -> None:
    fields = dataset["fields"]
    if not isinstance(fields, list):
        raise ValueError("dataset has no field list")
    existing = {f["name"] for f in fields if isinstance(f, dict)}
    for field in new_fields:
        if field["name"] in existing:
            raise ValueError(f"duplicate field {field['name']!r}")
        fields.append(field)
        existing.add(field["name"])


def _add_dataset(
    parent: dict[str, object],
    name: str,
    sdhdf_class: str,
    description: str,
    fields: list[dict[str, str | None]],
) -> None:
    datasets = parent.get("datasets")
    if not isinstance(datasets, dict):
        raise ValueError("group has no datasets dict")
    if name in datasets:
        raise ValueError(f"dataset {name!r} already exists")
    datasets[name] = {
        "kind": "dataset",
        "sdhdf_class": sdhdf_class,
        "description": description,
        "attributes": {},
        "fields": fields,
    }


def _add_array(
    parent: dict[str, object],
    name: str,
    sdhdf_class: str,
    dtype: str,
    unit: str | None,
    description: str,
    dimension_labels: list[str],
    attributes: dict[str, dict[str, str | None]],
    layout: dict[str, list[int | None]],
) -> None:
    """Add a data-array dataset (no ``fields``) to a group."""
    datasets = parent.get("datasets")
    if not isinstance(datasets, dict):
        raise ValueError("group has no datasets dict")
    if name in datasets:
        raise ValueError(f"dataset {name!r} already exists")
    datasets[name] = {
        "kind": "dataset",
        "sdhdf_class": sdhdf_class,
        "description": description,
        "unit": unit,
        "dtype": dtype,
        "dimension_labels": dimension_labels,
        "attributes": attributes,
        "layout": layout,
    }


def _set_layout(dataset: dict[str, object], layout: dict[str, list[int | None]]) -> None:
    """Override a dataset's on-disk layout (resizable/chunked)."""
    dataset["layout"] = layout


def _apply(schema: dict[str, object]) -> None:
    schema["version"] = BINGO_VERSION
    for path, name, default in FIELD_DEFAULTS:
        _set_field_default(_get(schema, path), name, default)
    for path, name, dtype in FIELD_DTYPES:
        _set_field_dtype(_get(schema, path), name, dtype)
    for path, fields in ADD_FIELDS:
        _extend_fields(_get(schema, path), fields)
    for path, fields in REPLACE_FIELDS:
        _get(schema, path)["fields"] = fields
    for path, name, sdhdf_class, description, fields in ADD_DATASETS:
        _add_dataset(_get(schema, path), name, sdhdf_class, description, fields)
    for path, layout in SET_LAYOUT:
        _set_layout(_get(schema, path), layout)
    for (
        path,
        name,
        sdhdf_class,
        dtype,
        unit,
        description,
        labels,
        attributes,
        layout,
    ) in ADD_ARRAYS:
        _add_array(
            _get(schema, path),
            name,
            sdhdf_class,
            dtype,
            unit,
            description,
            labels,
            attributes,
            layout,
        )


def main() -> None:
    schema = json.loads(BASE_PATH.read_text())
    _apply(schema)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
