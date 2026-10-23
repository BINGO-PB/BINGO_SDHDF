# Changelog

All notable changes to this project are documented in this file. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **Incremental writes, per-integration time and the repair endpoint
  (2026-10-11, ADR-0011).** Three review findings, fixed together because they
  are the same question — what the *file* says about the session that produced
  it:
  - **the schema now declares the on-disk layout** (`dtype`, `maxshape`,
    `chunks`) for every dataset, read from the reference template, and the
    writer/reader honour it. The waterfall was being written contiguous even
    though SDHDF v4.0's own template declares it resizable with one integration
    per chunk — which is why every flush had to rewrite the file;
  - **`StorageAppenderPort` + `Hdf5Appender`** (and `append_integrations`,
    `append_history`, `append_software_version`, `factory.append_integrations`)
    grow a file *in place*: one integration costs 1.0 ms against 659 ms for a
    rewrite of the same 69.6 MB file. `NUMBER_OF_INTEGRATIONS` is kept truthful
    on every append, and a legacy (contiguous) file raises
    `AppendNotSupportedError` → `record_history` falls back to read-modify-write
    with a warning naming `repair --rebuild-layout`;
  - **a per-integration time axis**: `astronomy_data/time` and
    `calibrator_data/time` (`sdhdf_class="sdhdf_timestamp"`, seconds since
    `UTC_START`, unit `s` — MJD before 2026-10-23, see *Changed* above),
    made a dimension scale and attached to the waterfall's
    `time` dimension, exactly like `frequency`. SDHDF v4.0 labels the axis but
    carries no values for it;
  - **`OBSERVATION_STATUS`** (`open`/`closed`/`aborted`) in
    `metadata/primary_header`: an interrupted session is now *readable* as one
    instead of being indistinguishable from a finished file;
  - **`bingo-sdhdf-files repair`**: `--check` (read-only diagnosis, exit 1 when
    the file needs repair), `--dry-run`, `--status closed|aborted`, `--utc-end`
    and `--rebuild-layout`. The engine exposes `inspect_sdhdf`/`repair_sdhdf`:
    read-only findings, then status + `UTC_END` (from the last integration's
    time offset resolved against `UTC_START`) + a `sdhdf repair` history row.
    Nothing is ever discarded.

### Changed

- **Repository URLs point at the real org (2026-10-23).** `[project.urls]` (the
  engine and both companion distributions), `mkdocs.yml` (`repo_url`/
  `site_url`) and the slide deck named `bingo-collaboration/bingo-sdhdf`; the
  repository is `BINGO-PB/BINGO_SDHDF`.
- **One uv workspace, one `uv.lock`, and uv-based CI (2026-10-23).** The
  engine (`bingo-sdhdf`, root), `bingo-sdhdf-files` and `bingo-sdhdf-catalog`
  now form a uv workspace (`pyproject.toml`): the two companions resolve the
  engine through `[tool.uv.sources]` (`workspace = true`) instead of a path
  dependency, `[dependency-groups] dev/docs` describe the development
  environment (`uv sync`, `uv sync --group docs`), and a single committed
  `uv.lock` pins all three distributions for every Python version in the
  matrix. CI and the release workflow use `uv sync --locked` / `uv run` /
  `uv build` instead of `pip install -e` + `python -m build`, so the pipeline
  installs exactly what a developer installs — the previous unpinned install
  is what let CI pick up SQLAlchemy 2.1/SQLModel 0.0.48 alone and fail with
  *"Datetime values must have timezone information"*. A local `uv-lock`
  pre-commit hook keeps the lockfile fresh, and `check-yaml` runs with
  `--unsafe` so `mkdocs.yml`'s `!!python/name:` tag no longer fails the hook.
  The `dev`/`docs`/`netcdf` extras stay declared for pip consumers.
- **The catalog's datetime columns are declared `NaiveDatetime` (2026-10-23).**
  `Observations.date_start`/`date_end` store UTC without an offset (the SDHDF
  header format is `YYYY-MM-DDThh:mm:ss`). SQLModel ≥ 0.0.43 maps a plain
  `datetime` field to a timezone-aware column and then rejects the naive
  values the CLI, the engine and the recorder hand it; annotating the fields
  with pydantic's `NaiveDatetime` states the intent and keeps them working
  with current SQLModel/SQLAlchemy instead of pinning them back.
