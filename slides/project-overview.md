---
marp: true
theme: default
paginate: true
size: 16:9
header: "BINGO SDHDF — project overview"
footer: "2026-09-14 · BINGO collaboration"
style: |
  section { font-size: 23px; }
  h1 { font-size: 1.45em; }
  h2 { font-size: 1.2em; }
  h3 { font-size: 1.05em; }
  p { margin: 0.45em 0; }
  ul, ol { margin: 0.35em 0; }
  li { margin: 0.1em 0; }
  blockquote { font-size: 0.95em; margin: 0.5em 0; }
  code { font-size: 0.8em; }
  pre { line-height: 1.25; }
  table { font-size: 0.85em; }
  section.compact { font-size: 20px; }
---

<!-- _class: lead -->
<!-- _paginate: false -->

# BINGO SDHDF

## Data format & software stack

Project overview for the collaboration

**Repository:** `bingo-collaboration/bingo-sdhdf`
**Status:** engine + catalog + acquisition stack implemented; field validation pending

---

# Agenda

1. **Why HDF5** — what the data demands
2. **SDHDF structure** — the v4.0 contract
3. **BINGO SDHDF schema** — the `bingo-1.0` variant
4. **Design of the application** — architecture & packaging
5. **Create / read / validate / record** — notebook walkthrough
6. **Setting observation parameters** — metadata & session plan
7. **Database** — the observation catalog
8. **`bingo_sdhdf_files`** — the catalog services + CLI

---

<!-- _class: lead -->

# 1 · Why HDF5

---

# The data problem

**BINGO is a transit radio telescope** — 28 feed horns, dual polarisation,
intensity mapping of the HI band.

What the data demands:

- **Volume** — continuous drift scans; waterfalls grow to GBs per observation
- **Partial access** — almost never read the whole file; read a channel range,
  one beam, one integration dump
- **Provenance** — who/when/which software/bitstream produced every file
- **Self-description** — a file must carry its own units, defaults and history
- **Interop** — analysis tools must read it years later, without custom code
- **Metadata + payload together** — pointing, backends, calibration, hashing

---

# Why HDF5 — and not FITS

| Requirement | FITS | HDF5 |
|---|---|---|
| Hierarchical structure | headers + binary tables (awkward nesting) | **native groups/datasets** |
| Partial I/O | whole-array oriented | **hyperslabs, chunked reads** |
| Compression | not standard | **gzip, bitshuffle, szip** |
| Extensibility | header-key namespaces | **typed, per-node attributes** |
| Dimension semantics | no | **dimension scales + labels** |
| Large arrays > 2 GB | workarounds | **native (int64 offsets)** |
| Compound/tabular data | tables OK | **compound dtypes, 1st class** |
| Ecosystem | astronomy-specific | **h5py, HDF5 tools, netCDF bridge** |

> SDHDF is the **domain contract**; HDF5 is its storage substrate.
> We keep the FITS escape hatch: an optional **netCDF4 export** adapter
> (netCDF4 and HDF5 share the same underlying model).

---

# What SDHDF-on-HDF5 buys us

**For the acquisition chain**

- write **chunk by chunk** while the observation is running
- **flush** without rewriting the file (`chunked` datasets, resize)
- register a **history line per chunk** — provenance as data, not logs

**For the science side**

- read a **frequency window** or a **single beam** without loading the file
- **lazy** dataset handles: metadata first, payloads on demand
- one file carries **science data + calibration + configuration + history**

**For the collaboration**

- a **JSON schema** describes the structure; code is generated/validated against it
- files are **self-describing and validatable** — no side-channel documentation
- a **frozen Python 2.7 line** keeps legacy pipelines interoperable

---

<!-- _class: lead -->

# 2 · SDHDF structure

---

# What SDHDF is

**SDHDF — Spectral-Domain Hierarchical Data Format**

- a **standard** for hierarchical radio-astronomy data on HDF5
- defines *classes* of nodes (`sdhdf_file`, `sdhdf_beam`, `sdhdf_band`,
  `sdhdf_data`, `sdhdf_table`, `sdhdf_configuration`, …)
- defines *conventions*: how attributes, tables and data cubes are expressed
- versioned by `HEADER_DEFINITION_VERSION` — **we implement v4.0**

**Our scope**

- `schemas/sdhdf_v4.0.json` — the structural contract, **single source of truth**
- `refs/sdhdf_template_v4.0.hdf` — canonical template file (reference artifact)
- `refs/2402.17973v1.pdf` — reference paper reviewed during design

> The engine never hardcodes field lists that duplicate the schema.

---

# SDHDF v4.0 — the tree

