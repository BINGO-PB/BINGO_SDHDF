# BINGO_SDHDF — Implementation Plan

> Language note: this project's codebase, documentation, and planning artifacts
> are maintained in English going forward. The original `todo.md` (Portuguese)
> is preserved as the source requirements brief.

## 1. Purpose

Build **BINGO_SDHDF**, a Python engine to read, write, validate, and inspect
files compliant with the SDHDF (Spectral-Domain Hierarchical Data Format)
standard, for use by the BINGO radio telescope collaboration. The engine is
schema-driven: the SDHDF hierarchy (groups, datasets, attributes) is described
in JSON, validated at runtime with Pydantic, and can be customized for
project-specific metadata extensions without touching the code.

Two coexisting product lines are required:
- **`sdhdf_3x`** — modern implementation (Python ≥ 3.11), actively developed.
  Primary target for all new features.
- **`sdhdf_27`** — legacy, Python 2.7–compatible implementation. Frozen in
  scope; receives only critical fixes and, occasionally, JSON schema updates
  needed to stay interoperable with `sdhdf_3x` files. No new features.

## 2. Reference Material Reviewed

- [refs/2402.17973v1.pdf](../refs/2402.17973v1.pdf) — Toomey et al. 2024, "SDHDF:
  A new file format for spectral-domain radio astronomy data" (design
  rationale, group/attribute semantics, motivation vs. SDFITS/FITS).
- [refs/sdhdf_template_v4.0.hdf](../refs/sdhdf_template_v4.0.hdf) — canonical
  empty-value template for header definition version 4.0. Confirmed structure:
  - Root attrs: `SDHDF_CLASS`, `SDHDF_DESCRIPTION`.
  - `beam_{n}/` → `sdhdf_beam`
    - `band_{n}/` → `sdhdf_band`
      - `astronomy_data/` (`data`, `flags`, `frequency`, `weights` — all
        `sdhdf_waterfall`/`sdhdf_flags`/`sdhdf_frequency`/`sdhdf_weights`)
      - `calibrator_data/` (mirrors `astronomy_data`)
      - `metadata/` (`observation_parameters`, `calibrator_observation_parameters`)
    - `metadata/` (`band_parameters`, `calibrator_band_parameters`)
  - `configuration/` (`instrument_configuration`, `receiver_configuration`,
    `telescope_configuration`) — `sdhdf_configuration`
  - `metadata/` (top-level: `primary_header`, `beam_parameters`, `history`,
    `schedule`, `software_versions`) — `sdhdf_metadata`
  - Every group/dataset carries `SDHDF_CLASS` + `SDHDF_DESCRIPTION`; structured
    datasets (tables) use compound HDF5 dtypes with per-field attrs
    (description, unit, default). Data arrays use `DIMENSION_LABELS` /
    `DIMENSION_LIST` (HDF5 dimension scales) linking to `frequency`.

These confirm the model is a strict tree of typed nodes (`sdhdf_file`,
`sdhdf_beam`, `sdhdf_band`, `sdhdf_data`, `sdhdf_metadata`,
`sdhdf_configuration`, `sdhdf_table`, `sdhdf_waterfall`, `sdhdf_frequency`,
`sdhdf_flags`, `sdhdf_weights`), each with a well-defined attribute contract —
exactly the shape that maps to a Pydantic model hierarchy driven by a JSON
schema registry.

- **Real data file added**: `data/uwl_190830_222632.hdf`. Inspected and found
  to declare `HEADER_DEFINITION_VERSION = 1.9` (Parkes UWL/Medusa backend),
  with a materially different attribute convention (flat `FIELD` /
  `FIELD_UNIT` attrs instead of the v4.0 triplet tuple, `config/` instead of
  `configuration/`, no `flags`/`weights` datasets, `cal_data_on`/`cal_data_off`
  split, variable band names like `band_SB0`).

**Scope decision: target SDHDF v4.0 only.** The engine's schema, domain
models, and I/O adapters are built strictly against `HEADER_DEFINITION_VERSION
4.0` (the template). Older-version files such as `data/uwl_190830_222632.hdf`
are kept as a real-world fixture for a possible future migration/import tool,
but v1.9 support is explicitly out of scope for now — no dual-version
abstraction in the domain layer.

## 3. Architectural Approach (Hexagonal / Ports & Adapters)

