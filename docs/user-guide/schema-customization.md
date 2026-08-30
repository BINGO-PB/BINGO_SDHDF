# Schema customization

SDHDF v4.0 structure is described by JSON schemas under `schemas/`. The
engine reads them through the `SchemaRepositoryPort`, so **structure lives in
data, not in code** — you customize a variant without touching the engine.

## The registry and versions

`JsonSchemaRepository` (the default adapter) loads every `schemas/*.json` and
indexes it by the JSON `version` field:

| File                          | `version`    | Purpose                          |
|-------------------------------|--------------|----------------------------------|
| `schemas/sdhdf_v4.0.json`     | `4.0`        | canonical SDHDF v4.0 base        |
| `schemas/bingo_sdhdf_v1.0.json`| `bingo-1.0` | BINGO variant (proposal)         |

```python
from bingo_sdhdf.factory import default_schema_repository

repo = default_schema_repository()
schema = repo.get("bingo-1.0")          # or "4.0"
print(repo.available_versions())
```

## How the BINGO variant is derived

The BINGO schema is **not** a fork: `tools/generate_bingo_schema.py` starts
from the v4.0 base and applies an explicit override spec:

- **keeps** the entire v4.0 tree (groups, datasets, kinds, attribute
  contracts);
- **sets BINGO-typical defaults** on standard fields (e.g. `primary_header`,
  `beam_parameters`, `band_parameters`);
- **replaces the placeholder configuration tables** (v4.0's single `"0"`
  column) with real BINGO fields (`controller_configuration` and others);
- **adds a few BINGO-specific fields** to `beam_parameters` /
  `band_parameters`;
- **widens `|S4` fields** that must hold longer values (e.g. `INSTRUMENT`
  `|S4` → `|S8` so `"BINGO"` fits — `|S4` truncates to `"BING"`).

Regenerate whenever the base changes:

```bash
python tools/generate_bingo_schema.py
```

A reproducibility test fails CI if the committed JSON is out of sync with the
generator — see [ADR-0003](../adr/0003-json-schema-single-source-of-truth.md).

## The schema meta-model

Each JSON schema is validated into a Pydantic meta-model
(`domain/schema_model.py`) that describes the shape of the format:

- `GroupSchema` — a group, with `sdhdf_class`, `repeatable`/`name_pattern`,
  child groups/datasets, and per-node attribute contract;
- `DatasetSchema` — a table (has `fields`) or a data array (`fields=None`);
- `FieldSchema` — one table column, with `dtype`, `unit`, `description`,
  `default`, and optional `values` (allowed enum values);
- `AttributeSchema` — one `(description, unit, default)` triplet.

Enums are expressed via `FieldSchema.values`:

```json
{
  "name": "MODEL",
  "dtype": "|S8",
  "values": ["Skarab", "USRP", "Callisto", "SDR", "Other"]
}
```

Validation (`validate_sdhdf`) rejects a row value that is not in `values`
(except the `"None"` unset marker).

## Adding your own variant

1. Write a generator (or a script) that loads the base schema and applies
   your overrides — mirror `tools/generate_bingo_schema.py`.
2. Emit a new `schemas/<your>_v1.0.json` whose `version` field is your
   registry key.
3. Use it through the repository: `repo.get("<your-version>")`, or
   `factory.create_sdhdf(path, version="<your-version>")`.

The full BINGO contract and rationale are documented in
[the BINGO schema proposal](../bingo_schema.md).