```
/                        [sdhdf_file]
+-- primary_header       [sdhdf_table]   project, observer, telescope, UTC
+-- beam_parameters      [sdhdf_table]   per-beam rows (ALT/AZ, feed id)
+-- history              [sdhdf_table]   provenance (per process step)
+-- software_versions    [sdhdf_table]   provenance (per software version)
+-- configuration/       [sdhdf_configuration]
|   +-- instrument_configuration   backend, bitstream, hashes, FFT, dump
|   +-- receiver_configuration     feeds, polarisations, diagram hash
|   `-- telescope_configuration    aperture, mount, focal-plane feeds
`-- beam_{n}/            [sdhdf_beam]    one per feed horn
    +-- band_parameters  [sdhdf_table]
    +-- metadata/
    |   +-- band_parameters                   freq range, channels, pols
    |   +-- calibrator_band_parameters
    |   +-- observation_parameters            UTC, integration, Tsys
    |   `-- calibrator_observation_parameters
    `-- band_{n}/        [sdhdf_band]    one per frequency sub-band
        +-- astronomy_data/   [sdhdf_data]  waterfall + freq/flags/weights
        `-- calibrator_data/  [sdhdf_data]  mirror (cal on/off)
```

---

# Conventions that matter — metadata

**1 · Attribute triplets** — every metadata attribute is a 1-element structured
array with fields `description`, `unit`, `default` (the *contract*, not the value):

```python
node.attrs["CENTRE_FREQUENCY"]
# dtype: [('description', 'S..'), ('unit', 'S..'), ('default', 'S..')]
```

**2 · Tables** — compound dtypes; the attribute carries the **contract**, the
**rows** carry the values. Fields with a `"0"` placeholder have no attribute.

**3 · Classes** — `SDHDF_CLASS` + `SDHDF_DESCRIPTION` on every node; validation
checks them.

---

# Conventions that matter — data

**4 · Data arrays** — four dimensions, always in this order:

```
data  (n_integrations, n_polarisations, n_channels, n_bins)
```

**5 · Frequency axis** — `sdhdf_frequency` is attached as an HDF5 **dimension
scale** on the channel axis via `DIMENSION_LABELS` (dtype `object`), not as an
ordinary attribute.

**6 · Lazy payloads** — reading metadata never loads a waterfall; payloads are
handles until `.load()` is called. Large files stay cheap to inspect.

> These five rules are what make a file self-describing **and** streamable —
> the writer, the reader, the validator and the exporter all rely on them.

---

# Two product lines, one file format

**`src/bingo_sdhdf/` — modern engine**
- Python **≥ 3.11**, hexagonal, Pydantic v2, strict mypy
- new features land here: validation, provenance, netCDF export, performance
- ships the JSON schemas inside the wheel

**`sdhdf_27/` — frozen legacy line**
- Python **2.7 + 3.x common subset**: no annotations, no f-strings, no dataclasses
- read/write the *same* files for older acquisition pipelines
- excluded from ruff/mypy by design; guarded by a CI job in a `python:2.7` container

**Interoperability is a tested property, not an assumption**

- contract tests: write with one line, read with the other, validate both
- legacy-written files validate against `bingo-1.0` with **0 errors**

> ADR-0002 records the decision and why a single py2.7∩py3 codebase was rejected.

---

<!-- _class: lead -->

# 3 · BINGO SDHDF schema

---

# `bingo-1.0` — derived, never forked

`schemas/bingo_sdhdf_v1.0.json` is generated from the base v4.0 tree by
`tools/generate_bingo_schema.py`, applying an explicit override spec:

| Action | Effect |
|---|---|
| **inherit** | the entire v4.0 tree — no node removed or renamed |
| **set defaults** | BINGO-typical values on standard fields |
| **replace placeholders** | v4.0 config tables (single `"0"` column) get real fields |
| **add fields** | a few BINGO-specific fields on standard tables |
| **add one table** | `configuration/controller_configuration` |

**Guarantees**

- a BINGO file **is a valid SDHDF v4.0 file** (`HEADER_DEFINITION_VERSION = 4.0`)
- the variant is a **registry key** (`bingo-1.0`), selected explicitly at read/write
- a reproducibility test fails if the committed JSON drifts from the generator

---

# Mapping BINGO onto the SDHDF tree

| SDHDF v4.0 node | BINGO meaning |
|---|---|
| `beam_{n}` (repeatable) | **one beam per feed horn** → `beam_0 … beam_27` |
| `band_{n}` (repeatable) | **frequency sub-band** processed by the backend |
| `band/astronomy_data` | science waterfall, frequency, flags, weights |
| `band/calibrator_data` | calibration observations (cal on/off) |
| `band/metadata` | observation parameters (UTC, integration, Tsys) |
| `beam/metadata` | band parameters (frequency range, channels, pols) |
| top `metadata` | primary header, beam parameters, history, software versions |
| `configuration` | telescope / receiver / **backend** / **controller** |

**BINGO specifics**

- **Transit operation** (fixed mount, drift scans): `OBSERVATION_TYPE = SCAN`,
  `MOUNT_TYPE = fixed`, `TELESCOPE_TYPE = transit`
- **Focal plane** — 28 feed horns, dual linear polarisation, 980–1260 MHz

---

# BINGO extensions to the contract

**New table — `configuration/controller_configuration`** — the acquisition
computer and its software environment: `IP`, `MAC`, `HOSTNAME`, `USER`, `OS`,
`CPU`, `KERNEL`, `PYTHON`, `GCC`, `HDF_VERSION`, `ACQUISITION_SOFTWARE_*`, and
engine-filled `OTHER_PYTHON_LIBRARIES` / `OTHER_C_LIBRARIES`.

**Project metadata in `primary_header`** — `REAL_USER`, `PROJECT_NAME`,
`PROJECT_DESCRIPTION`, `PROJECT_PI`, plus auto-populated **`UTC_END`**.

**Science additions**

- `beam_parameters`: `FEED_ID`, `BEAM_FWHM`, **`ALT`**, **`AZ`**
- `band_parameters`: `CHANNEL_WIDTH`
- backend `MODEL` / `CONNECTION_TYPE` become **enums** (validated)
- `BITSTREAM_HASH` / `DIAGRAM_HASH` — SHA-256 hex, `|S64`
- widening: `INSTRUMENT`/`OBSERVER`/`PROJECT_ID`/`RECEIVER`/`TELESCOPE`
  `|S4 → |S8` — the string "BINGO" does not fit in 4 characters

---

<!-- _class: compact -->

# BINGO defaults (schema contract)

| Group | Field | Default |
|---|---|---|
| `primary_header` | `INSTRUMENT`, `OBSERVER`, `PROJECT_ID`, `RECEIVER`, `TELESCOPE` | `BINGO` |
| `primary_header` | `NUMBER_OF_BEAMS` | `28` |
| `beam_parameters` | `NUMBER_OF_BANDS` | `1` |
| `band_parameters` | `LOW_FREQUENCY` / `HIGH_FREQUENCY` | `980` / `1260` MHz |
| `band_parameters` | `CENTRE_FREQUENCY` | `1120` MHz |
| `band_parameters` | `NUMBER_OF_CHANNELS` | `1500` (spectral, SDHDF meaning) |
| `band_parameters` | `POLARISATION_TYPE` / `NUMBER_OF_POLARISATIONS` | `XRYR` / `2` |
| `band_parameters` | `REQUESTED_INTEGRATION_TIME` | `1.0` s |
| `telescope_configuration` | `MOUNT_TYPE`, `FOCAL_PLANE_FEEDS` | `fixed`, `28` |
| `receiver_configuration` | `NUMBER_OF_FEEDS`, `NUMBER_OF_POLARISATIONS` | `28`, `2` |

> Every value is a **default in the contract**, never a hard constraint on a
> produced file. `FFT_LENGTH` is the single carrier of the spectral channel
> count.

---

<!-- _class: compact -->

# Review outcomes — 2026-09-14 (applied)

Answers given in the documentation review (`docs/bingo_schema.md` §6), **applied
in the generator + regenerated schema**; record: **ADR-0009**.

| # | Question | Outcome |
|---|---|---|
| 1 | Band split | **1 band by default**; more only with other receivers/backends |
| 2 | Channel count | `NUMBER_OF_CHANNELS` keeps the SDHDF meaning (spectral, `1500`); **RF chains are not in the file** — they live in the plan |
| 2b | Duplicate field | BINGO's `NUMBER_OF_SPECTRAL_CHANNELS` **removed**; `FFT_LENGTH` is the single spectral-channel field |
| 3 | Polarisation | **`XRYR`** — each feed's pols against a reference chain |
| 4 | Backend vocabulary | **`USRP`** confirmed (not `USRB`) |
| 7 | Calibration | **no `calibrator_beam_parameters`** — the calibrator has no beam |
| 8 | `HEADER_DEFINITION_VERSION` | stays **`4.0`**; `bingo-1.0` is the registry key |

**Still open:** other-libraries JSON layout · project-metadata location

> Note: SDHDF attribute strings are ASCII-only — descriptions must avoid
> non-ASCII characters (found while applying this).

---

<!-- _class: lead -->

# 4 · Design of the application

---

# Hexagonal architecture (ports & adapters)

```
                 ┌──────────────────────────────────────────┐
   CLI / GUI     │  adapters/   (h5py, sqlmodel, typer,     │
   notebooks  ──▶│               fastapi, netCDF4, ssh)     │
                 └───────────────┬──────────────────────────┘
                                 │ implements
                 ┌───────────────▼──────────────────────────┐
                 │  ports/  Protocol interfaces             │
                 │  StorageReader/Writer, SchemaRepository, │
                 │  ObservationRegistry, Launcher, Clock…    │
                 └───────────────┬──────────────────────────┘
                                 │ depends on
                 ┌───────────────▼──────────────────────────┐
                 │  application/  use cases                 │
                 │  create, validate, history, run,         │
                 │  scheduler, metrics, launch…             │
                 ├──────────────────────────────────────────┤
                 │  domain/  schema model, data model,      │
                 │  states, plan            (pure)          │
                 └──────────────────────────────────────────┘
