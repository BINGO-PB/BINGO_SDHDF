# BINGO SDHDF Schema — v1.0 (proposal)

This document defines **`schemas/bingo_sdhdf_v1.0.json`**, the BINGO variant of
the SDHDF structural schema. It is a **complete, standalone schema** derived
from the base SDHDF v4.0 contract (`schemas/sdhdf_v4.0.json`) — not a fork —
so BINGO files remain valid SDHDF v4.0 files while carrying the metadata the
BINGO collaboration needs.

> **Status: proposal for review.** Instrument parameters below are based on
> public knowledge of the BINGO telescope and are meant to be confirmed by the
> collaboration before BINGO v1.0 is frozen. Every value is a *default* in the
> schema contract, never a hard constraint on a produced file.

## 1. How the BINGO schema is built

`tools/generate_bingo_schema.py` starts from the base v4.0 tree and applies a
small, explicit BINGO override spec:

- **keeps** the entire v4.0 tree — every group, dataset, kind, and attribute
  contract is inherited verbatim;
- **sets BINGO-typical defaults** on existing standard fields (e.g.
  `primary_header`, `beam_parameters`, `band_parameters`);
- **replaces the placeholder configuration tables** (which in v4.0 carry a
  single `"0"` column with no contract) with real BINGO fields;
- **adds a few BINGO-specific fields** to `beam_parameters` and
  `band_parameters`.

Run it whenever the base schema changes:

```bash
python tools/generate_bingo_schema.py
```

## 2. Mapping BINGO to the SDHDF v4.0 tree

| SDHDF v4.0 node            | BINGO meaning                                                       |
|----------------------------|--------------------------------------------------------------------|
| `beam_{n}` (repeatable)    | one beam per feed horn; **28 feed horns → `beam_0` … `beam_27`**    |
| `band_{n}` (repeatable)    | frequency sub-band processed by the correlator; **2 sub-bands**     |
| `band/astronomy_data`      | science data waterfall, frequency, flags, weights                  |
| `band/calibrator_data`     | mirror of `astronomy_data` (calibration observations, `cal on/off`) |
| `band/metadata`            | `observation_parameters`, `calibrator_observation_parameters`      |
| `beam/metadata`            | `band_parameters`, `calibrator_band_parameters`                    |
| top `metadata`             | `primary_header`, `beam_parameters`, `history`, `schedule`, `software_versions` |
| `configuration`            | instrument / receiver / telescope configuration                    |

BINGO specifics mapped onto this tree:

- **Frequency:** 980–1260 MHz (`LOW_FREQUENCY`/`HIGH_FREQUENCY`), centre
  ≈ 1120 MHz, split across 2 sub-bands.
- **Polarisation:** each feed is dual-polarisation (linear), so
  `NUMBER_OF_POLARISATIONS = 2`; correlator products `XX`, `YY` (and cross
  products as required) → `POLARISATION_TYPE = "XXYY"`.
- **Transit operation:** fixed mount, drift scans →
  `OBSERVATION_TYPE = "SCAN"`, `MOUNT_TYPE = "fixed"`, `TELESCOPE_TYPE = "transit"`.
- **Data volumes:** 1500 spectral channels per sub-band (proposed), 1-s
  integration dumps, 1 phase bin.

## 3. BINGO defaults applied to standard fields

### `metadata/primary_header`

| Field              | Default |
|--------------------|---------|
| `CALIBRATION_MODE` | `ON`    |
| `INSTRUMENT`       | `BINGO` |
| `OBSERVER`         | `BINGO` |
| `OBSERVATION_TYPE` | `SCAN`  |
| `PROJECT_ID`       | `BINGO` |
| `RECEIVER`         | `BINGO` |
| `TELESCOPE`        | `BINGO` |
| `NUMBER_OF_BEAMS`  | `28`    |

> The v4.0 `INSTRUMENT`, `OBSERVER`, `PROJECT_ID`, `RECEIVER`, `TELESCOPE`
> fields are fixed-width `|S4`, which cannot hold the 5-character `BINGO`
> default — the BINGO variant widens them to `|S8`. Longer BINGO-specific
> strings live in the configuration tables (§4.2), where the BINGO schema
> controls the dtype.

### `metadata/beam_parameters`

| Field             | Default |
|-------------------|---------|
| `NUMBER_OF_BANDS` | `2`     |

### `beam/metadata/band_parameters` and `calibrator_band_parameters`

| Field                        | Default |
|------------------------------|---------|
| `CENTRE_FREQUENCY`           | `1120.0` (MHz) |
| `LOW_FREQUENCY`              | `980.0` (MHz)  |
| `HIGH_FREQUENCY`             | `1260.0` (MHz) |
| `NUMBER_OF_CHANNELS`         | `1500` |
| `NUMBER_OF_POLARISATIONS`    | `2`    |
| `POLARISATION_TYPE`          | `XXYY` |
| `REQUESTED_INTEGRATION_TIME` | `1.0` (s) |
| `NUMBER_OF_BINS`             | `1`    |

## 4. BINGO extensions

### 4.1 BINGO-specific fields added to standard tables