- **The per-integration time axis is now seconds since `UTC_START`
  (2026-10-23, ADR-0011 §3).** `astronomy_data/time` and
  `calibrator_data/time` carried MJD (`float64`, unit `d`); because the
  acquisition cadence is sub-second, a `float64` MJD at ~6e4 days could not
  represent adjacent integrations distinctly and the axis lost monotonicity.
  The scale is now `float64` **seconds since the file's `UTC_START`**
  (`UNIT = "s"`, new `EPOCH = "UTC_START"` attribute, description
  "seconds since UTC_START"). `append_integrations`/`append_waterfall` take
  `times_s` instead of `times_mjd`, `RepairReport.last_mjd` became
  `last_offset_s`, `mjd_to_utc` became `offset_to_utc(utc_start, seconds)`, and
  `inspect_sdhdf` reports a time axis whose `UTC_START` is empty as a finding.
  Files written with the old MJD axis are not reinterpreted.
- **The Uirapuru applications left this repository (2026-09-20).**
  `uirapuru_control`, `uirapuru_acquire`, `uirapuru_record` and
  `uirapuru_orchestrator` (the former top-level `uirapuru_telescope/` uv
  workspace) now live in the separate **UIRAPURU** project, together with
  their tests, the E2E notebook, the observation plans of `examples/` and the
  Uirapuru design documents. They consume this engine (and the catalog) as git
  dependencies of this repository, so `bingo-sdhdf` is a **pure standalone
  engine/library** again: the wheel, the ruff/mypy scope, the pytest suite,
  the CI jobs (the `control`, `uv workspace` and four member `uv build`
  entries are gone), the mkdocs site and the `spead2` dev dependency were all
  trimmed accordingly. Historical records (ADR-0005/0006/0008, the older
  changelog entries below) are kept as written, with relocation notes.

### Added

- **Device profile: the hardware truth is read where the file lives
  (2026-09-20).** `observation.toml` names the profile
  (`[acquisition] device_profile` → `<launcher.profile_dir>/<name>.config.yaml`
  on the acquisition machine) and the SKARAB app reads it: board IP(s), the FPG
  path and `upload`, and the register values now come from that one file, which
  the plan never repeats. The app gained `--profile`/`--profile-dir`,
  `--spead-dest-host`/`--spead-dest-port` (filling the `spead.registers` slots
  the profile ships as `null`, so the board is finally told where the receiver
  listens) and `--no-upload` (drive the design already loaded:
  `upload_to_ram_and_program` vs `get_system_information`). IPv4 register values
  are coerced to the 32-bit integer the firmware expects, which also fixes
  `--init dest_ip=10.0.7.20`. Precedence is **defaults < profile < TOML < CLI**;
  a profile that is named but missing is fatal on real hardware and only a
  warning under `--simulate`. The control plane carries the facts through
  `ObservationRequest` → `AcquisitionSpec` → `uirapuru_orchestrator`
  (`--device-profile`, `--device-profile-dir`, `--spead-dest-host`,
  `--spead-dest-port`, `--no-upload`). New `profile` extra (`pyyaml`) on the
  acquire member.
- **Payload layout of the SPEAD data item `0x1800` (decided 2026-09-20).** The
  item is handled as an **addressed data item** (address `0` = start of the heap
  data area, reassembled by `spead2` from `0x8002`/`0x8003`/`0x8004`) and its
  bytes are kept verbatim before any decoding, so the raw payload can be
  inspected for every heap. Decoding goes through
  `uirapuru_acquire.receiver.payload.PayloadLayout`: each clock cycle carries
  **two channels of four products** -- `XX`, `YY`, `Re XY*`, `Im XY*` -- so the
  payload is a stream of `channels x 4 products`. The auto-correlations keep the
  unsigned transport dtype and the two cross products are re-viewed as signed
  (`>i4`), so no byte is touched. `words()` is the raw bus view, `channels()`
  splits the four products, `n_channels()` counts them and `spectrum()` projects
  one product (or the raw order) onto the `URPU` spectrum. Three points remain
  **pending a capture**: the byte order inside each word, the channels per heap
  (8192 B = **512** channels by this layout, against `nchannels = 1024` in the
  plan) and whether the payload needs the BRAM interleave + `fftshift`. The
  conformance tests stay skipped until the capture lands in
  `tests/acquire/data/`. **Known gap:** the fake emitter still writes a flat
  pol-major payload, so the loopback exercises the plumbing rather than the
  channel/product layout.
