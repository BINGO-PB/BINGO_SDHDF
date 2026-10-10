# Database access — BingoOperations (DB ACCESS)

This page describes the **persistence layer** from the project brief
([`todo.md` § DB ACCESS](../reference/requirements-traceability.md)) and its
**initial implementation** in the decoupled application **BingoOperations**
(`bingo_sdhdf_files/`). The architecture decision is captured in
[ADR-0004](../adr/0004-database-access-layer.md); the roadmap slot is
[Phase 11](../reference/implementation-plan.md).

> **Status: initial delivery implemented.** SQLite is used for development/
> tests; PostgreSQL requires the optional `db` extra of `bingo_sdhdf_files`
> (`psycopg`). The `users`
> table extends the ERD with a `password_hash` column for authorized access.

## 1. Purpose

A PostgreSQL-backed catalog that, together with the SDHDF engine, records
**who** acquired **what** observation, with the **products** produced, and
keeps the observation's metadata (`ALT/AZ`, `UTC_START`/`UTC_END`) and file
hashes consistent with what is stored on disk.

```mermaid
flowchart LR
    subgraph App[bingo_sdhdf application]
        U[Use cases] --> P[ObservationRegistryPort]
    end
    subgraph Db[Persistence layer]
        P --> A[postgres adapter: sqlmodel models]
        A --> PG[(PostgreSQL)]
    end
    subgraph Files[File layer]
        U --> F[(SDHDF file)]
        F --> O[Observations_Settings/obs/BITSTREAM, DIAGRAM_FILE]
    end
```

## 2. Proposed data model

### `users` (sketched in `BINGO.erd`)

| Column | Type | Notes |
|--------|------|-------|
| `id` | `int` PK | auto |
| `username` | `str` unique | login |
| `full_name` | `str` | display name |
| `email` | `str` | contact |
| `role` | `str` | e.g. `operator`, `scientist`, `admin` |
| `password_hash` | `str` | **never** plain text |
| `created_at` | `datetime` | auto |
| `active` | `bool` | enabled/disabled |

### `observations`

| Column | Type | Notes |
|--------|------|-------|
| `id` | `int` PK | auto |
| `name` | `str` unique | matches `Observations_Settings/<name>/` |
| `project_id` | `str` | from `primary_header.PROJECT_ID` |
| `operator_id` | `int` FK → `users.id` | who created it |
| `utc_start` | `datetime` | from file |
| `utc_end` | `datetime` | **auto-populated on close** |
| `status` | `str` | `open` / `closed` |
| `beam_alt` / `beam_az` | `float[]` | per-beam ALT / AZ |
| `file_hash` | `str` | SHA-256 of the SDHDF file |

### `products`

| Column | Type | Notes |
|--------|------|-------|
| `id` | `int` PK | auto |
| `observation_id` | `int` FK → `observations.id` | parent |
| `kind` | `str` | `sdhdf`, `bitstream`, `diagram`, `netcdf` |
| `name` | `str` | file name |
| `path` | `str` | storage path |
| `sha256` | `str` | content hash |
| `size_bytes` | `int` | file size |
| `registered_by` | `int` FK → `users.id` | author |
| `registered_at` | `datetime` | auto |

## 3. Configuration

Environment variables (resolved via `SecretStorePort`):

```bash
export BINGO_SDHDF_FILES_DB_URL=postgresql+psycopg://bingo:******@db-host:5432/bingo
```

The legacy `BINGO_OPERATIONS_DB_URL` name (pre-S7) is still honoured with a
deprecation warning. For local development/tests the same port can be backed
by SQLite (`sqlite:///bingo.db`) — no application code changes.

### 3.1 Provisioning with PostgreSQL

Local development uses a `postgres:16-alpine` container (compose project
`postgresql`, container `postgres_container`, port 5432). Use a **dedicated
database** for the catalog (and a separate one for tests):