```

---

# Why the boundaries hold

**Rules are tested, not conventions-by-hope**

- `domain/` never imports `adapters/`
- `application/` depends only on `ports/` — proven by injecting fakes
- the composition roots are the only place concrete adapters are wired

**What that buys us**

- the database, the storage backend and the launcher are **replaceable**
- use cases are testable without HDF5, without PostgreSQL, without hardware
- the same use cases serve the CLI, the notebook and the acquisition chain

---

# The stack as distributions (1/2)

**The engine and the catalog services** — all Python ≥ 3.11

| Project | Distribution | What it is |
|---|---|---|
| `src/bingo_sdhdf/` | `bingo-sdhdf` | **schema-driven engine** (read/write/validate/inspect/export) |
| `bingo_sdhdf_files/` | `bingo-sdhdf-files` | **catalog services + CLI** (DB ACCESS, file init/close) |
| `bingo_sdhdf_catalog/` | `bingo-sdhdf-catalog` | **web GUI + JSON API** over the catalog |
| `sdhdf_27/` | *(frozen line)* | Python 2.7-compatible reader/writer |

```bash
pip install bingo-sdhdf               # engine only — no applications inside
pip install bingo-sdhdf-files         # + catalog CLI
pip install bingo-sdhdf-catalog       # + web GUI
```

> The engine wheel ships **only the engine**. Applications were extracted out of
> it (sprints S2–S5) so that consumers can install exactly what they need.

---

# The stack as distributions (2/2)

**The acquisition stack** — the `uirapuru_telescope` uv workspace

| Project (`apps/…`) | Distribution | What it is |
|---|---|---|
| `uirapuru_acquire` | `uirapuru-acquire` | SKARAB controller / data source (py2.7-compatible subset) |
| `uirapuru_record` | `uirapuru-record` | stream → **SDHDF chunked writer** + catalog registration |
| `uirapuru_orchestrator` | `uirapuru-orchestrator` | starts/stops acquire + record |
| `uirapuru_control` | `uirapuru-control` | **control plane**: scheduler, telemetry, metrics, launcher |

**Packaging discipline**

- app code is launched as installed modules (`python -m uirapuru_record.…`) —
  decoupled from the filesystem layout, so it works locally and over SSH
- one workspace, one **committed lock** (`uirapuru_telescope/uv.lock`); the
  engine and the catalog are resolved as **path dependencies**
- CI builds all distributions and asserts their contents (7 wheels)

---

# The schema is the single source of truth

**How it works**

1. `schemas/sdhdf_v4.0.json` — the structural contract (hand-governed, generated
   by a tool, never edited structurally by hand)
2. `tools/generate_bingo_schema.py` — derives the BINGO variant from it
3. domain models consume the schema through `SchemaRepositoryPort`
4. validation, defaults, shapes and introspection all read the same document

**What it prevents**

- field lists duplicated between code and documentation (they drift)
- silent schema changes (a reproducibility test fails on drift)
- "works in the writer, fails in the reader" (both sides read the same contract)

**Consequence**

Adding a structural element is a **schema change first**, then a code change —
reviewable diff, same contract for every product line.

---

# Engineering quality — tests & gates

**Tests — 415 collected**, organised by concern:

`unit` · `integration` · `performance` · `legacy` · `operations` · `catalog` ·
`control` · `acquire` · `record` · `orchestrator`

**Gates — all must pass before merge**

```bash
ruff check . && ruff format --check .      # lint + format
mypy src …                                 # strict typing
pre-commit run --all-files                 # hooks incl. module-header check
pytest                                     # unit/integration/performance/legacy
mkdocs build                               # docs build
```

> The same gates run in CI, so a green local run is a strong predictor of a
> green pull request.

---

# Engineering quality — CI jobs

| Job | Purpose |
|---|---|
| `lint` | ruff + module docstring headers + strict mypy |
| `test` | pytest on **3.11 / 3.12 / 3.13** |
| `control` | focused control-plane suite (incl. E2E simulate) |
| `uv-workspace` | `uv lock --check` + `uv sync` + CLI smoke |
| `uv-build` | builds **all 7 distributions** and asserts wheel contents |
| `postgres` | catalog + acquisition E2E against a real **PostgreSQL 16** |
| `docs` | mkdocs build |
| `legacy-sdhdf-27` | py2.7 round-trip in a `python:2.7` container |

> The packaging regression that bit us — a wheel shipping without its JSON
> schemas — is now a CI failure, not a runtime surprise. Database behaviour is
> verified against the real server, and the legacy line runs in its own
> interpreter, isolated from the matrix.

---

<!-- _class: lead -->

# 5 · Create, read, validate, record

### The notebook walkthrough

---

<!-- _class: compact -->

# Notebook: a streaming acquisition

`notebooks/acquisition_streaming.ipynb` — the end-to-end use case:

| Step | What happens |
|---|---|
| 1 | **create** an empty BINGO file from the schema (`bingo-1.0`) |
| 2 | **fill metadata** with the builder (project, observer, backend, controller) |
| 3 | **set the data shape** `(n_int, n_pol, n_chan, n_bins)` |
| 4 | **streaming loop** — dumps appended as they arrive |
| 5 | **flush in batches** — chunked dataset, `read → append → write` |
| 6 | **record provenance** — one `history` line per flush |
| 7 | **validate** the final file against `bingo-1.0` |

```python
from bingo_sdhdf import factory
factory.create_sdhdf("obs.hdf", beams=28, bands=2)
report = factory.validate_sdhdf("obs.hdf", version="bingo-1.0")
print(factory.visualize_sdhdf("obs.hdf"))      # structure, metadata only
factory.record_history("obs.hdf", process="bingo_acquire", description="Recorded")
```

---

# The streaming pattern (and the h5py gotchas)

**Create-then-chunk**

```python
factory.create_sdhdf("obs.hdf")                 # default: BINGO variant
# a contiguous dataset cannot be resized → replace it with a chunked one
with h5py.File("obs.hdf", "r+") as f:
    path = "beam_0/band_0/astronomy_data/data"
    dset, attrs = f[path], dict(f[path].attrs.items())
    del f[path]
    new = f.create_dataset(path, shape=dset.shape, dtype=dset.dtype,
                           maxshape=(None, *dset.shape[1:]), chunks=True)
    new.attrs.update(attrs)                     # attributes must be re-applied