- **Uirapuru acquisition over real SPEAD (INAF / SPEAD-64-48, 2026-09-15).**
  The acquisition chain now carries a genuine SPEAD stream instead of
  synthetic in-process frames:
  - `uirapuru_acquire` was split in two layers: `skarab/` (the SKARAB control,
    FPG loading and stream emission — the **only** part that runs from the
    conda Python 2.7 environment) and `receiver/` (the Python 3 SPEAD receiver,
    which never needs the restricted environment), plus two consoles:
    `uirapuru-skarab-control` and `uirapuru-acquire`.
  - new `SpeadStreamServer` emits the INAF item map (heap counter/length,
    payload offset/length as 48-bit immediates, timestamp/centre frequency/
    integration time/sync/clock, and the `0x1800` addressed data item) with
    `spead2.Flavour(4, 64, 48, 0)` — byte-identical to the captured reference
    header `0x530402060000000b`;
  - new `SpeadFrameSource` decodes that stream (`ItemGroup` declared locally,
    ring buffer, per-chunk batching, statistics, incomplete heaps dropped) and
    republishes `URPU` frames downstream;
  - the orchestrator now starts **three** children (control → receiver →
    recorder), or two in the `bram` mode where the controller streams directly.
- **Session plans with calibration mode (2026-09-15).** `observation.toml`
  gained a `[session]` (one SDHDF file per session), per-device
  `source`/`spead_port`/`stream_transport`, a per-observation
  `mode = "sky" | "hot" | "warm" | "cold"` and a `[metadata]` block carrying
  the SDHDF groups (no external metadata JSON). `sky` fills `astronomy_data`;
  `hot`/`warm`/`cold` append `calibrator_data` **to the same file**, flip
  `primary_header.CALIBRATION_MODE` and record the load in the history.
- **`01_E2E_BINGO_SDHDF.ipynb`**: driven only by `notebooks/observation_example/`,
  it runs the whole session (durations read from the TOML), shows the catalog
  registration, the file structure/metadata, the validation report and the
  waterfall (drifting line vs. flat hot load).

### Changed

- **One configuration file: `observation.toml` is the single source of truth
  (2026-09-19).** `uirapuru_control.toml` was **removed** (it existed in three
  identical copies) and its sections — `control`, `scheduler`, `launcher`,
  `metrics`, `telemetry` — moved into the observation plan, which is what
  `run`/`status`/`check-remote` now parse: `--config` is gone and `--plan` is
  required by all three. `[hosts.*]` (informational only, duplicating the
  launcher and the monitor) and `[devices.*]` (hardware values) were removed:
  the hardware now lives in the **device profile YAML** on the acquisition
  machine, named by `[acquisition] device_profile`, and the plan keeps only the
  decisions the run owns (`source`, `stream_transport`, `spead_host`/
  `spead_port`, `upload_fpg`). `SkarabConfig` gained `profile`; its resolved
  `fpg`/`registers` stay empty until a run reads the profile YAML. Plans using
  a removed section now fail with the exact replacement to use.
- The control launchers now **pump the subprocess output into the control
  logs** (it used to be discarded), so the fake board, the receiver and the
  recorder are visible while a session runs.
- The simulated board produces a drift-scan waterfall (bandpass + noise + a
  drifting line; calibration loads raise the continuum and drop the line).
- `spead2` and `matplotlib` were added to the `dev` extra.

- **The legacy SDHDF v1.9 fixture is no longer versioned (2026-09-15).**
  `data/uwl_190830_222632.hdf` (423 MiB) is now git-ignored and documented in
  `data/README.md`; publishing the repository required removing it from the
  whole history (GitHub rejects files larger than 100 MiB). No test or module
  depended on it — only the migration guide referenced it.