```bash
docker exec postgres_container createdb -U radio bingo_sdhdf_test
export BINGO_SDHDF_FILES_DB_URL=postgresql+psycopg://radio:<password>@localhost:5432/bingo_sdhdf_test
bingo-sdhdf-files db init     # create the catalog tables (idempotent)
bingo-sdhdf-files db status   # connectivity + tables + row counts (exit 1 if incomplete)
```

`db init` is the explicit provisioning step (`SQLModel.metadata.create_all`);
`run`/`users add` still initialize the schema on demand if the database is
empty. The `db` extra of `bingo_sdhdf_files` provides the `psycopg` driver.

CI runs the `postgres`-marked tests against a `postgres:16-alpine` service (job
`postgres`): `tests/operations/test_postgres_integration.py` (provisioning,
`db status`, OS-identity user flow and the full `run` → close cycle). The
acquisition E2E (the control plane driving `uirapuru_orchestrator`/
`uirapuru_record` with `--db-url` pointing at PostgreSQL) moved with those
applications to the UIRAPURU repository, where it runs in that project's own
CI. Locally, set `BINGO_TEST_POSTGRES_URL` to a database
whose name contains `test` (the fixtures drop and recreate the catalog tables
and refuse to touch any other database), then run `pytest -m postgres`.

## 4. Workflows

### 4.1 Initialize the schema

The catalog schema is provisioned explicitly with `bingo-sdhdf-files db init`
(sqlmodel `SQLModel.metadata.create_all`), creating `users`, `project`,
`observations` and `observation_users` if absent (behind
`ObservationRegistryPort`). `run`/`users add` run the same idempotent
initialization before writing.

### 4.2 Users & authentication (OS identity)

Authentication uses the **OS (machine) user identity** — the machine login
already authenticated the person, so no application password is needed.
`ObservationRegistryPort.authorize_machine(username)` resolves the catalog
user by name and **does not auto-register**: an unregistered OS user is
denied. Users are added explicitly via the CLI **registration entrypoint**:

```bash
export BINGO_SDHDF_FILES_DB_URL=postgresql+psycopg://bingo:******@db-host:5432/bingo
bingo-sdhdf-files users add --name operator --email operator@bingo.org
```

`--password` is optional and stored hashed for a future GUI login. Check who
the machine sees and whether they are registered:

```bash
bingo-sdhdf-files whoami [--db-url ...]   # machine user: <os-user> -> registered | NOT registered
```

The optional password can be set or rotated (PBKDF2-SHA256, 200 000
iterations, 16-byte salt, stored as `iterations$salt$digest`):

```bash
bingo-sdhdf-files users passwd --name operator --password '<new-secret>'
bingo-sdhdf-files users passwd --name operator --clear   # OS identity only
```

`ObservationRegistryPort.authenticate(username, password)` verifies a password
with a constant-time comparison and raises the *same* error for an unknown
user, a user without a password and a wrong password — ready for the future
GUI login.

The `run`/close flow does **not** require authentication: as soon as the HDF
file is created/closed, the application registers the observation and its
products automatically (the observer is the OS user running the command).

### 4.3 Create the dataset (`bingo-sdhdf-files run`)

```bash
bingo-sdhdf-files run \
  --folder /data/Observations_Settings/BS-001-night01 \
  --output /data/products/BS-001-night01.hdf \
  --beams 28 --bands 2
```

The `run` use case (`application/run.py`):

1. loads `observation_metadata.json` from the folder;
2. reads `BITSTREAM` and `DIAGRAM_FILE` from the folder and computes
   **SHA-256**, filling `BITSTREAM_HASH` / `DIAGRAM_HASH`;
3. auto-fills **`UTC_START`** (if unset) and **`UTC_END`** (now);
4. writes the empty SDHDF file via the `SdhdfFileCreatorPort` (backed by
   `bingo_sdhdf.factory.init_observation`), with **per-beam ALT / AZ**: a
   `beams` list in the metadata fills each `beam_parameters` row and drives
   the number of beam instances (falling back to the single `beam` group);
