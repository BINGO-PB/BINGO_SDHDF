# Requirements traceability (todo → docs → code)

Every requirement in the project brief (inlined below, without drift) maps to
a status, one or more
documentation pages, the code that implements it, and the tests that prove
it. Use this page to answer *"where is X covered?"* in one glance.

> The brief itself is inlined below (no drift). The mapping table follows it.

--8<-- ".promps/todo.md"

## Status legend

- ✅ **Delivered** — implemented, tested, documented.
- 🚧 **In progress** — partially implemented.
- 📝 **Proposed** — designed in this documentation set, not yet implemented.
- ⬜ **Planned** — on the roadmap, no code or design yet.

## HDFEngine — traceability

| # | Requirement (todo) | Status | Documentation | Code | Tests |
|---|--------------------|--------|---------------|------|-------|
| H1 | JSON-compatible SDHDF format + engine to read/write | ✅ Delivered | [Quickstart](../user-guide/quickstart.md), [Schema customization](../user-guide/schema-customization.md) | `src/bingo_sdhdf/` (`factory.py`, `application/sdhdf.py`, `adapters/hdf5_h5py/`) | `tests/integration/test_roundtrip.py`, `test_reader_writer.py` |
| H2 | Two product lines: `sdhdf_27` (legacy) + `sdhdf_3x` (modern) | ✅ Delivered | [ADR-0002](../adr/0002-dual-product-line-sdhdf-27.md), [Legacy line](../user-guide/legacy-line.md) | `sdhdf_27/` (frozen) vs `src/bingo_sdhdf/` | `tests/legacy/`, CI `legacy-sdhdf-27` job |
| H3 | netCDF4 compatibility via a dedicated exporter | ✅ Delivered | [Quickstart](../user-guide/quickstart.md) § *Export to netCDF4* | `adapters/netcdf4/exporter.py` | `tests/integration/test_netcdf_export.py` |
| H4 | Pydantic-validated model | ✅ Delivered | [API reference](../api/reference.md) § *Domain models* | `domain/schema_model.py`, `domain/data_model.py` | `tests/unit/test_schema_repository.py`, `test_data_model.py` |
| H5 | Full adherence to good-code principles / hexagonal architecture | ✅ Delivered | [ADR-0001](../adr/0001-hexagonal-architecture.md), [AGENTS.md](agents.md) | `domain/` → `ports/` → `application/` → `adapters/` | `tests/unit/test_ports.py` (mocked ports) |
| H6 | Static typing, docstrings, unit/integration/performance tests | ✅ Delivered | [AGENTS.md](agents.md) § *Quality control tooling*, [Implementation plan](implementation-plan.md) § 5 | `pyproject.toml` (mypy strict, ruff, pytest markers) | full `tests/` suite (163 tests, ~99%) |
| H7 | Documentation | ✅ Delivered | this site | `docs/`, `mkdocs.yml` | — |
| H8 | Repo documents: README, MANIFEST, LICENSE, CONTRIBUTING | ✅ Delivered | [License](license.md), repo root | `README.md`, `MANIFEST.in`, `LICENSE`, `CONTRIBUTING.md` | release smoke install |
| H9 | Project name **BINGO_SDHDF** | ✅ Delivered | this site | `pyproject.toml`, `src/bingo_sdhdf/` | packaging tests |
| H10 | Hierarchical metadata (file / group / dataset) | ✅ Delivered | [Quickstart](../user-guide/quickstart.md) § *Inspect the structure*, [BINGO schema](../bingo_schema.md) | `domain/data_model.py`, `adapters/hdf5_h5py/` | `tests/unit/test_schema_attributes.py`, `test_data_model.py` |
| H11 | History tools in metadata tables | ✅ Delivered | [Quickstart](../user-guide/quickstart.md) § *Record provenance* | `application/history.py`, `ports/history.py` | `tests/unit/test_history.py`, `tests/integration/test_history_file.py` |
| H12 | Efficient tree / metadata visualization | ✅ Delivered | [Quickstart](../user-guide/quickstart.md) § *Inspect the structure* | `application/visualize.py` | `tests/unit/test_visualize.py` |
| H13 | General structure defined in JSON | ✅ Delivered | [Schema customization](../user-guide/schema-customization.md) | `schemas/sdhdf_v4.0.json`, `tools/generate_v4_schema.py` | `tests/unit/test_schema_repository.py` |
| H14 | Metadata-structure customization in JSON | ✅ Delivered | [BINGO schema (proposal)](../bingo_schema.md), [Schema customization](../user-guide/schema-customization.md) | `schemas/bingo_sdhdf_v1.0.json`, `tools/generate_bingo_schema.py` | `tests/unit/test_bingo_schema.py` |