- **BINGO v1.0 schema review applied (2026-09-14, ADR-0009).** The reviewed
  contract is now generated into `schemas/bingo_sdhdf_v1.0.json`: **1 band by
  default** (`NUMBER_OF_BANDS = 1`; more bands remain valid with other
  receivers/backends), **`POLARISATION_TYPE = XRYR`** (each feed's pols against
  a reference chain), the BINGO-added **`NUMBER_OF_SPECTRAL_CHANNELS` removed**
  (`FFT_LENGTH` is the single carrier of the spectral channel count), and
  `NUMBER_OF_CHANNELS` keeps its SDHDF v4.0 meaning (spectral channels, `1500`).
  The 4 RF chains entering the backend stay in the acquisition plan
  (`observation.toml`), not in the file. API/CLI defaults follow (`bands=1`),
  the prose typo `USRB` was corrected to `USRP`, and no
  `calibrator_beam_parameters` table is added (the calibrator has no beam).
- **Companion application split out and renamed (S5–S7).** The former in-tree
  `BingoOperations` (`src/bingo_operations/`) is now the top-level
  `bingo_sdhdf_files` project (distribution `bingo-sdhdf-files`), so the
  engine ships only the engine: `typer`, `sqlmodel` and the `db` extra
  (`psycopg`) are no longer engine dependencies.
- **Catalog provisioning and PostgreSQL validation (S7).** New
  `bingo-sdhdf-files db init` / `db status` commands provision and inspect
  the catalog schema; the CLI name and the connection env var
  (`BINGO_SDHDF_FILES_DB_URL`) were renamed with a compatibility alias and
  fallback (`bingooperations`, `BINGO_OPERATIONS_DB_URL`). The catalog is now
  exercised against a real PostgreSQL 16 server in CI.
- **Uirapuru applications moved (S2–S4)** into the `uirapuru_telescope` uv
  workspace (`apps/*`, launched as installed modules via `python -m`) and out
  of the engine distribution.
- **Acquisition path validated on PostgreSQL (S8).** The control E2E
  (`control` → `uirapuru_orchestrator` → `uirapuru_record`) now also runs with
  the catalog on a real PostgreSQL server: new `postgres` pytest marker
  (`BINGO_TEST_POSTGRES_URL`, skipped by default) and a CI job that runs
  `pytest -m postgres`.
- **Production builds validated per distribution (S9).** CI builds all six
  distributions with `uv build` — the engine, the catalog and the four
  Uirapuru members — and asserts the wheel contents (the engine wheel must
  bundle the JSON schemas, each project wheel its package modules).
- **Catalog policy (S10).** A closed observation is delivered data: re-running
  `bingo-sdhdf-files run` for it is refused *before anything is written* unless
  `--re-register` is given, and the products are then merged (existing entries
  kept, `kind:path` union). Passwords are rotatable
  (`users passwd --name … [--clear]`) and verifiable through the new
  `authenticate()` port method for the future GUI login.
- **Catalog GUI (S11).** New top-level project `bingo_sdhdf_catalog`
  (distribution `bingo-sdhdf-catalog`, script `bingo-sdhdf-catalog`): a FastAPI
  + Jinja2 web application over the catalog — session login with the catalog
  password policy, observation list/detail with registered products,
  administrator user management and a `/api/v1` JSON API — implemented as a
  hexagonal adapter on the existing ports (see ADR-0008).

### Fixed

- **Three defects that only the first CI run on GitHub could reveal
  (2026-09-15).** (a) `uirapuru_telescope/uv.lock` was stale after the sprint
  added the acquire `spead` extra, so the `uv workspace` job failed on
  `uv lock --check`; (b) `test_cli_run_without_plan_requires_plan` asserted the
  literal `--plan` in the raw output, but `rich` colors the option and splits
  it with escape codes whenever color is enabled (as on CI) — the assertion now
  strips ANSI styling and collapses wrapping; (c) the Python 2.7 syntax guard
  in the legacy job used `f["']` without a word boundary and flagged
  `path = "_sdhdf27_selftest.hdf"` (the repo test already used
  `(?<![A-Za-z0-9_])f["']`).
- **`sdhdf_27` writes `DIMENSION_LABELS` on h5py 2.10 (2026-09-15).** The
  frozen legacy line assigned a `dtype=object` array to the attribute, which
  h5py < 3 rejects (`Object dtype dtype('O') has no native HDF5 equivalent`) —
  i.e. the Python 2.7 environment could not write an SDHDF file at all. It now
  falls back to `h5py.special_dtype(vlen=str)`, the very type h5py 3 builds
  from an object array, so readers see no difference. Verified in a real
  `python:2.7-slim` container with h5py 2.10.0 / numpy 1.16.6.

