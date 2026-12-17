# BINGO_SDHDF

[![CI](https://github.com/BINGO-PB/BINGO_SDHDF/actions/workflows/ci.yml/badge.svg)](https://github.com/BINGO-PB/BINGO_SDHDF/actions/workflows/ci.yml)
[![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD--3--Clause-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)

Schema-driven engine to **read, write, validate, and inspect** files compliant
with **SDHDF v4.0** (Spectral-Domain Hierarchical Data Format), built for the
BINGO radio telescope collaboration.

The SDHDF group/dataset/attribute hierarchy is described in JSON schema
documents ([`schemas/`](docs/user-guide/schema-customization.md)), validated
at runtime with [Pydantic](https://docs.pydantic.dev/), so the structure can
be inspected, customized (via an overlay schema), and kept in sync with the
reference template **without touching engine code**.

> Full documentation lives at **[docs/](docs/index.md)** (also rendered as an
> [mkdocs](https://www.mkdocs.org/) site — see *Documentation* below).

## Status

Pre-alpha. The phased roadmap is in
[`.promps/implementation_plan.md`](.promps/implementation_plan.md). Delivered
so far: SDHDF v4.0 schema + BINGO variant, I/O engine, file creation,
validation & introspection, history/provenance, netCDF4 export, the frozen
Python 2.7-compatible legacy line (`sdhdf_27`), test-suite completion
(185 tests), and the DB ACCESS **Bingo Sdhdf Files** companion application
(`bingo_sdhdf_files/`; CLI `bingo-sdhdf-files run`, sqlmodel catalog) with its
**catalog GUI** (`bingo_sdhdf_catalog/`; FastAPI web app + JSON API).

## Features

- **Schema-driven** — structure lives in `schemas/*.json` (single source of
  truth), not in code; variants (e.g. BINGO) are derived, not forked.
- **Hexagonal** — `application/` depends only on `ports/` (`typing.Protocol`),
  never on a concrete adapter; the h5py backend and JSON schema repository are
  wired at the composition root (`factory.py`).
- **Lazy payloads** — large waterfalls are exposed as `LazyDataset` handles
  until requested; eager reads are one flag away.
- **Create / read / write / validate / visualize** — plus provenance
  (`history`, `software_versions`) and an optional **netCDF4** export adapter.
- **Two product lines** — modern `bingo_sdhdf` (Python ≥ 3.11) and the frozen
  `sdhdf_27` legacy line (Python 2.7 + 3.x compatible), interoperable at the
  file-format level (see [ADR-0002](docs/adr/0002-dual-product-line-sdhdf-27.md)).
- **Bingo Sdhdf Files** — companion application (`bingo_sdhdf_files/`,
  distribution `bingo-sdhdf-files`) with a CLI:
  `bingo-sdhdf-files run --folder <obs> --output <file>` turns an
  observation-settings folder into an empty SDHDF file with metadata
  (ALT/AZ, auto `UTC_END`, SHA-256 hashes) and registers users/observations/
  products in a PostgreSQL/sqlmodel catalog, provisioned with
  `bingo-sdhdf-files db init` (see
  [ADR-0004](docs/adr/0004-database-access-layer.md) and the
  [database access guide](docs/user-guide/database-access.md)).
- **Catalog GUI** — `bingo-sdhdf-catalog` (`bingo_sdhdf_catalog/`): a FastAPI +
  Jinja2 web application to browse observations/products, administer users and
  serve the catalog JSON API (`/api/v1`), with session login over the catalog
  passwords (see [ADR-0008](docs/adr/0008-catalog-gui-stack.md) and the
  [catalog GUI guide](docs/user-guide/catalog-gui.md)).
- **Acquisition System (Uirapuru)** — the telescope-side applications
  (`uirapuru_control`, `uirapuru_acquire`, `uirapuru_record`,
  `uirapuru_orchestrator`; [ADR-0005](docs/adr/0005-acquisition-system.md),
  [ADR-0006](docs/adr/0006-sdhdf-next-sprint.md)) live in the separate
  **UIRAPURU** repository (`src/uirapuru_telescope/` uv workspace), which
  consumes this engine as a dependency. What stays here is the engine-side
  support they rely on: chunked/history writes, gzip compression and the
  best-effort parallel write (`make env-mpi` builds the MPI h5py env).

## Project layout

```
src/bingo_sdhdf/     # library source (hexagonal architecture)
bingo_sdhdf_files/   # decoupled DB ACCESS / observation-management app (CLI)
bingo_sdhdf_catalog/ # catalog web GUI + JSON API (FastAPI)
schemas/             # JSON structural schema(s) for SDHDF v4.0 (+ BINGO variant)
tests/               # unit / integration / performance / legacy / catalog tests
refs/                # reference paper + canonical v4.0 template file
tools/               # schema generators + module-header checker
sdhdf_27/            # frozen Python 2.7-compatible legacy line
docs/                # user & API documentation (mkdocs)
```

## Documentation

The [`docs/`](docs/index.md) site covers the [quickstart](docs/user-guide/quickstart.md),
[schema customization](docs/user-guide/schema-customization.md), the
[legacy line](docs/user-guide/legacy-line.md), [SDFITS migration notes](docs/user-guide/migration-from-sdfits.md),
the [database access proposal](docs/user-guide/database-access.md) (planned
PostgreSQL/sqlmodel persistence layer), the
[API reference](docs/api/reference.md), the
[glossary](docs/reference/glossary.md), a
[requirements traceability](docs/reference/requirements-traceability.md) map
(every `todo.md` item → docs/code/tests), and
[architecture decision records](docs/adr/0001-hexagonal-architecture.md)
(including the [ADR-0004 database access layer](docs/adr/0004-database-access-layer.md)
and the [ADR-0005 acquisition system](docs/adr/0005-acquisition-system.md)).

To preview it locally:

```bash
uv sync --group docs
uv run mkdocs serve
```

## Development setup

This repository is a **uv workspace**: the engine (root), the companion
catalog (`bingo_sdhdf_files/`) and the catalog GUI (`bingo_sdhdf_catalog/`)
share one `uv.lock`.

```bash
uv sync                 # the three projects + the `dev` dependency group
uv run pre-commit install
uv run pytest
```

Quality gates: `uv run ruff check .` · `uv run ruff format --check .` ·
`uv run mypy src bingo_sdhdf_files/src bingo_sdhdf_catalog/src` ·
`uv run pytest` · `uv run pre-commit run --all-files`. See
[CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) before opening a
PR.

## License

BSD-3-Clause — see [LICENSE](LICENSE).