```

**Things we learned the hard way**

- `h5py` never chunks automatically when data is passed to `create_dataset`
- resizing requires `chunks=True` **and** `maxshape`
- re-creating a dataset **drops its attributes** — copy them explicitly
- the frequency axis is re-attached as a **dimension scale**, not an attribute
- reading with `lazy=True` keeps large waterfalls as handles, not arrays

---

# Results of the walkthrough

**The file the notebook writes**

- structure: `beam_0…beam_27` × `band_0/band_1` with full metadata
- data: `astronomy_data/data` with the streamed integrations
- provenance: `history` with **one line per flushed chunk** + `software_versions`
- validation: **0 errors** against `bingo-1.0`

**Same data, other consumers**

```python
doc = factory.read_sdhdf("obs.hdf", lazy=True)     # payloads on demand
factory.export_netcdf("obs.hdf")                   # obs.nc (optional extra)

import sdhdf_27                                    # legacy consumer
sdhdf_27.write_sdhdf(sdhdf_27.read_sdhdf("obs.hdf"), "copy.hdf")
```

> The recorded file is the **same artifact** the acquisition chain produces —
> the notebook is a rehearsal of the real pipeline, without hardware.

---

<!-- _class: lead -->

# 6 · Setting observation parameters

---

# Two layers of configuration

**Layer 1 — what goes *inside* the file**
`observation_metadata.json` — a template of SDHDF metadata: project,
observation, instrument, receiver, telescope, band, beam, controller.

**Layer 2 — how the session *runs***
`observation.toml` — the acquisition plan: hosts, devices, observation series,
channels, mezzanine settings.

```
observation_metadata.json   →  SDHDF file content (metadata + hashes)
observation.toml            →  acquisition behaviour (who runs what, where)
```

---

# Resolution order

Both layers resolve the same way — nothing is hardcoded:

```
schema defaults  <  configuration file  <  explicit overrides (CLI / API)
```

- the **schema** provides the default (reviewable, versioned)
- the **file** refines it for the session or the observation
- the **operator** can override per run from the CLI
- whatever wins is written **into the file**, so the artifact is self-describing

**Why two layers instead of one**

- file metadata belongs to the science artifact and is reviewed by the schema owners
- session plan belongs to operations (machines, ports, registers) and changes often
- keeping them separate means the plan can change without touching the format

---

# The metadata template

`refs/observation_metadata.json` — only fields that exist in `bingo-1.0`:

```json
{
  "project": { "REAL_USER": "...", "PROJECT_NAME": "...", "PROJECT_PI": "..." },
  "observation": { "OBSERVER": "...", "OBSERVATION_TYPE": "SCAN", "UTC_START": "None" },
  "instrument": { "NAME": "...", "MODEL": "Skarab", "BITSTREAM_NAME": "...", "BITSTREAM_HASH": "..." },
  "receiver": { "RECEIVER_NAME": "...", "DIAGRAM_FILE": "...", "DIAGRAM_HASH": "..." },
  "beams": [ { "LABEL": "beam_0", "FEED_ID": "0", "ALT": 42.0, "AZ": 10.0 } ],
  "band": { "LABEL": "band_0", "NUMBER_OF_CHANNELS": 1500 },
  "controller": { "IP": "[system]", "HOSTNAME": "[system]" }
}
```

**How it is used**

- `init_observation()` reads the template and writes the file
- a **`beams` list** drives the number of beam instances and their `ALT`/`AZ` rows
- `BITSTREAM_HASH` / `DIAGRAM_HASH` are **computed** (SHA-256) from the assets,
  never typed by hand

---

# The metadata template — `[system]` fields

The template declares *which* machine facts to capture; the engine fills them:

```json
"controller": { "IP": "[system]", "HOSTNAME": "[system]",
                "OS": "[system]", "KERNEL": "[system]",
                "PYTHON": "[system]", "GCC": "[system]" }