**`metadata/primary_header`** — added fields (`PROJECT_ID` already exists in
v4.0; `UTC_START` is widened to `|S19`):

| Field                | dtype   | unit                 | description                           |
|----------------------|---------|----------------------|---------------------------------------|
| `REAL_USER`          | `|S32`  | —                    | Real (human) observer name            |
| `PROJECT_NAME`       | `|S64`  | —                    | Project name                          |
| `PROJECT_DESCRIPTION`| `|S256` | —                    | Project description                   |
| `PROJECT_PI`         | `|S64`  | —                    | Principal investigator                |
| `UTC_END`            | `|S19`  | `YYYY-MM-DD-hh:mm:ss`| UTC time the observation ended (auto) |

**`metadata/beam_parameters`** — added fields:

| Field       | dtype   | unit     | description                          |
|-------------|---------|----------|--------------------------------------|
| `FEED_ID`   | `|S4`   | —        | Feed horn identifier (0–27)          |
| `BEAM_FWHM` | `float64` | `arcmin` | Beam full width at half maximum     |
| `ALT`       | `float64` | `deg`   | Beam altitude (elevation)            |
| `AZ`        | `float64` | `deg`   | Beam azimuth                         |

**`beam/metadata/band_parameters`** and `calibrator_band_parameters` — added field:

| Field          | dtype   | unit | description                     |
|----------------|---------|------|---------------------------------|
| `CHANNEL_WIDTH`| `float64` | `kHz` | Frequency channel width       |

### 4.2 Placeholder configuration tables filled for BINGO

In v4.0 these tables have a single `"0"` column with no contract; the BINGO
schema replaces them with real fields.

**`configuration/telescope_configuration`**

| Field              | dtype    | unit | default   | description                        |
|--------------------|----------|------|-----------|------------------------------------|
| `TELESCOPE_TYPE`   | `|S16`   | —    | `transit` | Telescope type                     |
| `APERTURE`         | `float64`| `m`  | `0.0`     | Primary reflector aperture         |
| `MOUNT_TYPE`       | `|S16`   | —    | `fixed`   | Mount type (fixed, steerable)      |
| `FOCAL_PLANE_FEEDS`| `int64`  | —    | `28`      | Number of feed horns in focal plane|

**`configuration/receiver_configuration`**

| Field                      | dtype    | unit | default          | description                          |
|----------------------------|----------|------|------------------|--------------------------------------|
| `RECEIVER_NAME`            | `|S16`   | —    | `BINGO Receiver` | Receiver name                        |
| `RECEIVER_TEMPERATURE`     | `float64`| `K`  | `0.0`            | Receiver noise temperature           |
| `NOISE_DIODE_TEMPERATURE`  | `float64`| `K`  | `0.0`            | Noise diode equivalent temperature   |
| `NUMBER_OF_FEEDS`          | `int64`  | —    | `28`             | Number of feed horns                 |
| `NUMBER_OF_POLARISATIONS`  | `int64`  | —    | `2`              | Number of polarisations per feed     |
| `DIAGRAM_FILE`             | `|S128`  | —    | —                | Receiver diagram file name           |
| `DIAGRAM_HASH`             | `|S64`   | —    | —                | SHA256 hash of the receiver diagram  |

**`configuration/instrument_configuration`** — the digital backend (usually a
Skarab; a USRB or Callisto when used for Uirapuru observations). The bitstream
file declares the processing chain; its name and hash are registered.

| Field                        | dtype    | unit | default          | description                            |
|------------------------------|----------|------|------------------|----------------------------------------|
| `NAME`                       | `|S32`   | —    | —                | Backend name                           |
| `MODEL`                      | `|S32`   | —    | —                | Backend model — enum: `Skarab`, `USRP`, `Callisto`, `SDR`, `Other` |
| `SN`                         | `|S32`   | —    | —                | Backend serial number                  |
| `BITSTREAM_NAME`             | `|S64`   | —    | —                | FPGA bitstream file name (processing chain) |
| `BITSTREAM_HASH`             | `|S64`   | —    | —                | SHA256 hash of the bitstream file      |
| `CONNECTION_TYPE`            | `|S16`   | —    | —                | Physical connection to controller — enum: `1GbE`, `10GbE`, `40GbE`, `USB`, `SERIAL`, `PCIe`, `Other` |
| `CORRELATOR_TYPE`            | `|S16`   | —    | `BINGO Correlator` | Digital backend correlator            |
| `FFT_LENGTH`                 | `int64`  | —    | `0`              | FFT length in spectral channels        |
| `CHANNEL_BANDWIDTH`          | `float64`| `Hz` | `0.0`            | Spectral channel bandwidth             |
| `NUMBER_OF_SPECTRAL_CHANNELS`| `int64`  | —    | `1500`           | Number of spectral channels per band   |
| `DUMP_TIME`                  | `float64`| `s`  | `1.0`            | Integration dump time                  |

**`configuration/controller_configuration`** — *new BINGO table*: the
acquisition controller computer and its software environment.

