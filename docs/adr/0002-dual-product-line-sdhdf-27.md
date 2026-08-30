# ADR-0002 — Dual product line: modern `sdhdf_3x` + frozen `sdhdf_27`

- **Status:** accepted
- **Date:** 2026-08
- **Deciders:** BINGO collaboration software group

## Context

Telescope acquisition and analysis tooling used by BINGO spans Python 2.7
environments (older acquisition pipelines) and modern Python ≥ 3.10
environments. Both must be able to read and write SDHDF files that interoperate
at the file-format level. A single codebase written in the intersection of
Python 2.7 and 3.x would have to give up typing, dataclasses, f-strings, and
Pydantic — the very features the modern line relies on for schema-driven
validation.

## Decision

Maintain **two coexisting product lines**:

- **`sdhdf_3x`** (under `src/bingo_sdhdf/`) — modern implementation,
  Python ≥ 3.10, actively developed. Primary target for all new features:
  rich validation, history/provenance, netCDF export, performance work.
- **`sdhdf_27`** (at the repository root, outside `src/`) — frozen-scope
  reader/writer written in a **Python 2.7 + 3.x common subset**: no type
  annotations, no f-strings, no dataclasses. Receives only critical fixes and
  occasional JSON-schema updates needed to stay interoperable.

Both lines share the **same JSON schema documents** (`schemas/`) as the
structural contract. Interoperability is verified continuously by contract
tests (`tests/legacy/`) that write a file on one line and read it on the
other, and by validating legacy-written files against the shared schema.

## Consequences

- **Positive:** the modern line keeps rich tooling; the legacy line stays
  small and frozen; file-format interop is a tested property, not an
  assumption.
- **Positive:** the legacy line is excluded from the modern toolchain
  (ruff `extend-exclude`, outside mypy/hook scope), so modern lint/type rules
  never force Python-3-only syntax into it.
- **Negative:** Python 2.7 **runtime** verification requires an isolated
  py2.7 interpreter/container (deferred to the CI phase — see
  [the implementation plan](../reference/implementation-plan.md)); today the
  legacy line is exercised under Python 3 only.
- **Negative:** duplicated reader/writer logic between the two lines (the
  legacy line deliberately does not import the modern package).

## Alternatives considered

- **One codebase in the py2.7∩3.x subset:** rejected — sacrifices the modern
  line's core features.
- **Porting `sdhdf_3x` to run on py2.7:** rejected — Pydantic v2 and modern
  typing are unavailable there.
