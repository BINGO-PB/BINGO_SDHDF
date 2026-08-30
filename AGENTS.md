# AGENTS.md — Design Decisions & Quality Standards

This file is the authoritative reference for how code is written and
reviewed in **BINGO_SDHDF**. It applies to human contributors and to any AI
coding agent working in this repository. For the phased roadmap and
architecture rationale, see [.promps/implementation_plan.md](.promps/implementation_plan.md).

## 1. Architecture decisions

- **Hexagonal (ports & adapters).** `domain/` never imports from
  `adapters/`. `application/` (use cases) depends only on `ports/`
  (`typing.Protocol` interfaces), never on a concrete adapter.
- **JSON schema is the single source of truth** for the SDHDF structural
  contract (`schemas/sdhdf_v4.0.json`). Domain models consume it through the
  `SchemaRepositoryPort`; do not hardcode field lists that duplicate it.
- **Scope is locked to SDHDF `HEADER_DEFINITION_VERSION = 4.0`.** Older
  variants (e.g. the v1.9 real-data fixture in `data/`) are out of scope for
  the domain/adapters layers unless a future phase explicitly reopens this
  decision.
- **Pydantic models are `frozen=True`** for schema/meta-model types —
  they represent an immutable structural contract, not mutable observation
  state.
- Regenerate `schemas/sdhdf_v4.0.json` only via `tools/generate_v4_schema.py`;
  never hand-edit its structural shape.

## 2. Module docstring header

Every Python module starts with a docstring that states its own repo-relative
path (first line), a brief description, and the collaboration marker lines,
in this exact shape:

```python
"""src/bingo_sdhdf/domain/schema_model.py

Pydantic meta-model describing the SDHDF v4.0 structural schema.

# BINGO Collaboration
# @BINGO-PB
"""
```

Rules:
- Line 1 of the docstring is the file path relative to the repository root,
  using forward slashes.
- Followed by a blank line, then one or more lines of plain-language
  description.
- Ends with a blank line, then exactly `# BINGO Collaboration` and
  `# @BINGO-PB` as the final two lines, in that order.
- Enforced automatically by the `check-module-header` pre-commit hook
  (`tools/check_module_header.py`) across `src/`, `tests/`, and `tools/`.

## 3. Type annotations

- Annotate all function/method signatures and public attributes.
- Use **builtin primitive and standard-library data types**, not typing
  aliases: `list[str]`, `dict[str, int]`, `tuple[str, ...]`, `str | None` —
  never `typing.List`, `typing.Dict`, `typing.Optional`, `typing.Union`.
- `from __future__ import annotations` at the top of every module keeps this
  syntax valid regardless of the minimum supported Python version.
- Prefer precise domain/Pydantic types over `Any`; `Any` is only acceptable
  at genuine I/O boundaries (e.g. parsing raw HDF5 attribute values).

## 4. Logging

- Never build a log message with an f-string (or `.format()`/`%`)
  inline inside the logging call. Assign the message to a variable first,
  then pass the variable:

```python
# Correct
msg = f"Loaded schema version {version!r} from {path}"
logger.info(msg)

# Incorrect — flagged by ruff (G004)
logger.info(f"Loaded schema version {version!r} from {path}")
```

- This is enforced by the `G` (`flake8-logging-format`) ruff rule set.

## 5. Loop variables

- Name an intentionally unused loop variable `_` (or `_name` if a
  descriptive-but-unused name aids readability):

```python
for _ in range(retries):
    ...

for _key, value in mapping.items():
    accumulate(value)
```

- Ruff/mypy do not flag `_`-prefixed names as unused, so this convention is
  self-enforcing under `F841`.

## 6. Quality control tooling

- **Lint/format:** `ruff check .` and `ruff format --check .`
  (`pyproject.toml` → `[tool.ruff]`), including the `G` logging-format rules.
- **Types:** `mypy src` (strict).
- **Tests:** `pytest` (unit/integration/performance per
  `.promps/implementation_plan.md` §5).
- **Git hooks:** run `pre-commit install` once after cloning. Hooks
  (`.pre-commit-config.yaml`) run on every commit:
  - `ruff` (lint + format)
  - `mypy` (on `src/`)
  - `trailing-whitespace`, `end-of-file-fixer`, `check-yaml`,
    `check-added-large-files`, `detect-private-key`
  - `check-module-header` (local hook, §2 above)
- CI (`.github/workflows/ci.yml`) re-runs lint, type-check, and tests on
  every push/PR as a backstop for anyone who skips local hooks.