5. registers the observation automatically on close (no credentials) — the
   observer name is read from the metadata and its products (bitstream,
   diagram, SDHDF file) are recorded in the catalog.

### 4.4 Close the observation (register products)

`run` opens and closes the observation in one shot: it sets `UTC_END`
(catalog `date_end`) and registers the `products` summary (bitstream, diagram,
SDHDF file paths) — automatically, without database authentication. The same
`ObservationRegistryPort.close_observation` can be called by the acquisition
loop that fills the file with data.

### 4.5 Catalog policy (re-open / re-close)

A **closed** observation is delivered data and is never modified implicitly
(S10 policy):

- Re-running `bingo-sdhdf-files run` for an already closed observation is
  **refused before anything is written** (`ObservationAlreadyClosedError`; the
  CLI exits 1 with a hint). Use `--re-register` to do it explicitly.
- With `--re-register`, `close_observation` **merges** the products
  (`kind:path` union, existing entries first) and refreshes `date_end`, so a
  re-registration never drops history.
- The policy lives in the port (`ObservationRegistryPort.is_closed` and the
  `force` argument), so every registry implementation (SQLite, PostgreSQL)
  behaves the same — see [ADR-0004](../adr/0004-database-access-layer.md) § 6.

## 5. SDHDF-side changes (Phase 11) ✅ delivered

| Requirement | Change | Where |
|-------------|--------|-------|
| Beam **ALT / AZ** | `beam_parameters` fields (`float64`, unit `deg`) | `tools/generate_bingo_schema.py` → `schemas/bingo_sdhdf_v1.0.json` |
| **UTC_END** auto | `primary_header` field (`|S19`); `UTC_START` widened to `|S19` | `tools/generate_bingo_schema.py`, `refs/observation_metadata.json`, `application/run.py` |
| **Hashes** from files | SHA-256 of `BITSTREAM` / `DIAGRAM_FILE` | `application/hashing.py`, `application/run.py` |

## 6. Testing strategy ✅ delivered

- **Unit:** registry against **SQLite** (`tests/operations/test_repository.py`),
  including the catalog policy (refuse/force + product merge) and the password
  hashing/authentication; hashing (`test_hashing.py`), schema fields
  (`test_schema_fields.py`).
- **Integration:** `run` end-to-end with the real `bingo_sdhdf` file creator,
  validating the produced file against `bingo-1.0` and checking `ALT/AZ` and
  `UTC_END` on disk (`test_run.py`).
- **CLI:** `bingo-sdhdf-files run` / `users add` / `users passwd` via
  `typer.testing.CliRunner` (`test_cli.py`).
- **PostgreSQL (`postgres` marker):** `test_postgres_integration.py` (schema,
  `db init`/`db status`, users, `run` → close) and the acquisition E2E in
  `tests/control/integration/test_e2e_simulate.py`; run with
  `BINGO_TEST_POSTGRES_URL` and `pytest -m postgres`.
- **Contract:** hashes match `hashlib.sha256`; `UTC_END` present in file and
  catalog; products rows match files on disk.

## 7. Open questions

1. ✅ Resolved: `BINGO.erd` filled (Users/Project/Observations) and mapped to
   sqlmodel models; `password_hash` added for authorized access.
2. ✅ Resolved (initial): password hashing uses **PBKDF2-SHA256** (stdlib);
   argon2/bcrypt can replace it later without changing the port.
3. ✅ Resolved: `UTC_END` is written both into the file `primary_header` and
   into the catalog (`date_end`).
4. What happens to `products` when an observation is re-opened (append vs
   replace)?
5. Connection pooling / retry for the acquisition machine (PostgreSQL).

## See also

- [ADR-0004 — Database access layer](../adr/0004-database-access-layer.md)
- [Requirements traceability](../reference/requirements-traceability.md)
- [Implementation plan — Phase 11](../reference/implementation-plan.md)
- [Glossary](../reference/glossary.md)