```

**Filled from the host at write time**

- hostname, user, OS, kernel
- Python / GCC versions
- HDF5, NumPy, Astropy versions
- IP and MAC of the acquisition machine

> A sentinel instead of a hardcoded value: the same template works on the
> development laptop and on the telescope controller.

---

# The session plan (`observation.toml`) — hosts & devices

Used by `uirapuru_control`: where each piece runs and what hardware is attached.

```toml
[hosts.skarab_controller]        # where the SKARAB software runs
ip = "192.168.10.1"; protocol = "ssh"
[hosts.monitor]                  # where the dashboard/telemetry lives
ip = "127.0.0.1"; tcp_bind = 8123

[devices.skarab_01]              # the hardware
mac = "00:0a:35:00:00:01"; bitstream = "inpe_decimation8_1k_fix.fpg"
docker = true
[devices.skarab_01.controller_parameters]
acc_len = 366210; fft_shift = 1023     # FPGA register values
```

Local or SSH is not hardcoded — the plan says *where*, the launcher decides *how*.

---

# The session plan — observations

```toml
[[observations]]                 # a series of observations
id = "01"; name = "uirapuru_first_light_01"
duration_s = 3600.0

[observations.mezzanine]         # signal-chain processing
decimation = 8; integration = 1; n_fft = 4096

