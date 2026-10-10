# BINGO SDHDF Schema — v1.0 (proposal)

This document defines **`schemas/bingo_sdhdf_v1.0.json`**, the BINGO variant of
the SDHDF structural schema. It is a **complete, standalone schema** derived
from the base SDHDF v4.0 contract (`schemas/sdhdf_v4.0.json`) — not a fork —
so BINGO files remain valid SDHDF v4.0 files while carrying the metadata the
BINGO collaboration needs.

> **Status: reviewed.** The collaboration reviewed the open questions on
> 2026-09-14 (see §6); the outcomes are **applied to the generator**
> (`tools/generate_bingo_schema.py`) and to the committed schema. Every value is
> a *default* in the schema contract, never a hard constraint on a produced
> file. The decision record is [ADR-0009](adr/0009-bingo-v1-schema-review.md).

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
| `band_{n}` (repeatable)    | frequency sub-band processed by the correlator; **1 by default** (more when other receivers/backends are attached) |
| `band/astronomy_data`      | science data waterfall, frequency, flags, weights                  |
| `band/calibrator_data`     | mirror of `astronomy_data` (calibration observations, `cal on/off`) |
| `band/metadata`            | `observation_parameters`, `calibrator_observation_parameters`      |
| `beam/metadata`            | `band_parameters`, `calibrator_band_parameters`                    |
| top `metadata`             | `primary_header`, `beam_parameters`, `history`, `schedule`, `software_versions` |
| `configuration`            | instrument / receiver / telescope configuration                    |

BINGO specifics mapped onto this tree:

- **Frequency:** 980–1260 MHz (`LOW_FREQUENCY`/`HIGH_FREQUENCY`), centre
  ≈ 1120 MHz, processed as **one band by default** (more bands are valid when
  other receivers/backends are attached).
- **Polarisation:** each feed is dual-polarisation (linear), so
  `NUMBER_OF_POLARISATIONS = 2`; the correlator products are each feed's linear
  pols against a **reference chain** (`X`/`Y` against `R`) →
  `POLARISATION_TYPE = "XRYR"`.
- **Transit operation:** fixed mount, drift scans →
  `OBSERVATION_TYPE = "SCAN"`, `MOUNT_TYPE = "fixed"`, `TELESCOPE_TYPE = "transit"`.
- **Data volumes:** 1500 spectral channels in band, 1-s integration dumps,
  1 phase bin.
- **RF chains:** BINGO feeds **4 RF chains** into the digital backend; that is a
  property of the *acquisition plan* (`observation.toml`,
  `[[observations.channels]]`), **not** of the SDHDF file — so the file keeps the
  SDHDF v4.0 meaning of `NUMBER_OF_CHANNELS` (channels in band, i.e. spectral
  channels). See [ADR-0009](adr/0009-bingo-v1-schema-review.md).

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
| `NUMBER_OF_BANDS` | `1`     |

### `beam/metadata/band_parameters` and `calibrator_band_parameters`

| Field                        | Default |
|------------------------------|---------|
| `CENTRE_FREQUENCY`           | `1120.0` (MHz) |
| `LOW_FREQUENCY`              | `980.0` (MHz)  |
| `HIGH_FREQUENCY`             | `1260.0` (MHz) |
| `NUMBER_OF_CHANNELS`         | `1500` (spectral channels in band) |
| `NUMBER_OF_POLARISATIONS`    | `2`    |
| `POLARISATION_TYPE`          | `XRYR` |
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
Skarab; a USRP or Callisto when used for Uirapuru observations). The bitstream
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
| `FFT_LENGTH`                 | `int64`  | —    | `0`              | FFT length in spectral channels — the **single** carrier of the spectral channel count (see §6, item 2) |
| `CHANNEL_BANDWIDTH`          | `float64`| `Hz` | `0.0`            | Spectral channel bandwidth             |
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

## 6. Review outcomes (2026-09-14)

The open questions below were answered by the collaboration on 2026-09-14. The
outcomes are **applied** to `tools/generate_bingo_schema.py` and to the
committed `schemas/bingo_sdhdf_v1.0.json`; the decision record is
[ADR-0009](adr/0009-bingo-v1-schema-review.md).

1. **Band split → 1 band by default.** BINGO runs a single receiver + backend,
   so `NUMBER_OF_BANDS = 1`; more bands remain valid when other
   receivers/backends are attached. The frequency values describe the range of
   each signal chain (980–1260 MHz, centre 1120 MHz).
2. **Channel count → spectral channel count, single field.** `NUMBER_OF_CHANNELS`
   keeps its SDHDF v4.0 meaning (*channels in band*, i.e. spectral channels) and
   stays `1500`. The BINGO-added duplicate `NUMBER_OF_SPECTRAL_CHANNELS` was
   **removed**; the inherited **`FFT_LENGTH` is the single carrier** of the
   spectral channel count. The **4 RF chains** entering the digital backend are
   *not* recorded in the file — they belong to the acquisition plan
   (`observation.toml`, `[[observations.channels]]`).
3. **Polarisation → `XRYR`.** The products are each feed's linear pols against a
   **reference chain**: `X`/`Y` against `R`. `NUMBER_OF_POLARISATIONS` stays `2`
   (dual linear per feed). The `|S4` dtype fits `XRYR` exactly.
4. **Backend vocabulary → `USRP` confirmed** (an earlier draft said `USRB`; the
   prose was corrected). SHA-256 hex in `|S64` and the `MODEL` /
   `CONNECTION_TYPE` enums are unchanged.
7. **Calibration model → no `calibrator_beam_parameters`.** The calibrator does
   not have a beam, so the existing `calibrator_band_parameters` (per beam/band)
   covers what is needed and no beam-level calibrator table is added.
8. **`HEADER_DEFINITION_VERSION` → stays `4.0`.** BINGO files are SDHDF v4.0
   files; `bingo-1.0` is the **registry key** of the variant, not a different
   header definition.

### Still open

5. **Other libraries:** confirm the JSON layout used by
   `application/libraries.py::LibraryResolver` (the `OTHER_PYTHON_LIBRARIES` /
   `OTHER_C_LIBRARIES` `KEY=VALUE` pairs).
6. **Project metadata:** keep `REAL_USER`, `PROJECT_NAME`,
   `PROJECT_DESCRIPTION`, `PROJECT_PI` in `primary_header` (as here) or move
   them to a dedicated project table?

### Notes for the next schema revision

- `NUMBER_OF_POLARISATIONS` semantics (per feed vs per band) came up during the
  review; item 3 fixed the *product type* (`XRYR`) but the count field is still
  worth a confirmation when the first real BINGO file is produced.
- The acquisition plan (`examples/observation.toml` in the UIRAPURU
  repository) currently lists **2 RF
  chains**; the review mentions **4** for BINGO — to be reconciled when the real
  signal-chain layout is confirmed (no schema impact).
