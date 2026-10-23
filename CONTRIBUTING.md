# Contributing to BINGO_SDHDF

> Design decisions and mandatory quality standards (module docstring header,
> type-annotation policy, logging conventions, loop-variable naming) live in
> [AGENTS.md](AGENTS.md) — read it before opening a PR.

## Workflow

- Trunk-based development on `main`; short-lived feature branches
  (`feat/…`, `fix/…`, `docs/…`).
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/)
  (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).
- Versioning follows [SemVer](https://semver.org/); update `CHANGELOG.md`
  with every user-facing change.

## Local setup

The repository is a **uv workspace**: the standalone engine (`bingo-sdhdf`, at
the root) and its two companion distributions — the catalog
(`bingo_sdhdf_files/`) and the catalog web GUI (`bingo_sdhdf_catalog/`) — are
developed together and share a single `uv.lock`. The Uirapuru telescope
applications live in the separate **UIRAPURU** repository and consume the
engine as a dependency.

```bash
uv sync                     # the three projects + the `dev` dependency group
uv run pre-commit install
```

Every tool runs inside that environment: `uv run pytest`,
`uv run ruff check .`, `uv run mypy src bingo_sdhdf_files/src bingo_sdhdf_catalog/src`.
The documentation toolchain is a separate group:
`uv sync --group docs && uv run mkdocs build`.

`uv.lock` is committed and belongs to the same change as any dependency edit
(`uv lock`); the `uv-lock` pre-commit hook refuses a stale lockfile.

`pip install -e .` still works for consumers outside this repository (the
`dev`/`docs`/`netcdf` extras remain declared), but the workspace is the
supported development path.

The PostgreSQL integration tests need a real server and a **dedicated test
database** (the fixtures drop and recreate the catalog tables):

```bash
export BINGO_TEST_POSTGRES_URL=postgresql+psycopg://user:pass@localhost:5432/bingo_sdhdf_test
uv run pytest -m postgres
```

## Before opening a PR

- `uv run ruff check .` and `uv run ruff format --check .` pass.
- `uv run mypy src bingo_sdhdf_files/src bingo_sdhdf_catalog/src` passes (strict).
- `uv run pytest` passes, including any new unit/integration tests for the change.
- `uv.lock` is up to date (`uv lock --check`).
- Public functions/classes have docstrings; new modules document their role
  in the hexagonal architecture (domain / application / ports / adapters).

## Architecture rules

- `domain/` must not import from `adapters/`.
- `application/` (use cases) depends only on `ports/`, never on a concrete
  adapter.
- New SDHDF structural elements are added to `schemas/sdhdf_v4.0.json` first;
  domain models consume the schema, they do not hardcode field lists that
  duplicate it.

The rationale behind these rules lives in the architecture decision records
under [`docs/adr/`](docs/adr/0001-hexagonal-architecture.md) — read them (and
[AGENTS.md](AGENTS.md)) before proposing a change to the layering.

See [.promps/implementation_plan.md](.promps/implementation_plan.md) for the
full roadmap and rationale.

## Documentation

User & API docs live under [`docs/`](docs/index.md) and are built with
[mkdocs](https://www.mkdocs.org/) + `mkdocstrings` (auto-generated API
reference from docstrings).

```bash
pip install -e ".[docs]"
mkdocs serve        # local preview
mkdocs build        # build ./site (no drift; links to repo files stay GitHub-relative)
```

When you change a public function/class, keep its docstring accurate — it is
the API reference. New ADRs for non-trivial architecture decisions are
welcome under `docs/adr/`.