### Added

- **Phase 11 — DB ACCESS initial delivery:** a new decoupled application,
  **BingoOperations** (`src/bingo_operations/`), with a typer CLI
  (`bingooperations run --folder … --output …` and `bingooperations users
  add`). `run` turns an observation-settings folder (metadata JSON +
  `BITSTREAM` + `DIAGRAM_FILE`) into an empty SDHDF file with metadata and,
  when a database is configured, opens/closes the observation in a sqlmodel
  catalog and registers its products. Architecture: hexagonal
  (`ObservationRegistryPort`/`SecretStorePort`/`SdhdfFileCreatorPort`), with
  a `PostgresObservationRegistry` adapter (SQLite for dev/tests, PostgreSQL
  via the optional `db` extra), PBKDF2-SHA256 password hashing, and the SDHDF
  file created through a port adapter over `bingo_sdhdf.factory`.
- BINGO schema additions (via `tools/generate_bingo_schema.py`): beam
  `ALT`/`AZ` (`float64`, `deg`) in `beam_parameters`; auto `UTC_END`
  (`|S19`) in `primary_header`; `UTC_START` widened to `|S19`. The
  observation-metadata template (`refs/observation_metadata.json`) carries
  `UTC_END` and beam `ALT`/`AZ`.
- `.promps/BINGO.erd` filled: `Users`, `Project`, `Observations` tables with
  relationships, mapped to sqlmodel models (`adapters/postgres/models.py`).
- Tests (`tests/operations/`): schema fields, hashing, SQLite repository
  (authorized access, project ensure, observation lifecycle), `run`
  end-to-end against `bingo-1.0`, and CLI via `typer.testing.CliRunner`.
- Packaging: `bingo_operations` added to the wheel, `bingooperations` console
  script, `typer`/`sqlmodel` base dependencies, optional `db` extra
  (`psycopg[binary]`), and mypy covers both packages.
- Docs updated: ADR-0004 status → *accepted (initial delivery)*, database
  access guide with the real CLI, API reference for `bingo_operations`,
  requirements traceability (DB ACCESS rows), and implementation plan
  (Phase 11 progress).
- **Phase 11 refinements:** observation close/registration is now
  **automatic and does not require database authentication** — `bingooperations
  run` no longer takes `--user`/`--password` (the observer name is read from
  the metadata; `authorize` is kept for the future GUI login); **ALT/AZ are
  per-beam** — a `beams` list in the observation metadata fills each
  `beam_parameters` row and drives the number of beam instances (with a
  single-`beam` fallback that preserves the instanced row count).
- **OS-identity authentication:** authentication now uses the **machine
  (OS) user** (`getpass.getuser()` via `MachineIdentityPort`/
  `SystemMachineIdentity`). `ObservationRegistryPort.authorize_machine`
  resolves the catalog user by name and **does not auto-register** (an
  unregistered OS user is denied); `bingooperations users add` is the
  **registration entrypoint** (password optional, stored hashed for a future
  GUI login) and `bingooperations whoami` reports the machine user's
  registration status. `bingooperations run` records the OS user as the
  observer.
- **Acquisition System (Phase 12, initial testable skeleton):** three
  decoupled top-level applications for the Uirapuru telescope —
  `uirapuru_acquire/` (controller in the py2.7+py3 common subset: TOML/CLI
  config, `--daemon`, logging to `/var/log/uirapuru/`, ANSI status, load FPG
  on SKARAB via a `casperfpga` adapter or a simulated controller, UDP
  stream server with a large buffer), `uirapuru_record/` (Python ≥ 3.12
  client: UDP receiver with a large buffer → SDHDF waterfall via
  `bingo_sdhdf` + catalog registration via `bingo_operations`), and
  `uirapuru_orchestrator/` (starts/stops both processes). ADR-0005 documents
  the architecture. Tests in `tests/acquire`, `tests/record`,
  `tests/orchestrator` (incl. an end-to-end `--simulate` run that produces a
  valid SDHDF and a catalog entry).