## DB ACCESS — traceability

The DB ACCESS requirements are **implemented as an initial delivery** in a
decoupled application, **BingoOperations** (`src/bingo_operations/`), which
uses `bingo_sdhdf` only through a port adapter. Design rationale:
[ADR-0004](../adr/0004-database-access-layer.md); detailed design and
workflows: [database access user guide](../user-guide/database-access.md);
roadmap slot: [Phase 11](implementation-plan.md).

| # | Requirement (todo) | Status | Documentation | Code |
|---|--------------------|--------|---------------|------|
| D1 | Beam carries **ALT / AZ** information | ✅ Delivered (initial) | [Database access](../user-guide/database-access.md) § *Beam pointing (ALT/AZ)* | per-beam `ALT`/`AZ` in `beam_parameters` (metadata `beams` list → one row per beam) via `tools/generate_bingo_schema.py` + `application/observations.py` |
| D2 | Observation has **UTC_END** auto-populated | ✅ Delivered (initial) | [Database access](../user-guide/database-access.md) § *Observation lifecycle* | auto-fill on file close — `UTC_END` in `primary_header` + `date_end` in the catalog (`application/run.py`, `adapters/postgres/`) |
| D3 | **`Observations_Settings/`** folder; app generates **hash** from `BITSTREAM` / `DIAGRAM_FILE` | ✅ Delivered (initial) | [Database access](../user-guide/database-access.md) § *Observations_Settings* | SHA-256 via `application/hashing.py`, fills `BITSTREAM_HASH`/`DIAGRAM_HASH` (`application/run.py`) |
| D4 | **PostgreSQL** database on a machine | 🚧 In progress (sqlmodel engine; SQLite for dev/tests and PostgreSQL 16 validated in CI: service `postgres:16-alpine`, `db init`/`db status`; driver `psycopg` via the `db` extra of `bingo_sdhdf_files`) | [ADR-0004](../adr/0004-database-access-layer.md) | `adapters/postgres/` (sqlmodel models + repository + `schema.py`) |
| D5 | **Users table** sketched in `BINGO.erd` | ✅ Delivered (initial) | [Database access](../user-guide/database-access.md) § *Data model* | `BINGO.erd` filled (Users/Project/Observations) → `adapters/postgres/models.py` |
| D6 | Engine + **sqlmodel** models; create schema; register user info and **observation products on file close** (automatic, no database auth); **authentication by OS/machine user identity** (no auto-register) | ✅ Delivered (initial) | [ADR-0004](../adr/0004-database-access-layer.md), [Database access](../user-guide/database-access.md) § *Workflows* | `ObservationRegistryPort`, `adapters/postgres/repository.py` (`authorize_machine`), `ports/identity.py`, `factory.registry_from_url`, CLI `bingo-sdhdf-files run` / `users add` / `whoami` |

## Bingo Sdhdf Files

Decoupled from the `bingo_sdhdf` engine: the top-level `bingo_sdhdf_files/`
project exposes a CLI (a GUI is planned later) with:

```bash
bingo-sdhdf-files run --folder /path/to/obs --output /path/to/output
bingo-sdhdf-files db init          # provision the catalog schema
bingo-sdhdf-files db status        # connectivity + tables + row counts
```

