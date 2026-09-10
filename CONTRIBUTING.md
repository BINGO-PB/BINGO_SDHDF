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

The repository holds three projects: the standalone engine (`bingo-sdhdf`, at
the root), the companion catalog (`bingo_sdhdf_files/`) and the Uirapuru
applications (the `uirapuru_telescope/` uv workspace, members in `apps/*`).
Install all of them editable in one venv:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .                        # engine (bingo-sdhdf)
pip install -e "bingo_sdhdf_files[db]"  # catalog + psycopg (db extra)
for m in uirapuru_control uirapuru_record uirapuru_orchestrator uirapuru_acquire; do
  pip install -e "uirapuru_telescope/apps/$m"
done
pip install -e ".[dev]"
pre-commit install
```

### uv workspace (Uirapuru apps)

[uv](https://docs.astral.sh/uv/) owns the workspace lock and the per-member
builds; the engine and the catalog are resolved as path dependencies
(`uirapuru_telescope/pyproject.toml` → `[tool.uv.sources]`):

```bash
cd uirapuru_telescope
uv sync                            # installs members + path deps (uv.lock is committed)
uv build --package uirapuru-record # per-member wheel/sdist (CI builds all six distributions)
uv run uirapuru_control --help     # run a member CLI from the workspace venv
```

The PostgreSQL integration tests need a real server and a **dedicated test
database** (the fixtures drop and recreate the catalog tables):

```bash
export BINGO_TEST_POSTGRES_URL=postgresql+psycopg://user:pass@localhost:5432/bingo_sdhdf_test
pytest -m postgres
```

## Before opening a PR

- `ruff check .` and `ruff format --check .` pass.
- `mypy src bingo_sdhdf_files/src uirapuru_telescope/apps/uirapuru_control/src`
  passes (strict).
- `pytest` passes, including any new unit/integration tests for the change.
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
