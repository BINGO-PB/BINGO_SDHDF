# ADR-0004 — Database access layer (DB ACCESS)

- **Status:** accepted — initial delivery implemented (Phase 11)
- **Date:** 2026-08
- **Deciders:** BINGO collaboration software group
- **Relates to:** [todo.md § DB ACCESS](../reference/requirements-traceability.md), [ADR-0001](0001-hexagonal-architecture.md), [ADR-0002](0002-dual-product-line-sdhdf-27.md), [database access user guide](../user-guide/database-access.md)

> **Update (S5–S7, 2026-09-09).** The application was extracted from the
> engine distribution into the top-level `bingo_sdhdf_files` project (S5) and
> renamed with the rest of the stack: distribution `bingo-sdhdf-files`, CLI
> `bingo-sdhdf-files` (alias `bingooperations` kept), connection env var
> `BINGO_SDHDF_FILES_DB_URL` (legacy `BINGO_OPERATIONS_DB_URL` honoured with a
> deprecation warning). S7 added explicit provisioning (`db init` / `db
> status`, `adapters/postgres/schema.py`) and a CI job validating the catalog
> against a real PostgreSQL 16 server.

## Context

The project brief ([`todo.md` § DB ACCESS](../reference/requirements-traceability.md)) adds a
**persistence layer** on top of the SDHDF file engine:

- Each beam must carry **ALT / AZ** pointing information, and each observation
  must have **UTC_END populated automatically**.
- A folder layout **`Observations_Settings/<observation>/`** holds the source
  files referenced by the metadata (`BITSTREAM`, `DIAGRAM_FILE`); the
  application computes the **hashes** from those files.
- A **PostgreSQL** database runs on a machine.
- A **users table** (sketched in `BINGO.erd`) and an application-provided
  **engine + sqlmodel models** create the table schema, allow **authorized
  access with passwords**, create datasets, store user information, and
  **register observation products when files are closed**.

Two constraints shape the design:

1. **Hexagonal discipline (ADR-0001).** `application/` may only depend on
   `ports/` (`typing.Protocol`), never on a concrete database driver. The
   storage backend (today h5py; for the DB, SQLAlchemy/sqlmodel) must stay
   swappable and testable with fakes.
2. **Scope.** DB ACCESS was new work; this ADR fixed the *shape* of the layer
   (ports + sqlmodel adapter) and was implemented as an initial delivery in
   the decoupled **BingoOperations** application (`src/bingo_operations/`):
   `BINGO.erd` is now filled (Users/Project/Observations), the BINGO schema
   gained `ALT`/`AZ`/`UTC_END`, and the CLI `bingo-sdhdf-files run` creates the
   file and registers observation products. Remaining work is tracked in
   [Phase 11](../reference/implementation-plan.md).

## Decision

Adopt a hexagonal, schema-compatible persistence layer with these parts:

### 1. New ports (interfaces)

- **`ObservationRegistryPort`** — abstract interface for the observation
  lifecycle: `register_user`, `authorize(credentials)`, `create_dataset(...)`,
  `register_product(...)`, `close_observation(...)`. Application code depends
  only on this protocol.
- **`SecretStorePort`** — abstract interface for reading database credentials
  (from env / config / a secret file) so passwords never leak into the domain
  or use cases.

### 2. A PostgreSQL adapter (`adapters/postgres/`)

- **sqlmodel** (SQLAlchemy 2.0 under the hood) for models and schema
  creation — `SQLModel.metadata.create_all(engine)` on startup, behind the
  port.
- Engine constructed at the **composition root** (`factory.py`), with the
  connection string resolved from the environment (see the
  [user guide](../user-guide/database-access.md) for the proposed env
  variables).
- **OS-identity authentication** via `ObservationRegistryPort.authorize_machine`
  (the OS/machine user is the identity; **no auto-registration** — an
  unregistered OS user is denied, users are added via the CLI `users add`
  entrypoint). An optional password may be stored hashed for a future GUI
  login. **Observation close/registration is automatic and does not require
  authentication**: as soon as the HDF file closes, the application registers
  the observation and its products.

### 3. Data model (PostgreSQL)

- **`users`** — the table sketched in `BINGO.erd` (proposed columns in the
  [user guide](../user-guide/database-access.md) § *Data model*): identity
  fields plus a password hash (never plain text).