[[observations.channels]]        # RF chains entering the backend
id = "01"; centre_frequency_mhz = 980.0
```

**Design points**

- unknown keys are **rejected** (`extra=forbid`) — typos fail loudly
- the plan is parsed into typed models, then into per-observation requests

---

# What the operator controls

| Section | Controls |
|---|---|
| `[hosts.*]` | where the controller software and the monitor run |
| `[devices.*]` | the hardware: MAC, bitstream, connection ports, docker |
| `controller_parameters` | FPGA register values (`acc_len`, `fft_shift`, `shift`) |
| `[[observations]]` | name, start, duration, description |
| `mezzanine` | decimation, integration, FFT length |
| `[[observations.channels]]` | RF chains entering the backend |

> One document describes a whole observing session — the operator edits a
> reviewed file instead of passing a dozen flags.

---

<!-- _class: lead -->

# 7 · Database

### The observation catalog

---

# Why a catalog at all?

The SDHDF file carries **everything about itself**. It cannot answer:

- *what exists?* — list observations without walking a filesystem
- *who did what?* — authorized users, attribution of observations and products
- *is this observation finished?* — open vs closed, `UTC_END` recorded
- *which files belong together?* — products registered per observation
- *may this person operate?* — OS-identity authorization

**So: a small, focused catalog**

- **source of truth for observations, users and products**
- **not** a replacement for file metadata — the file stays authoritative for
  science content and provenance
- database-agnostic: **PostgreSQL** in production, **SQLite** for dev/tests,
  same code path (the GUI and CLI only see ports)

---

# What the catalog stores

| Table | Contents |
|---|---|
| `project` | BINGO projects (id, name, PI, team, active) |
| `users` | catalog users; **`name` is unique** (the OS/machine identity) |
| `observations` | one row per observation: name, project, observer, file hashes, `date_start` / `date_end` (UTC_END), products |
| `observation_users` | many-to-many link (who was involved) |

**Identity model — the key design decision**

- **authentication = the OS (machine) user identity**: the machine login already
  authenticated the person → no password needed to operate
- an unregistered OS user is **denied**; there is **no auto-registration**
  (`users add` is the explicit entrypoint)
- an **optional password** (PBKDF2-SHA256, 200 000 iterations, per-user salt) is
  stored for the **web GUI login**; verification is constant-time and every
  failure returns the **same** error

---

# Provisioning the catalog

```bash
export BINGO_SDHDF_FILES_DB_URL=\
  postgresql+psycopg://bingo:******@db-host:5432/bingo

