# BINGO_SDHDF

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
Python 2.7-compatible legacy line (`sdhdf_27`), and test-suite completion
(163 tests, ~99% coverage).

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
- **Two product lines** — modern `bingo_sdhdf` (Python ≥ 3.10) and the frozen
  `sdhdf_27` legacy line (Python 2.7 + 3.x compatible), interoperable at the
  file-format level (see [ADR-0002](docs/adr/0002-dual-product-line-sdhdf-27.md)).

## Project layout

```
src/bingo_sdhdf/   # library source (hexagonal architecture)
schemas/           # JSON structural schema(s) for SDHDF v4.0 (+ BINGO variant)
tests/             # unit / integration / performance / legacy tests
refs/              # reference paper + canonical v4.0 template file
tools/             # schema generators + module-header checker
sdhdf_27/          # frozen Python 2.7-compatible legacy line
docs/              # user & API documentation (mkdocs)
```

## Documentation

The [`docs/`](docs/index.md) site covers the [quickstart](docs/user-guide/quickstart.md),
[schema customization](docs/user-guide/schema-customization.md), the
[legacy line](docs/user-guide/legacy-line.md), [SDFITS migration notes](docs/user-guide/migration-from-sdfits.md),
the [API reference](docs/api/reference.md), and
[architecture decision records](docs/adr/0001-hexagonal-architecture.md).

To preview it locally:

```bash
pip install -e ".[docs]"
mkdocs serve
```

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
pytest
```

Quality gates: `ruff check .` · `ruff format --check .` · `mypy src` ·
`pytest` · `pre-commit run --all-files`. See
[CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) before opening a
PR.

## License

BSD-3-Clause — see [LICENSE](LICENSE).