which produces an **empty SDHDF with metadata** (per-beam ALT/AZ, auto
`UTC_END`, SHA-256 hashes) that can be further processed by the acquisition
loop of another application; when a database is configured, the observation
and its products are registered **automatically on close** (no database
authentication). **Authentication uses the OS (machine) user identity** with
**no auto-registration** — `bingo-sdhdf-files users add` is the registration
entrypoint and `bingo-sdhdf-files whoami` reports the machine user's status.
See the [database access user guide](../user-guide/database-access.md).

## Acquisition System — traceability

> **Relocated (2026-09).** The acquisition system no longer lives in this
> repository: the Uirapuru applications (`uirapuru_control`,
> `uirapuru_acquire`, `uirapuru_record`, `uirapuru_orchestrator`) are the
> `src/uirapuru_telescope/` uv workspace of the **UIRAPURU** project (the
> CASPER/SKARAB environment repository), which consumes this engine as a git
> dependency. Paths below are relative to that workspace unless they start
> with `src/bingo_sdhdf` or `tools/`.

The **Acquisition System** is delivered as decoupled applications in a uv
workspace. Design rationale:
[ADR-0005](../adr/0005-acquisition-system.md). The controller runs from a
conda Python 2.7 environment (code written in the py2.7+py3 common subset,
like `sdhdf_27`); the recorder runs under Python ≥ 3.12 on the same machine.

| # | Requirement (todo) | Status | Code |
|---|--------------------|--------|------|
| A1 | Decoupled app(s) in the same workspace | ✅ Delivered | `apps/uirapuru_acquire/`, `apps/uirapuru_record/`, `apps/uirapuru_orchestrator/`, `apps/uirapuru_control/` |
| A2 | Python 2.7 in a conda env (controller) | 🚧 Written in py2.7+py3 subset; conda py2.7 env built by the UIRAPURU `Makefile` | `apps/uirapuru_acquire/` (+ `tests/acquire/test_py27_syntax.py` guard) |
| A3 | Starting point = the PERALEX-derived controller script | ✅ Reference kept, renamed: `uirapuru_decimation8_1k.py` + `uirapuru_decimation8_1k.config.yaml` (the original `inpe_decimation8_1k.py` and its `.slx` were dropped) | `observations/Uirapuru_24h_31082026/`, `pipelines/` (UIRAPURU) |
| A4 | CLI `uirapuru-skarab-control`; TOML or CLI params; `--daemon`; logger → stdout + `/var/log/uirapuru/` | ✅ Delivered | `apps/uirapuru_acquire/src/uirapuru_acquire/skarab/uirapuru_skarab_control.py`, `skarab/config.py`, `skarab/daemon.py`, `skarab/logger.py` |
| A5 | Load FPG on SKARAB, initial values, status/properties with ANSI colors; start/stop acquisition | ✅ Delivered | `apps/uirapuru_acquire/src/uirapuru_acquire/skarab/application/acquire.py`, `adapters/casperfpga_adapter.py`, `adapters/fake_skarab.py`, `ansi.py` |
| A6 | Data via UDP SPEAD CASPER | ✅ Real INAF / SPEAD-64-48 decoder in place (`SpeadStreamServer` ↔ `SpeadFrameSource`); the payload layout itself is provisional pending hardware validation | `apps/uirapuru_acquire/src/uirapuru_acquire/receiver/spead_source.py`, `receiver/payload.py`, `skarab/adapters/spead_stream_server.py` |
| A7 | UDP/ZMQ server with big buffer streaming to a client (py3.12, same machine) | ✅ Delivered (UDP with 16 MiB send / 64 MiB receive buffers) | `apps/uirapuru_acquire/src/uirapuru_acquire/udp_stream_server.py`, `apps/uirapuru_record/src/uirapuru_record/adapters/udp_receiver.py` |
| A8 | Client saves data to HD in SDHDF | ✅ Delivered | `apps/uirapuru_record/src/uirapuru_record/adapters/sdhdf_writer.py` (via `bingo_sdhdf`) |
| A9 | Orchestrator to concatenate start/end of processes | ✅ Delivered | `apps/uirapuru_orchestrator/` |
| A10 | DI: ports & adapters for several backends | ✅ `build_pipeline(cfg)` composition root | `apps/uirapuru_acquire/src/uirapuru_acquire/skarab/application/factory.py`, `ports.py` |
| A11 | Two acquisition modes: BRAM or SPEAD | ✅ `--mode bram\|spead` | `apps/uirapuru_acquire/src/uirapuru_acquire/adapters/bram_source.py` (BRAM poll), `spead_receiver.py` (SPEAD) |
| A12 | Stream via Unix sockets (same machine) or SPEAD/UDP (point-to-point) | ✅ `--transport udp\|unix` | `apps/uirapuru_acquire/src/uirapuru_acquire/adapters/unix_stream_server.py`, `apps/uirapuru_record/src/uirapuru_record/adapters/unix_receiver.py` |
| A13 | Chunked acquisition cycle with a history line per write | ✅ `--flush-interval N` writes `metadata/history` per flush | `apps/uirapuru_record/src/uirapuru_record/adapters/sdhdf_writer.py` (`SdhdfRecordSink`) |
| A14 | Compression gzip (+ bitshuffle) and best-effort parallel write | ✅ `--compression gzip`, `--parallel`, `Makefile` env MPI | `src/bingo_sdhdf/` (schema/data/writer), `tools/build_parallel_h5py.sh` |
| A15 | `primary_header` with file size, UTC creation, acquisition start | ✅ `FILE_CREATED`, `FILE_SIZE`, `UTC_START` | `src/bingo_sdhdf/adapters/hdf5_h5py/writer.py`, `tools/generate_bingo_schema.py` |