bingo-sdhdf-files db init     # create the catalog tables (idempotent)
bingo-sdhdf-files db status   # dialect, tables, row counts (exit 1 if incomplete)
```

- the `db` extra provides the `psycopg` driver; `BINGO_SDHDF_FILES_DB_URL` is
  the canonical variable (the legacy `BINGO_OPERATIONS_DB_URL` still works)
- CI runs the catalog **and** the acquisition E2E against a real
  **PostgreSQL 16** service; locally we use a container
- integration tests are **skipped** unless a dedicated `*test*` database is
  pointed at — they drop/recreate tables, so a guard prevents accidents

---

# Lifecycle policy — a closed observation is delivered data

**Closing** records `UTC_END` and the products (bitstream, diagram, SDHDF file).

**Re-opening** an observation that is closed is refused **before anything is
written** — the filesystem is not touched:

```bash
bingo-sdhdf-files run --folder <obs> --output obs.hdf
# refused: observation 'obs' is already closed
#   hint: pass --re-register to update the catalog entry
```

- `--re-register` makes the intent explicit
- with it, the products are **merged** (existing entries kept) — a
  re-registration never drops history
- the policy lives in the **port**, so SQLite and PostgreSQL behave identically

---

<!-- _class: compact -->

# The catalog GUI

`bingo-sdhdf-catalog` — FastAPI + Jinja2, deployed next to the database:

| Page | For |
|---|---|
| `/login` | sign in with a catalog password |
| `/observations` | list + filter (name, observer, open/closed) |
| `/observations/{name}` | detail: dates, observer, registered products |
| `/users` | **administrators**: add users, set/clear passwords |
| `/health` | catalog reachability + counts |
| `/api/v1/observations` | **JSON API** for scripts and dashboards |

**Design choices (ADR-0008)**

- it is an **adapter**: it never runs SQL, only the catalog ports
- signed session cookie + **CSRF token** per form; no CDN, no JS build step →
  works on an **isolated telescope LAN**
- chosen over Streamlit because the catalog needs an **API**, real
  authentication and CI testability
---

<!-- _class: lead -->

# 8 · `bingo_sdhdf_files`

### The catalog services and CLI

---

# What it is

**The companion project to the engine** — deliberately *outside* it:

- extracted from the engine distribution so `bingo-sdhdf` ships **only the engine**
- provides the services the engine should not own: **catalog + lifecycle tooling**
- depends on the engine through a **path dependency** (the engine is the library)

**CLI**

```bash
# create the file and register it in the catalog
bingo-sdhdf-files run --folder <obs-settings> --output obs.hdf

bingo-sdhdf-files users add --name operator     # explicit registration
bingo-sdhdf-files users passwd --name operator  # GUI password (--clear)
bingo-sdhdf-files whoami                        # OS user status
bingo-sdhdf-files db init | db status           # schema lifecycle
```

- `bingooperations` still works as a **deprecated alias** (compatibility window)
- the connection variable is `BINGO_SDHDF_FILES_DB_URL`, with the legacy
  `BINGO_OPERATIONS_DB_URL` honoured and warned about

---

# What `run` does (and why it is a use case)

```
observation-settings folder
 ├── observation_metadata.json
 ├── <BITSTREAM>            → SHA-256 → BITSTREAM_HASH
 └── <DIAGRAM_FILE>         → SHA-256 → DIAGRAM_HASH

run_observation()
 1. load + validate the metadata template
 2. hash the assets and fill the *_HASH fields
 3. auto-fill UTC_START (if unset) and UTC_END
 4. write the empty SDHDF file through SdhdfFileCreatorPort
 5. open the observation in the catalog
 6. close it: register UTC_END + products (bitstream, diagram, SDHDF)