```
src/bingo_sdhdf/
  domain/                 # Pydantic models, value objects, SDHDF node types
  application/            # Use cases: read, write, validate, visualize, history
  ports/                  # Abstract interfaces (protocols)
  adapters/
    hdf5_h5py/            # sdhdf_3x storage adapter (h5py)
    hdf5_legacy/          # sdhdf_27 storage adapter
    netcdf4/              # optional export adapter
    json_schema/          # schema loader/registry adapter
  cli/                    # command-line entry points
schemas/
  sdhdf_v4.json           # canonical structural schema
  bingo_extensions.json   # project-specific metadata overlay
tests/
  unit/
  integration/            # round-trips against refs/sdhdf_template_v4.0.hdf
  performance/
docs/
```

**Ports (interfaces):** `StorageReaderPort`, `StorageWriterPort`,
`SchemaRepositoryPort`, `TreeVisualizerPort`, `HistoryRecorderPort`.
**Adapters:** implement ports per backend (h5py, legacy HDF5 library,
netCDF4, JSON schema files). Application/use-case layer depends only on
ports, never on adapters directly → keeps `sdhdf_27` swappable without domain
changes.

## 4. Phased Roadmap

Phases are ordered by dependency, not calendar time. Each phase ends with a
concrete, testable deliverable before moving on.

### Phase 0 — Foundations (repo governance) ✅ scaffolded
- `pyproject.toml` (PEP 621, `src` layout), `README.md`, `LICENSE`,
  `CONTRIBUTING.md`, `MANIFEST.in`, `CHANGELOG.md`.
- Tooling: `ruff`/`flake8` + `black`, `mypy` (strict for `sdhdf_3x`),
  `pytest` + `pytest-cov`, `pre-commit`.
- Branching/versioning convention (SemVer, trunk-based + short-lived
  feature branches), Conventional Commits.
- CI skeleton (GitHub Actions): lint + unit tests on push/PR.

### Phase 1 — Domain model (`sdhdf_3x`) ✅ scaffolded
- Define Pydantic models for every SDHDF node type identified in §2
  (`SdhdfFile`, `Beam`, `Band`, `DataGroup`, `Waterfall`, `Frequency`,
  `Flags`, `Weights`, `MetadataGroup`, `ConfigurationGroup`, generic
  `TableRecord`).
- Represent the JSON structural schema (`schemas/sdhdf_v4.json`) as the
  single source of truth; models are generated/validated against it (avoid
  duplicating field lists in two places).
- Support schema customization/overlay (`bingo_extensions.json`) for
  BINGO-specific metadata fields without forking the base schema.
- Scope locked to `HEADER_DEFINITION_VERSION = 4.0` (see §2). The schema
  meta-model normalizes field descriptors to `{name, dtype, unit,
  description, default}` regardless of how a future adapter extracts them,
  but only the v4.0 attribute convention (triplet tuples) is implemented now.