- **SDHDF NEXT SPRINT (storage engine):** optional gzip/bitshuffle
  compression — `DatasetSchema`/`DatasetNode` gain `compression`/
  `compression_opts`, `SdhdfBuilder(compression=…)` applies the filter to the
  data-array classes, and the reader preserves filters across
  read-modify-write. Best-effort parallel write (`Hdf5Writer.write(…,
  parallel=True)`) uses the mpio driver when `mpi4py` is importable and falls
  back to serial otherwise; `tools/build_parallel_h5py.sh` + `make env-mpi`
  provision the `bingo-sdhdf-mpi` conda env (MPI-enabled h5py).
  `primary_header` gains `FILE_CREATED` (UTC, stamped when unset, preserved
  across rewrites) and `FILE_SIZE` (bytes, refreshed on close). Tests in
  `tests/unit/test_compression.py` and `tests/unit/test_file_metadata.py`.
- **Acquisition NEXT SPRINT:** `uirapuru_acquire/application/factory.py`
  (`build_pipeline`) is a DI composition root selecting the controller
  (fake/casperfpga), frame source (**BRAM** via `read_bram_frame`, mirroring
  the PERALEX tutorial, or **SPEAD**) and transport (**Unix socket**
  AF_UNIX datagram — `UnixStreamServer`/`UnixStreamReceiver` with retry and
  cleanup — or **UDP**) from config. CLIs expose `--mode bram|spead`,
  `--transport udp|unix`, `--unix-socket`, `--flush-interval`,
  `--compression`; the orchestrator passes them through. `SdhdfRecordSink`
  now flushes in **chunks** (`flush_interval`), writing the waterfall and
  appending a `metadata/history` row per chunk. ADR-0006 documents the
  decisions. New tests: `tests/acquire/test_bram.py`,
  `tests/acquire/test_factory.py`, `tests/acquire/test_unix_stream.py`,
  `tests/record/test_unix_receiver.py`, and chunked/compression cases in
  `tests/record/test_sdhdf_writer.py`.

### Added

- Documentation depth & discoverability (Phase 8 follow-up): a requirements
  traceability page (`docs/reference/requirements-traceability.md`) mapping
  every `todo.md` requirement to status, docs, code, and tests (the brief is
  inlined via `pymdownx.snippets`, no drift), and a glossary
  (`docs/reference/glossary.md`) of SDHDF/BINGO terms and acronyms. New nav
  entries in `mkdocs.yml` and quick links on `docs/index.md`.
- DB ACCESS design proposal (from `todo.md` § DB ACCESS, superseded by the
  Phase 11 delivery above): ADR-0004
  (`docs/adr/0004-database-access-layer.md`) and a user guide
  (`docs/user-guide/database-access.md`).

### Added

- Project scaffolding: `pyproject.toml`, repo governance docs, tooling
  configuration (Phase 0).
- SDHDF v4.0 structural JSON schema and Pydantic schema meta-model, loaded
  through a `SchemaRepositoryPort` / JSON adapter (Phase 1).
- `AGENTS.md`: design decisions and quality standards (module docstring
  header convention, type-annotation policy, logging conventions,
  loop-variable naming), enforced via `ruff` (`G` rule set) and a new local
  pre-commit hook (`tools/check_module_header.py`).
- SDHDF v4.0 I/O engine (Phase 2): domain content-tree data model
  (`domain/data_model.py`), `StorageReaderPort` / `StorageWriterPort`,
  h5py-backed reader/writer adapters, and `read_sdhdf` / `write_sdhdf` use
  cases with a composition-root factory. Reader supports lazy dataset
  payloads; writer reproduces the reference template's attribute triplets,
  dimension labels, and dimension scales (`make_scale` / `attach_scale`).
- Schema meta-model now captures the full per-node attribute contract
  (`AttributeSchema` + `attributes` on groups/datasets), generated by
  `tools/generate_v4_schema.py`, keeping the JSON schema the single source
  of truth for both structure and attribute conventions.
- BINGO SDHDF schema variant: `schemas/bingo_sdhdf_v1.0.json` (registry key
  `bingo-1.0`), a complete schema derived from the v4.0 base via
  `tools/generate_bingo_schema.py`, with BINGO-typical defaults, filled
  placeholder configuration/observation tables, and BINGO-specific fields in
  `beam_parameters` / `band_parameters`. Design proposal in
  `docs/bingo_schema.md` (for collaboration review).