```

**Why this shape** — the whole flow is a use case in `application/`, so it is
covered by tests with fakes; the engine and the database sit behind **ports**,
which means the same code path serves the notebook, the CLI and the acquisition
chain.

---

# How the projects fit together

```
                    ┌───────────────────────────┐
                    │   bingo-sdhdf (engine)    │  schemas + h5py I/O
                    └────────────┬──────────────┘
                                 │ read/write
        ┌────────────────────────┼─────────────────────────┐
        │                        │                         │
┌───────▼──────────────┐  ┌──────▼──────────────────┐  ┌───▼──────────────────┐
│ bingo-sdhdf-files    │  │ uirapuru_record          │  │ sdhdf_27 (frozen)    │
│ catalog + CLI        │◀─│ stream → SDHDF + catalog │  │ py2.7 read/write     │
└───────┬──────────────┘  └──────▲──────────────────┘  └──────────────────────┘
        │ ports                  │ data stream
┌───────▼──────────────┐  ┌──────┴──────────────────┐
│ bingo-sdhdf-catalog  │  │ uirapuru_acquire         │
│ web GUI + JSON API   │  │ SKARAB control + source  │
└──────────────────────┘  └──────────────────────────┘
                                 ▲ starts/stops
                          ┌──────┴──────────────────┐
                          │ uirapuru_orchestrator   │
                          │ uirapuru_control        │
                          └─────────────────────────┘
```

**One engine, many consumers** — none of them duplicate the schema or the I/O.

---

<!-- _class: lead -->

# Status & next steps

---

# Where the project stands — delivered

| Area | State |
|---|---|
| SDHDF v4.0 engine (read/write/validate/inspect/export) | ✅ phases 0–9 |
| BINGO variant schema `bingo-1.0` | ✅ generated (proposal for review) |
| Provenance (`history`, `software_versions`) | ✅ |
| Legacy Python 2.7 line + interop tests | ✅ |
| Catalog (SQLite/PostgreSQL), policy, provisioning | ✅ phase 11 |
| Catalog CLI + web GUI + JSON API | ✅ |
| Acquisition chain (acquire/record/orchestrator/control) | ✅ simulate + E2E |
| CI: lint, typing, 3 Python versions, Postgres, py2.7, packages, docs | ✅ |

> The whole chain — from a schema change to a validated SDHDF file registered in
> the catalog — runs today **without hardware**, in CI and locally.

---

# Where the project stands — next

**Blocking the science**

- **Phase 10 — validation with real BINGO data** and rollout
- **Field validation (First Light)** with the real SKARAB: `casperfpga`-based
  Python 2.7 environment and a real SPEAD stream

**Blocking the format freeze**

- apply the **schema review outcomes** (2026-09-14) to the generator and
  regenerate `bingo_sdhdf_v1.0.json`
- still open: project-metadata location, calibrator beam parameters,
  other-libraries JSON layout

**Smaller, non-blocking**

- optional catalog extras: per-role access, product hashes surfaced in the GUI,
  bearer tokens for the API

---

# How to start (contributor)

```bash
git clone …/bingo-sdhdf && cd bingo-sdhdf
python -m venv .venv && source .venv/bin/activate
pip install -e .                        # engine
pip install -e "bingo_sdhdf_files[db]"  # catalog + PostgreSQL driver
pip install -e "bingo_sdhdf_catalog"    # web GUI
pip install -e ".[dev]"                 # test/doc tooling
pre-commit install

pytest                                  # 415 tests
mkdocs serve                            # documentation site
```

**Uirapuru apps (uv workspace)**

```bash
cd uirapuru_telescope && uv sync
uv run uirapuru_control --help
pytest -m postgres                      # needs a dedicated *test* database
```

**Conventions** — `AGENTS.md`: module docstring header, builtin-type annotations,
no f-strings inside logging calls, `_` for unused loop variables.
**Design records** — `docs/adr/` (8 ADRs).

---

<!-- _class: lead -->

# Discussion

## Open questions for the collaboration

1. **BINGO schema**: confirm the 2026-09-14 answers and freeze v1.0
   (band count, channel semantics, polarisation type, duplicated fields)
2. **Project metadata**: `primary_header` vs a dedicated table?
3. **Calibration model**: do we need `calibrator_beam_parameters`?
4. **Other libraries**: confirm the JSON layout
5. **Field plan**: who runs the First Light validation, on which machine?
6. **Catalog**: who are the administrators, which machine hosts the GUI?

---

<!-- _class: lead -->
<!-- _paginate: false -->

# Thank you

**Repository:** `bingo-collaboration/bingo-sdhdf`
**Docs:** `docs/` (mkdocs site, 8 ADRs, user guides, API reference)
**Plan & progress:** `.promps/barosil.md`

Questions, corrections and schema review are welcome —
the format is only useful if the collaboration agrees on it.
