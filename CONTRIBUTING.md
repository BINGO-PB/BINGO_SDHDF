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

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

## Before opening a PR

- `ruff check .` and `ruff format --check .` pass.
- `mypy src` passes (strict mode for `bingo_sdhdf`).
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

See [.promps/implementation_plan.md](.promps/implementation_plan.md) for the
full roadmap and rationale.