**End-to-end verified:** `uirapuru_orchestrator --simulate` streams fake
spectra from `uirapuru_acquire` over UDP to `uirapuru_record`, which writes a
valid SDHDF waterfall and registers the observation/product in the catalog
(`tests/orchestrator/test_orchestrator.py`). The same flow is verified over
the **Unix-socket transport** (`--transport unix`) with chunked flushing and
gzip compression, producing a valid SDHDF with one `metadata/history` line
per chunk (`tests/acquire/test_unix_stream.py`,
`tests/record/test_unix_receiver.py`, `tests/record/test_sdhdf_writer.py`).
The same assertions run in the UIRAPURU repository, where those tests now
live, together with the control-plane E2E (`tests/control/integration/`).

## Gaps & next steps

- **`BINGO.erd`** — the proposal for tables and connections now exists
  (Users / Project / Observations) and was implemented as sqlmodel models
  (`adapters/postgres/models.py`). `password_hash` is an application
  extension for authorized access.
- **ALT/AZ and UTC_END** — implemented in the BINGO schema
  (`beam_parameters.ALT/AZ`, `primary_header.UTC_END`, `UTC_START` widened to
  `|S19`) via `tools/generate_bingo_schema.py`.
- **SDHDF NEXT SPRINT** — compression (gzip/bitshuffle), best-effort parallel
  write (driver mpio with serial fallback; `make env-mpi` builds the MPI
  h5py env), `FILE_CREATED`/`FILE_SIZE` and chunked acquisition with
  per-write history are delivered and tested.
- **Acquisition System** — remaining: create the conda Python 2.7 env with
  `casperfpga`, validate against the real SKARAB/FPG, plug the real SPEAD
  parser, and run the orchestrator on the acquisition machine.
- Keep this table in sync whenever the brief, docs, or roadmap change.
- Remaining roadmap: real PostgreSQL CI, per-beam ALT/AZ rows, the GUI
  application, and the acquisition-loop consumer.