- BINGO hardware/software metadata: backend identity and firmware
  (`NAME`/`MODEL`/`SN`, `BITSTREAM_NAME`/`BITSTREAM_HASH`, `CONNECTION_TYPE`)
  and receiver diagram (`DIAGRAM_FILE`/`DIAGRAM_HASH`) in `configuration`;
  a new `configuration/controller_configuration` table (host, OS/toolchain,
  acquisition software and library versions); project metadata
  (`REAL_USER`, `PROJECT_NAME`, `PROJECT_DESCRIPTION`, `PROJECT_PI`) in
  `primary_header`.
- Enumerated BINGO fields: `FieldSchema` gains `values` (allowed values) so
  the schema can express enums. Backend `MODEL` is now
  `Skarab / USRP / Callisto / SDR / Other` and `CONNECTION_TYPE` is
  `1GbE / 10GbE / 40GbE / USB / SERIAL / PCIe / Other` (SHA256 hashes
  confirmed in `|S64`).
- `application/libraries.py::LibraryResolver`: fills
  `OTHER_PYTHON_LIBRARIES` / `OTHER_C_LIBRARIES` `KEY=VALUE` pairs from a
  list of library names and/or a JSON config file (Python versions via
  `importlib.metadata`, C versions from the config).
- Schema-driven file creation: `domain/data_model.py::build_document` builds
  an empty content tree from a schema (instantiating repeatable `beam`/`band`
  groups), `application/create.py::SdhdfBuilder` fills table rows, data
  arrays (shapes derived from `band_parameters`), and other libraries, and
  `factory.create_sdhdf` writes an empty BINGO file (with `|S8` widened
  `primary_header` fields so the `BINGO` default fits).
- Validation & introspection (Phase 3): `application/validate.py` — schema
  validator producing `ValidationReport` of errors/warnings (missing/
  unexpected groups and datasets, `SDHDF_CLASS` mismatches, table-field and
  enum violations); `application/visualize.py` — metadata-only hierarchical
  tree renderer; wired as `factory.validate_sdhdf` / `factory.visualize_sdhdf`.
- History & provenance (Phase 4): `application/history.py` — `HistoryRecorder`
  (implements `HistoryRecorderPort`) appends `metadata/history` and
  `metadata/software_versions` rows with defaulted UTC date/host, plus
  `query_history` / `query_software_versions`; `application/rows.py` shares
  table-row helpers with the builder; wired as `factory.record_history` /
  `factory.record_software_version` / `factory.query_history` /
  `factory.query_software_versions`. BINGO schema widens `history` /
  `software_versions` fields (e.g. `PROCESS` `|S64`, `PROCESS_LOG` `|S256`) so
  real provenance text round-trips intact.
- netCDF4 export adapter (Phase 5): `adapters/netcdf4/exporter.py` —
  `NetcdfExporter` (optional `netcdf` extra, lazy import) maps groups to
  netCDF4 groups, data arrays to variables, and tables to groups with one
  variable per column over a `row` dimension; SDHDF triplet attributes become
  flat `NAME` / `NAME_unit` / `NAME_description` attributes. Wired as
  `factory.export_netcdf`.
- Unit tests for the data model and schema attribute contract; integration
  tests for round-trip fidelity against `refs/sdhdf_template_v4.0.hdf`; unit
  tests for the BINGO schema variant (defaults, extensions, structural
  identity with v4.0, generator reproducibility).
- Legacy line (Phase 6): `sdhdf_27/` — a frozen-scope HDF5 reader/writer
  written in a Python 2.7 + 3.x compatible subset (no type annotations,
  f-strings, or dataclasses), interoperable with the modern line at the file
  level: `reader.py` loads an SDHDF file into a dict tree and `writer.py`
  reproduces the shared triplet-attribute and compound-table conventions.
  Excluded from ruff and outside `src/` (so mypy/hooks ignore it). Tests in
  `tests/legacy/` cover round-trip, modern→legacy→modern file interop
  (validated against `bingo-1.0`), and a Python-3-only syntax lint guard.