**Delivered:**
- `schemas/sdhdf_v4.0.json` — generated from `refs/sdhdf_template_v4.0.hdf`
  via `tools/generate_v4_schema.py` (re-run this script if the template is
  ever updated; do not hand-edit the JSON's structural shape).
- `src/bingo_sdhdf/domain/schema_model.py` — `FieldSchema`, `DatasetSchema`,
  `GroupSchema`, `SdhdfSchema` (Pydantic, frozen).
- `src/bingo_sdhdf/ports/schema_repository.py` — `SchemaRepositoryPort`.
- `src/bingo_sdhdf/adapters/json_schema/repository.py` — `JsonSchemaRepository`
  (loads/caches schemas by version from `schemas/*.json`).
- `tests/unit/test_schema_repository.py` — 9 passing tests covering version
  lookup, repeatable groups (`beam`, `band`), nested groups, table field
  lookup, and error paths.
- **BINGO schema variant** (`schemas/bingo_sdhdf_v1.0.json`, registry key
  `bingo-1.0`) — a complete, standalone SDHDF schema derived from the v4.0
  base via `tools/generate_bingo_schema.py`, plus `docs/bingo_schema.md`
  (proposal for review). Decision: a full BINGO variant was chosen over the
  `bingo_extensions.json` overlay mechanism; the overlay can be revisited if
  per-file customization is needed later.

### Phase 2 — I/O engine (`sdhdf_3x`, h5py adapter) ✅ delivered
- Reader: HDF5 → domain tree, lazy dataset loading (avoid materializing
  large waterfalls in memory unless requested).
- Writer: domain tree → HDF5, correct attribute contracts (description/
  unit/default triplets), dimension scales (`DIMENSION_LABELS`,
  `DIMENSION_LIST`) wired the same way as the reference template.
- Round-trip fidelity test against `refs/sdhdf_template_v4.0.hdf`.

**Delivered:**
- Schema meta-model extended with the full per-node attribute contract
  (`AttributeSchema` + `attributes` on `GroupSchema` / `DatasetSchema`);
  `schemas/sdhdf_v4.0.json` regenerated via `tools/generate_v4_schema.py`
  to capture every `(description, unit, default)` triplet.
- `src/bingo_sdhdf/domain/data_model.py` — content-tree dataclasses
  (`TripletAttribute`, `DatasetNode`, `GroupNode`, `SdhdfDocument`) with
  `LazyDataset` handles for deferred payload loading.
- `src/bingo_sdhdf/ports/storage.py` — `StorageReaderPort` / `StorageWriterPort`.
- `src/bingo_sdhdf/adapters/hdf5_h5py/` — `Hdf5Reader` (lazy/eager) and
  `Hdf5Writer` (reproduces triplets, dimension labels via h5py's dimension
  API, and dimension scales via `make_scale` / `attach_scale`).
- `src/bingo_sdhdf/application/sdhdf.py` (port-based use cases) and
  `src/bingo_sdhdf/factory.py` (composition root wiring the h5py backend).
- Tests: `tests/unit/test_data_model.py`,
  `tests/unit/test_schema_attributes.py`,
  `tests/integration/test_roundtrip.py` (full fidelity vs template),
  `tests/integration/test_reader_writer.py`. 35 tests passing; ruff, mypy
  (strict), and all pre-commit hooks green.

**Not yet in scope:** a per-file `bingo_extensions.json` overlay remains an
option if runtime customization is needed, but is no longer a blocker.
Schema-driven empty-file creation (`create_sdhdf`) is delivered (see below).

**Delivered (create_sdhdf):**
- `domain/data_model.py::build_document` — empty content tree from a schema
  (instantiates repeatable `beam`/`band` groups; attribute triplets carry
  schema defaults).
- `application/create.py::SdhdfBuilder` — fills table rows (`set_rows`/
  `set_row`), data arrays (shapes derived from `band_parameters`),
  `OTHER_*_LIBRARIES` via `LibraryResolver`, then writes through a
  `StorageWriterPort`.
- `factory.create_sdhdf(path, *, version="bingo-1.0", beams, bands)` —
  writes an empty BINGO file; `primary_header` string fields widened to
  `|S8` so the `BINGO` default fits.
- Tests: `tests/unit/test_create.py`, `tests/integration/test_create_sdhdf.py`
  (round-trip: create → read back → arrays, scales, metadata verified).

### Phase 3 — Validation & introspection tools ✅ delivered
- Schema validator: check an arbitrary `.hdf`/`.h5` file against
  `sdhdf_v4.json` (+ overlay), producing actionable error reports.
- Tree/metadata visualizer: efficient hierarchical print/inspect (CLI +
  optionally a rich/textual tree view), without opening full datasets.

**Delivered:**
- `application/validate.py` — `ValidationIssue` / `ValidationReport` and
  `validate_document(document, schema)` / `validate_sdhdf(path, version, ...)`.
  Reports errors/warnings for unexpected/missing groups and datasets,
  `SDHDF_CLASS` mismatches, table-field mismatches and out-of-range enum
  values (the `"None"` marker is treated as unset). Loads only table rows for
  enum checks — waterfalls are never read.
- `application/visualize.py` — `render_tree(document)` / `visualize_sdhdf(...)`:
  metadata-only hierarchical text rendering (class, dtype, shape, labels,
  field count).
- `factory.validate_sdhdf(path, version="bingo-1.0")` and
  `factory.visualize_sdhdf(path)` composition-root helpers.
- Tests: `tests/unit/test_validate.py`, `tests/unit/test_visualize.py`,
  `tests/integration/test_validate_file.py` (created BINGO file valid vs
  `bingo-1.0`; template valid vs `4.0`; BINGO file not strict-valid vs `4.0`
  because it replaces the placeholder tables; corrupted `SDHDF_CLASS`
  detected).

**Not yet in scope:** a rich/textual (`rich`) tree view and a CLI entry point
(a `TreeVisualizerPort` can be added when a second rendering backend is
needed).

### Phase 4 — History & provenance tooling ✅ delivered
- Helpers to append rows to `metadata/history` and
  `metadata/software_versions` tables consistently (process name,
  arguments, host, timestamp, log).
- API for querying processing history of a file.

**Delivered:**
- `ports/history.py` — `HistoryRecorderPort`.
- `application/history.py` — `HistoryRecorder` (implements the port; appends
  `metadata/history` rows with defaulted UTC date/host, and
  `metadata/software_versions` rows), plus `query_history` /
  `query_software_versions` returning typed `HistoryEntry` /
  `SoftwareVersion` rows.
- `application/rows.py` — shared table-row helpers (`fill_rows`,
  `append_row`, `coerce_value`, `table_dtype`) extracted from the builder and
  reused by the recorder.
- `factory.record_history`, `factory.record_software_version`
  (read-modify-write) and `factory.query_history` /
  `factory.query_software_versions`.
- BINGO schema: `history` / `software_versions` fields widened (e.g. `PROCESS`
  `|S4`→`|S64`, `PROCESS_LOG` `|S256`, `DATE` `|S19`) so real process names,
  hosts and logs round-trip intact; `create_sdhdf` no longer pre-fills the
  provenance tables.
- Tests: `tests/unit/test_history.py`, `tests/integration/test_history_file.py`
  (record → query round-trip, long names not truncated, recorded file still
  validates).

### Phase 5 — Export adapters ✅ delivered
- Optional netCDF4 exporter built on the same domain model (adapter,
  not baked into the core read/write path).

**Delivered:**
- `adapters/netcdf4/exporter.py` — `NetcdfExporter` (lazy `netCDF4` import;
  requires the optional `netcdf` extra). Mapping: groups → netCDF4 groups;
  data arrays → variables with per-axis dimensions; tables → a netCDF4 group
  per table with a `row` dimension and one variable per column (netCDF4-python
  has no compound types; string columns become variable-length `str`);
  SDHDF `(description, unit, value)` triplets → flat attributes
  (`NAME`, `NAME_unit`, `NAME_description`), skipping the `"None"` marker.
- `factory.export_netcdf(path, output=None)` — exports an SDHDF file to
  `.nc` (default `path` with `.nc` suffix).
- Tests: `tests/integration/test_netcdf_export.py` (skipped when `netCDF4`
  is absent) — groups/data arrays, tables-as-groups, lazy documents and
  array values.

### Phase 6 — Legacy line (`sdhdf_27`) ✅ delivered
- Minimal, frozen-scope HDF5 reader/writer compatible with Python 2.7
  tooling constraints (no Pydantic v2/typing features unavailable in 2.7 —
  use plain classes/dicts + manual validation, or a vendored lightweight
  validator).
- Shares the same JSON schema files as `sdhdf_3x` where practicable, so both
  lines stay interoperable at the file-format level even though the code
  does not.
- Explicitly out of scope: new features, refactors beyond bug fixes.

**Delivered:**
- `sdhdf_27/` — a standalone legacy package (sibling of `src/`, outside the
  modern toolchain) written in a Python 2.7 + 3.x compatible subset: no type
  annotations, no f-strings, no dataclasses. `reader.py` reads an SDHDF file
  into a plain dict tree; `writer.py` writes it back, reproducing the shared
  triplet-attribute and compound-table conventions. `setup.py` provides
  classic py2.7 packaging; `README.md` documents the frozen scope.
- Excluded from ruff (`extend-exclude`); outside `src/` so mypy and the
  module-header hook ignore it. `tests/conftest.py` adds the repo root to
  `sys.path` for `import sdhdf_27`.
- Tests: `tests/legacy/test_sdhdf_27.py` (round-trip; a modern-created file
  read/written by the legacy line is re-read by `bingo_sdhdf` and validates
  against `bingo-1.0`) and `tests/legacy/test_sdhdf_27_compat.py` (lint
  guarding against Python-3-only syntax).

**Note:** Python 2.7 runtime verification is not possible in this dev
environment (no py2.7 interpreter); the code is written to the 2.7/3.x common
subset and tested under Python 3. A py2.7 container/tox check belongs to
Phase 9 (CI).

### Phase 7 — Test suite completion ✅ delivered
- Unit tests per domain model / adapter (isolated, mocked ports).
- Integration tests: full read→modify→write cycles against the reference
  template (`refs/sdhdf_template_v4.0.hdf`) and any BINGO sample files added
  to `tests/integration/fixtures`.
- Performance tests: large waterfall arrays, chunked I/O, memory-bounded
  reads — regression thresholds tracked in CI.

**Delivered:**
- **Port contracts (isolated, mocked ports)** — `tests/unit/test_ports.py`:
  minimal fake implementations of `SchemaRepositoryPort`,
  `StorageReaderPort`, `StorageWriterPort` and `HistoryRecorderPort` are
  injected into the use cases (`SdhdfBuilder`, `read_sdhdf`, `write_sdhdf`,
  `visualize_sdhdf`) to prove the application layer depends only on ports.
- **Adapter edge cases** — `tests/unit/test_hdf5_edges.py`: writer rejects a
  dataset with neither dtype nor data; waterfalls without a frequency scale
  or without a `"frequency"` label write cleanly; the reader tolerates
  non-SDHDF attributes on disk and void dtypes.
- **Unit-branch coverage** — extended `test_validate.py` (group class
  mismatch, unexpected group, missing dataset, array/table mismatches, enum
  skip on non-structured data), `test_create.py` (band-shape fallback, int
  default edge cases), `test_history.py` (lazy materialization, non-table /
  non-dataset errors), `test_libraries.py` (non-object JSON config),
  `test_visualize.py` (descriptions), plus a new `tests/unit/test_rows.py`
  for the shared table-row helpers.
- **Integration read→modify→write** — `tests/integration/test_read_modify_write.py`:
  mutate data arrays, table rows and the primary header of a template-read
  document, persist, re-read and assert the changes survived; a BINGO file's
  data array is modified and re-validated against `bingo-1.0`.
- **Performance** — `tests/performance/test_waterfall_io.py` (marker
  `performance`): 64 MB waterfall round-trip, chunked-storage reads,
  memory-bounded lazy reads (tracemalloc: lazy peak ≪ eager peak), and a
  generous wall-clock regression budget.
- **Coverage rose from 96% → 99%** (the single remaining uncovered line is
  a defensive fallback unreachable with numpy 2.x), **116 → 163 tests**.

### Phase 8 — Documentation ✅ delivered
- API reference (mkdocs/mkdocstrings or Sphinx), architecture decision
  records (ADRs) for the hexagonal boundaries and the dual py2.7/py3.x
  strategy, user guide (quickstart, schema customization guide, migration
  notes from SDFITS where relevant).
- Repository docs: `README.md`, `CONTRIBUTING.md`, `LICENSE`, `MANIFEST.in`
  finalized and cross-linked.

**Delivered:**
- **mkdocs site** (`mkdocs.yml`, new `docs` extra):
  - `docs/index.md` — home with a mermaid architecture diagram;
  - `docs/api/reference.md` — auto-generated API reference via
    `mkdocstrings[python]` (`paths: [src]`), grouped by layer
    (factory / domain / ports / application / adapters);
  - repo-level files inlined without drift via `pymdownx.snippets`
    (`docs/reference/`): implementation plan, `AGENTS.md`, `CHANGELOG.md`,
    `LICENSE`. `mkdocs build` succeeds; the only residual strict-mode
    warnings are GitHub-relative links inside the inlined source docs.
- **ADRs** (`docs/adr/`): 0001 hexagonal (ports & adapters) architecture,
  0002 dual product line (modern `sdhdf_3x` + frozen `sdhdf_27`), 0003 JSON
  schema as single source of truth.
- **User guide** (`docs/user-guide/`): quickstart, schema customization
  (how the BINGO variant is derived), legacy line (`sdhdf_27`), migration
  notes from SDFITS/FITS.
- **Repository docs finalized & cross-linked:** `README.md` rewritten
  (features, corrected `refs/` layout, docs + ADR links, `mkdocs serve`);
  `CONTRIBUTING.md` gained an architecture/ADR section and a Documentation
  section; `MANIFEST.in` now ships `AGENTS.md`, `mkdocs.yml`, and `docs/**`;
  `site/` added to `.gitignore`; `docs/` excluded from ruff (markdown code
  fences are illustrative, and ruff's newer markdown formatting conflicts
  with the pinned pre-commit ruff).

### Phase 9 — CI/CD & packaging ✅ delivered
- Matrix CI: `sdhdf_3x` tested on supported modern Python versions;
  `sdhdf_27` tested in a Python 2.7 container/tox environment kept isolated
  from the main matrix.
- Build/publish pipeline (wheel/sdist), version tagging tied to
  `CHANGELOG.md`.

**Delivered:**
- **CI (`.github/workflows/ci.yml`)** — three jobs:
  - `lint` (Python 3.12): ruff check + format, module-header check, mypy.
  - `test` matrix on **Python 3.11 / 3.12 / 3.13** (`fail-fast: false`),
    running the full pytest suite (unit/integration/performance/legacy).
  - `legacy-sdhdf-27`: runs **inside a `python:2.7-slim` container**,
    isolated from the modern matrix — installs py2.7-compatible
    `h5py==2.10.0`/`numpy==1.16.6`, runs a grep guard against Python-3-only
    syntax, and executes the new py2.7-compatible round-trip selftest
    `sdhdf_27/_selftest.py` (no pytest, no modern imports).
- **Release (`.github/workflows/release.yml`)** — on `v*` tags:
  `verify-and-build` asserts the tag equals `v<pyproject version>` **and**
  that `CHANGELOG.md` has a `## [<version>]` section (tagging tied to the
  changelog), builds wheel+sdist (`python -m build`), `twine check`, a
  smoke-install of the wheel, then uploads `dist/`; `publish-pypi` publishes
  to PyPI via trusted publishing (`environment: pypi`) gated on the tag.
- **Packaging fix (real bug found by the smoke test):** the wheel did not
  bundle `schemas/`, so a wheel-installed `JsonSchemaRepository()` had an
  empty registry. Fixed by force-including `schemas/` into the wheel as
  package data (`[tool.hatch.build.targets.wheel.force-include]`) and making
  `DEFAULT_SCHEMAS_DIR` resolve robustly (bundled `bingo_sdhdf/schemas/` when
  installed, repo-root `schemas/` in a source checkout). Verified end-to-end:
  wheel install → `available_versions() == ('4.0','bingo-1.0')`,
  `create_sdhdf`/`validate_sdhdf`/`visualize_sdhdf` work.
- Local packaging verified: `python -m build` → wheel + sdist, `twine check`
  PASSED, sdist carries `schemas/`, `docs/`, `AGENTS.md`, `mkdocs.yml`.

### Phase 10 — BINGO validation & rollout
- Validate against real BINGO data samples (not just the empty template).
- Pilot usage by collaboration members; collect feedback, gaps in schema
  overlay coverage.
- Handover checklist: maintainers, issue triage process, support channel.

### Phase 11 — DB ACCESS / persistence layer � in progress (initial delivery ✅)
Design in [ADR-0004](../adr/0004-database-access-layer.md) and the
[database access guide](../user-guide/database-access.md). Scope (from
`todo.md` § DB ACCESS), with the **initial delivery already implemented** in
the decoupled **BingoOperations** application (`src/bingo_operations/`):

- ✅ **Schema/domain additions:** beam `ALT` / `AZ` (`float64`, `deg`) in
  `beam_parameters`; auto-populated `UTC_END` (`|S19`) in `primary_header`
  (`UTC_START` widened to `|S19`); regenerated `schemas/bingo_sdhdf_v1.0.json`
  via `tools/generate_bingo_schema.py`.
- ✅ **Hashing:** read `Observations_Settings/<observation>/` and compute
  SHA-256 over `BITSTREAM` / `DIAGRAM_FILE`, filling `BITSTREAM_HASH` /
  `DIAGRAM_HASH` (`bingo_operations/application/hashing.py` + `run.py`).
- ✅ **PostgreSQL + sqlmodel:** `ObservationRegistryPort` (and
  `SecretStorePort`) implemented by an `adapters/postgres/` adapter; `users`
  (from the now-filled `BINGO.erd`), `project`, `observations`,
  `observation_users` tables; schema created via
  `SQLModel.metadata.create_all(engine)` at the composition root. SQLite for
  dev/tests; PostgreSQL via the optional `db` extra (`psycopg`).
- ✅ **Authorized access:** password-authenticated users (PBKDF2-SHA256)
  create datasets and register observation products (SDHDF file, bitstream,
  diagram) when files are closed — CLI `bingooperations run` / `users add`.
- ✅ **Testing:** `tests/operations/` — schema fields, hashing, SQLite
  repository, `run` end-to-end against `bingo-1.0`, CLI via CliRunner.
- ⬜ **Remaining:** disposable-PostgreSQL CI service, per-beam ALT/AZ rows,
  re-open product policy, connection pooling, the GUI application, and the
  acquisition-loop consumer.

### Phase 12 — Acquisition System (Uirapuru) 🚧 in progress (skeleton ✅)

> **Relocated (2026-09-20).** The applications described in this phase now
> live in the separate **UIRAPURU** project (`src/uirapuru_telescope/`) and
> consume this engine as a git dependency; the paths below are the historical
> in-repo ones. See `.promps/barosil.md` §5.4.

Architecture in [ADR-0005](../adr/0005-acquisition-system.md); scope from
`todo.md` § Acquisition System. **Initial testable skeleton delivered** in
three decoupled top-level applications:

- ✅ `uirapuru_acquire/` — controller in the **py2.7+py3 common subset**
  (guarded by `tests/acquire/test_py27_syntax.py`): TOML/CLI config,
  `--daemon`, logger → stdout + `/var/log/uirapuru/`, ANSI status/properties,
  load FPG on SKARAB via a lazy `casperfpga` adapter or `--simulate`, and a
  UDP stream server with a large send buffer (`frame.py` wire format).
- ✅ `uirapuru_record/` — Python ≥ 3.12 client: UDP receiver (large receive
  buffer) → SDHDF waterfall via `bingo_sdhdf`, registering the observation/
  product in the `bingo_operations` catalog on close.
- ✅ `uirapuru_orchestrator/` — starts recorder + controller as subprocesses
  and stops them in order.
- ✅ **Tests:** `tests/acquire`, `tests/record`, `tests/orchestrator`,
  including an end-to-end `--simulate` run that produces a valid SDHDF and a
  catalog entry.
- ⬜ **Remaining:** conda Python 2.7 env + `casperfpga` on the acquisition
  machine, real SKARAB/FPG validation, real SPEAD parser (spead2), and daemon
  supervision (systemd).

### Phase 13 — SDHDF & Acquisition NEXT SPRINT 🚧 in progress (storage ✅, acquisition ✅)
Architecture in [ADR-0006](../adr/0006-sdhdf-next-sprint.md); scope from
`todo.md` § Features (NEXT SPRINT). Both blocks delivered and tested:

- ✅ **Compression** — `DatasetSchema`/`DatasetNode` gain `compression`/
  `compression_opts`; `SdhdfBuilder(compression=…)` applies gzip (or
  bitshuffle via `hdf5plugin`) to the data-array classes; the reader
  preserves filters across read-modify-write
  (`tests/unit/test_compression.py`).
- ✅ **Parallel write (best-effort)** — `Hdf5Writer.write(…, parallel=True)`
  uses the mpio driver when `mpi4py` is importable, else warns + serial.
  `tools/build_parallel_h5py.sh` + `Makefile` target `env-mpi` provision the
  `bingo-sdhdf-mpi` conda env.
- ✅ **Metadata** — `primary_header` gains `FILE_CREATED` (UTC, stamped when
  unset) and `FILE_SIZE` (bytes, refreshed on close); `UTC_START` records the
  acquisition start (`tests/unit/test_file_metadata.py`).
- ✅ **Chunked acquisition** — `SdhdfRecordSink` flushes every
  `flush_interval` frames, writing the waterfall and appending a
  `metadata/history` row per chunk; remaining frames flush on close.
- ✅ **DI backends** — `uirapuru_acquire/application/factory.py`
  (`build_pipeline`) selects controller (fake/casperfpga) × source
  (**BRAM** `read_bram_frame` or **SPEAD**) × transport (**Unix socket** or
  **UDP**) from config; CLIs expose `--mode`, `--transport`, `--unix-socket`,
  `--flush-interval`, `--compression`; orchestrator passes them through.
- ✅ **Tests** — `tests/acquire` (bram, factory DI, unix stream),
  `tests/record` (unix receiver, chunked sink, compression preserved),
  plus E2E unix-socket orchestrator runs producing valid SDHDF with per-chunk
  history.
- ⬜ **Remaining:** multi-process parallel writer, real SPEAD parser,
  hardware validation on the acquisition machine.

## 5. Testing Strategy Summary

| Level        | Focus                                                    | Primary fixture |
|--------------|-----------------------------------------------------------|-----------------|
| Unit         | Model validation, port contracts, schema loader edge cases | synthetic data |
| Integration  | Full read/write round-trip, schema validation end-to-end   | `refs/sdhdf_template_v4.0.hdf`, BINGO samples |
| Performance  | Large dataset I/O, memory footprint, chunking              | synthetic large waterfalls |
| Contract     | `sdhdf_27` vs `sdhdf_3x` file interoperability              | shared schema fixtures |

## 6. Risks & Mitigations

- **Python 2.7 constraint limits tooling (no Pydantic, limited typing).**
  Mitigation: keep `sdhdf_27` deliberately minimal and frozen; all rich
  validation/typing investment goes into `sdhdf_3x`.
- **Schema drift between JSON definition and Pydantic models.**
  Mitigation: JSON schema is the single source of truth; add a CI check that
  fails if models and schema diverge.
- **HDF5 dimension-scale/reference semantics are easy to get wrong on
  write.** Mitigation: dedicated round-trip tests against the official
  template before adding new node types.
- **Scope creep from BINGO-specific metadata needs.**
  Mitigation: all customization goes through the schema overlay mechanism
  (Phase 1), never through ad hoc code branches.

## 7. Immediate Next Steps

1. ✅ Approved; Phase 0 and Phase 1 scaffolded.
2. ✅ Draft `schemas/sdhdf_v4.0.json` from the structure captured in §2 and
   keep it in sync via `tools/generate_v4_schema.py`.
3. ✅ Phase 2 I/O engine (reader/writer, lazy loading, round-trip fidelity).
4. ✅ BINGO schema variant (`schemas/bingo_sdhdf_v1.0.json`, `bingo-1.0`) with
   design doc `docs/bingo_schema.md` — **pending collaboration review** of the
   proposed BINGO defaults and field contracts (§6 open questions).
5. ✅ Phase 6 legacy line (`sdhdf_27`) delivered — py2.7+py3-compatible
   dict-tree reader/writer, interoperable at the file-format level with the
   modern line; runtime py2.7 verification deferred to Phase 9 (CI).
6. ✅ Phase 7 test-suite completion delivered — 163 tests, ~99% coverage:
   mocked-port contract tests, adapter edge cases, full read→modify→write
   integration cycles, and a `performance`-marked suite (large waterfalls,
   chunked I/O, memory-bounded lazy reads).
7. ✅ Phase 8 documentation delivered — mkdocs site with an auto-generated
   API reference (mkdocstrings), ADRs (hexagonal / dual line / schema as
   source of truth), a user guide (quickstart, schema customization, legacy
   line, SDFITS migration), and finalized/cross-linked repo docs
   (`README.md`, `CONTRIBUTING.md`, `LICENSE`, `MANIFEST.in`).
8. ✅ Phase 9 CI/CD & packaging delivered — matrix CI on Python 3.11–3.13, a
   Python 2.7 container job for `sdhdf_27` (selftest + syntax guard), a
   release workflow that enforces tag↔version↔CHANGELOG alignment and
   publishes to PyPI via trusted publishing, and a packaging fix so the
   wheel bundles the schemas.
9. **Next:** Phase 10 BINGO validation & rollout — validate against real
   BINGO data samples, collect collaboration feedback on the schema overlay,
   and prepare the handover checklist (maintainers, issue triage, support).
10. 🚧 Phase 11 DB ACCESS — **initial delivery implemented** in the decoupled
    **BingoOperations** app (`src/bingo_operations/`): CLI `bingooperations
    run --folder … --output …` + `users add` + `whoami`, sqlmodel catalog
    (SQLite / PostgreSQL), OS-identity authentication (no auto-register),
    `ALT`/`AZ`/`UTC_END` schema additions, SHA-256 hashing, and
    `tests/operations/`. Remaining: PostgreSQL CI, per-beam ALT/AZ, re-open
    product policy, GUI, acquisition-loop consumer.
11. ✅ Phase 12 Acquisition System (Uirapuru) — delivered in the **UIRAPURU**
    repository (`uirapuru_acquire` py2.7 controller, `uirapuru_record` py3 →
    SDHDF + catalog, `uirapuru_orchestrator`, `uirapuru_control`), with real
    SPEAD-64-48 and an end-to-end `--simulate` test plus the E2E notebook.
    Remaining: conda py2.7 env + `casperfpga`, real SKARAB/FPG validation on
    hardware.
12. 🚧 Phase 13 SDHDF & Acquisition NEXT SPRINT — **storage block delivered**
    (gzip/bitshuffle compression, best-effort parallel write via
    `make env-mpi`, `FILE_CREATED`/`FILE_SIZE`) and **acquisition block
    delivered** (DI `build_pipeline`, BRAM/SPEAD modes, Unix-socket/UDP
    transports, chunked sink with per-write history). Remaining:
    multi-process parallel writer, real SPEAD parser, hardware validation.