- **`observations`** — one row per observation, with `UTC_START` and an
  auto-populated **`UTC_END`** on close.
- **`products`** — the datasets/artifacts produced by an observation
  (SDHDF file path, hash, size, timestamps), linked to `observations`.

### 4. Metadata & schema changes (SDHDF side)

- **Beam ALT / AZ** — per-beam `ALT` / `AZ` (`float64`, `deg`) in the BINGO
  schema's `beam_parameters`, filled from the metadata `beams` list (one row
  per beam; falls back to the single `beam` group). (Schema change; see
  [Phase 11](../reference/implementation-plan.md).)
- **UTC_END auto** — populate on file close, mirroring the existing
  `UTC_START` handling in the observation-metadata template.
- **Hash generation** — the app reads `Observations_Settings/<observation>/`
  and computes SHA-256 over `BITSTREAM` / `DIAGRAM_FILE`, filling the
  existing `BITSTREAM_HASH` / `DIAGRAM_HASH` fields (which are `"None"`
  placeholders today) and recording them in the registry.

### 5. Registration on file close

Closing/committing an observation file triggers, through the port:

1. compute hashes from `Observations_Settings/`;
2. set `UTC_END`;
3. upsert the observation row;
4. insert the product rows (file path, hash, size, owner).

### 6. Catalog policy (S10)

A **closed** observation is *delivered data*: it is never modified implicitly.

- **Re-open / re-close** — `register_observation` / `close_observation` take
  `force` (CLI: `bingo-sdhdf-files run --re-register`). Without it, touching a
  closed observation raises `ObservationAlreadyClosedError`, and `run` checks
  the policy **before** writing anything (`is_closed`), so a refused run leaves
  the filesystem untouched. With `force`, the newly registered products are
  **merged** into the recorded ones (`kind:path` union, existing entries
  first), so a re-registration never drops history.
- **Passwords** — optional, stored as PBKDF2-SHA256
  (`iterations$salt_hex$digest_hex`, 200 000 iterations, 16-byte salt) through
  `set_password` (rotation: `bingo-sdhdf-files users passwd --name …`;
  clearing: `--clear`). `authenticate(username, password)` verifies with a
  constant-time comparison and raises the *same* `ValueError` for an unknown
  user, a user without a password and a wrong password. The OS (machine)
  identity stays the primary login for the acquisition flow.

## Consequences

- **Positive:** the DB stays swappable (SQLite for tests/dev, PostgreSQL in
  production) because application code only sees `ObservationRegistryPort`.
- **Positive:** ALT/AZ, UTC_END, and hashing are *either* schema/domain
  changes *or* adapter behavior — each independently testable.
- **Positive:** passwords are hashed and reach the app only through a
  `SecretStorePort`; no credentials in domain code.
- **Negative:** sqlmodel/SQLAlchemy adds a dependency and a small amount of
  startup schema-migration machinery.
- **Negative:** the SDHDF schema must change (new `beam_parameters` fields),
  which is a contract change to review via the schema-generation tools.

## Alternatives considered

- **Raw `psycopg2` in application code:** rejected — violates ADR-0001
  (concrete adapter coupling) and is hard to mock.
- **Plain SQLAlchemy without sqlmodel:** viable fallback, but sqlmodel gives
  Pydantic-style validation consistent with the rest of the codebase; a
  shared `users`/`observations`/`products` contract is cleaner as SQLModel
  models.
- **Filesystem-only registry (no DB):** rejected — the brief explicitly
  requires PostgreSQL and cross-machine access.
- **Storing user info only inside the SDHDF file:** insufficient — the DB is
  the authoritative catalog for users and products; the file carries
  provenance (`history`, `software_versions`) instead.

## Open questions (for review)

1. Exact columns for the `users` table — **`BINGO.erd` is empty**; the
   [user guide](../user-guide/database-access.md) proposes a starting set.
2. Password policy — **resolved in S10**: PBKDF2-SHA256, 200 000 iterations,
   16-byte salt, `iterations$salt$digest` format, rotation via `users passwd`
   (see § 6 *Catalog policy*); argon2/bcrypt remain possible future upgrades.
3. Whether `UTC_END` should also be written into the SDHDF `primary_header`
   or only registered in the DB — implemented both ways (schema + catalog).
4. DB connection pooling / retry policy for the acquisition machine.

See the [database access user guide](../user-guide/database-access.md) for the
detailed design and workflows.