- Test-suite completion (Phase 7): port-contract tests with mocked ports
  (`tests/unit/test_ports.py`), adapter edge-case tests
  (`tests/unit/test_hdf5_edges.py`, `tests/unit/test_rows.py`), full
  read→modify→write integration cycles (`tests/integration/test_read_modify_write.py`),
  and a `performance`-marked suite (`tests/performance/test_waterfall_io.py`)
  covering large waterfalls, chunked-storage reads, and memory-bounded lazy
  reads. Coverage rose to ~99% (163 tests); a `performance` marker was added
  to the pytest config.
- Documentation (Phase 8): mkdocs site (`mkdocs.yml`, new `docs` extra) with
  an auto-generated API reference (`docs/api/reference.md` via
  `mkdocstrings[python]`), a home page with an architecture diagram, and
  repo-level docs (implementation plan, `AGENTS.md`, `CHANGELOG.md`,
  `LICENSE`) inlined without drift via `pymdownx.snippets`. Added
  architecture decision records (`docs/adr/0001-hexagonal-architecture.md`,
  `0002-dual-product-line-sdhdf-27.md`,
  `0003-json-schema-single-source-of-truth.md`) and a user guide
  (`docs/user-guide/`: quickstart, schema customization, legacy line,
  SDFITS migration). `README.md` rewritten and cross-linked; `CONTRIBUTING.md`
  gained architecture/ADR and documentation sections; `MANIFEST.in` now ships
  `AGENTS.md`, `mkdocs.yml`, and `docs/**`; `site/` ignored; `docs/` excluded
  from ruff (markdown code fences are illustrative).

### Changed

- CI/CD & packaging (Phase 9): CI now runs a `lint` job (ruff, module
  headers, mypy) plus a `test` matrix on Python 3.11–3.13, and a
  `legacy-sdhdf-27` job inside a `python:2.7-slim` container that runs a new
  py2.7-compatible round-trip selftest (`sdhdf_27/_selftest.py`) and a
  Python-3-only syntax guard — the Python 2.7 runtime verification deferred
  from Phase 6. A new `release.yml` enforces tag↔`pyproject` version↔
  `CHANGELOG.md` section alignment, builds/twine-checks wheel+sdist, and
  publishes to PyPI via trusted publishing. The wheel now bundles `schemas/`
  as package data (hatch `force-include`), and
  `JsonSchemaRepository.DEFAULT_SCHEMAS_DIR` resolves to the bundled schemas
  when installed or the repo-root `schemas/` in a source checkout — fixing
  an empty default schema registry in wheel installs.
- Example notebook (`notebooks/acquisition_streaming.ipynb`): a realistic
  streaming-acquisition use case — a simulated acquisition loop yields one
  `(1, 2, 1500, 1)` float32 waterfall dump per second (continuum + drifting
  HI-like line + noise), dumps are flushed in batches through the engine's
  read → append → write cycle into an SDHDF v4.0 file, provenance is recorded
  via `record_history`, the file is validated against `bingo-1.0`, an ASCII
  waterfall shows the drifting line, and a chunked/extendable `data` dataset
  appended in place with h5py is read straight back by the engine. All code
  cells verified to run; runtime outputs go to `notebooks/_stream_data/`
  (gitignored).
- Observation-metadata template and dataset initializer:
  `refs/observation_metadata.json` is a fill-in JSON template for a BINGO
  observation (project, observation/primary header, instrument, receiver,
  telescope, band, beam, controller, library lists) with field names matching
  the `bingo-1.0` schema. `application/observations.py` provides
  `load_observation_metadata` (template loader), `collect_system_info` (live
  host facts: hostname, user, OS, kernel, CPU, Python, GCC, IP, MAC, h5py/
  numpy/astropy versions), `build_observation` (maps template + system info
  onto an `SdhdfBuilder`, ignoring unknown keys and `[system]` sentinels), and
  `init_observation` (creates the file). Exposed as
  `factory.init_observation` / `factory.collect_system_info` /
  `factory.load_observation_metadata`. The template ships in the sdist.

- `[tool.mypy] python_version` raised to 3.12 and pre-commit mypy hook now
  installs `numpy` as an additional dependency: numpy's bundled type stubs
  (>= 2.1) use PEP 695 `type` statements that require a 3.12 target. The
  distribution now requires Python >= 3.11 at runtime.