| Field                        | dtype    | description                        |
|------------------------------|----------|------------------------------------|
| `IP`                         | `|S16`   | Controller IP address              |
| `MAC`                        | `|S32`   | Controller MAC address             |
| `HOSTNAME`                   | `|S64`   | Controller hostname                |
| `USER`                       | `|S32`   | Controller user account            |
| `OS`                         | `|S32`   | Operating system                   |
| `CPU`                        | `|S128`  | CPU model                          |
| `KERNEL`                     | `|S64`   | Kernel version                     |
| `PYTHON`                     | `|S32`   | Python version                     |
| `GCC`                        | `|S32`   | GCC version                        |
| `ACQUISITION_SOFTWARE_NAME`  | `|S64`   | Acquisition software name          |
| `ACQUISITION_SOFTWARE_VERSION`| `|S32`  | Acquisition software version       |
| `ACQUISITION_SOFTWARE_HASH`  | `|S64`   | Acquisition software source hash   |
| `HDF_VERSION`                | `|S32`   | HDF5 library version               |
| `ASTROPY_VERSION`            | `|S32`   | Astropy version                    |
| `NUMPY_VERSION`              | `|S32`   | NumPy version                      |
| `OTHER_PYTHON_LIBRARIES`     | `|S256`  | Other Python libraries, engine-filled `KEY=VALUE` |
| `OTHER_C_LIBRARIES`          | `|S256`  | Other C libraries, engine-filled `KEY=VALUE`      |

The `OTHER_*_LIBRARIES` values are **not typed by hand**: they are defined in
the file-builder constructor as a list of library names and/or a JSON config
file, and the engine (`application/libraries.py::LibraryResolver`) fills the
`KEY=VALUE` pairs (Python versions via `importlib.metadata`, C versions from
the config). Example config:

```json
{
  "python": {"numpy": "2.5.2", "astropy": "6.1.0"},
  "c": {"hdf5": "1.14.3", "cfitsio": "4.4.0"}
}
```

### 4.3 Placeholder observation tables filled for BINGO

**`band/metadata/observation_parameters`** and `calibrator_observation_parameters`

| Field               | dtype    | unit                | default | description                  |
|---------------------|----------|---------------------|---------|------------------------------|
| `UTC`               | `|S19`   | `YYYY-MM-DD-hh:mm:ss` | —     | UTC time of integration      |
| `INTEGRATION_TIME`  | `float64`| `s`                 | `0.0`   | Integration time             |
| `SYSTEM_TEMPERATURE`| `float64`| `K`                 | `0.0`   | System temperature           |

## 5. What is NOT changed

- Group/dataset **structure** is identical to v4.0 except for one new BINGO
  table, `configuration/controller_configuration` (§4.2). No v4.0 node is
  removed or renamed.
- Data-array contracts (`sdhdf_waterfall`, `sdhdf_frequency`, `sdhdf_flags`,
  `sdhdf_weights`) and their dimension scales are inherited unchanged.
- `history` and `software_versions` table contracts are inherited unchanged.

## 6. Open questions for review

1. **Band split:** is 2 sub-bands correct, and what are the exact
   `LOW_FREQUENCY` / `HIGH_FREQUENCY` / `CENTRE_FREQUENCY` per sub-band?
2. **Channel count:** confirm `NUMBER_OF_CHANNELS = 1500` per sub-band and the
   correlator `FFT_LENGTH` / `CHANNEL_BANDWIDTH`.
3. **Polarisation products:** `XXYY` vs a fuller product set
   (`XX, YY, XY, YX` / Stokes `IQUV`)? Does `NUMBER_OF_POLARISATIONS` stay `2`?
4. **Backend/bitstream:** hashes are confirmed as **SHA256 hex (64 chars) in
   `|S64`**. `MODEL` is an enum (`Skarab`, `USRP`, `Callisto`, `SDR`, `Other`)
   and `CONNECTION_TYPE` is an enum (`1GbE`, `10GbE`, `40GbE`, `USB`, `SERIAL`,
   `PCIe`, `Other`) — confirm the vocabulary is complete. Note: an earlier
   draft used `USRB`; the current enum uses `USRP` — confirm which is intended.
5. **Other libraries:** defined in the builder constructor as a list of names
   and/or a JSON file; `application/libraries.py::LibraryResolver` fills the
   `OTHER_PYTHON_LIBRARIES` / `OTHER_C_LIBRARIES` `KEY=VALUE` pairs (Python
   via `importlib.metadata`, C from the config). Confirm the JSON layout.
6. **Project metadata:** should `REAL_USER`, `PROJECT_NAME`,
   `PROJECT_DESCRIPTION`, `PROJECT_PI` live in `primary_header` (as here) or in
   a dedicated project table?
7. **Calibration model:** does BINGO need `metadata/calibrator_beam_parameters`
   (mirroring `calibrator_band_parameters`)? Currently not in v1.0.
8. **`HEADER_DEFINITION_VERSION`:** BINGO files still declare `4.0` (they are
   SDHDF v4.0 files); the registry key for the BINGO variant is `bingo-1.0`.
   Confirm this is the intended mechanism rather than a distinct
   `HEADER_DEFINITION` value.
