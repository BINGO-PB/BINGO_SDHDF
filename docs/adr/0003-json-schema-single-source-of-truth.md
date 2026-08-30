# ADR-0003 — JSON schema is the single source of truth

- **Status:** accepted
- **Date:** 2026-08
- **Deciders:** BINGO collaboration software group

## Context

The SDHDF v4.0 hierarchy (groups, datasets, fields, attribute contracts) is
large and easy to get wrong if it is described in more than one place. If the
Pydantic meta-model hardcoded field lists that duplicated the JSON schema,
the two would drift: a field added to the JSON would silently miss the
validation, or vice-versa. This risk is explicitly called out in the
implementation plan (§6) and is compounded by project-specific variants (the
BINGO overlay).

## Decision

Treat `schemas/*.json` as the **single source of truth** for the SDHDF
structural contract:

- The Pydantic meta-model (`domain/schema_model.py`) describes *the shape of
  the schema itself*, not SDHDF content; actual structure is consumed through
  the `SchemaRepositoryPort` (JSON-file adapter).
- The BINGO variant (`schemas/bingo_sdhdf_v1.0.json`) is **derived**, not
  hand-maintained: `tools/generate_bingo_schema.py` applies an explicit
  override spec (`FIELD_DEFAULTS`, `FIELD_DTYPES`, `ADD_FIELDS`,
  `REPLACE_FIELDS`, `ADD_DATASETS`) to the v4.0 base.
- Regenerate the structural schemas **only** via `tools/generate_v4_schema.py`
  / `tools/generate_bingo_schema.py`; never hand-edit the structural shape of
  the JSON.
- A reproducibility test fails CI if the committed JSON is out of sync with
  the generator output.

## Consequences

- **Positive:** no duplicated field lists in code; schema customization
  (BINGO) is a data operation, never an ad-hoc code branch.
- **Positive:** the legacy `sdhdf_27` line shares the same JSON contract, so
  both lines stay aligned.
- **Negative:** discipline is required — schema changes must go through the
  generators and a reproducibility check.

## Alternatives considered

- **Hand-maintained Pydantic models mirroring the JSON:** rejected — drift
  risk, directly contradicts the plan's risk register.
- **Schema embedded in code only:** rejected — no runtime schema repository,
  no clean overlay mechanism, and the legacy line could not share it.
