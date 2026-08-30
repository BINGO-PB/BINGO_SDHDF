# Legacy line (`sdhdf_27`)

The **frozen, Python 2.7-compatible** line of the engine lives at the
repository root in `sdhdf_27/` (outside `src/`, so it is excluded from the
modern toolchain: mypy, the module-header hook, and ruff's lint/format).

See [ADR-0002](../adr/0002-dual-product-line-sdhdf-27.md) for the rationale.

## Scope (frozen)

- `read_sdhdf(path)` → a **plain dict tree** of an SDHDF file:
  version, groups, datasets, rows, and data arrays (with dimension labels).
- `write_sdhdf(tree, path)` → writes it back, reproducing the shared
  conventions: `(description, unit, default)` triplet attributes,
  compound-dtype tables, and object-dtype `DIMENSION_LABELS`.
- **Explicitly out of scope:** dimension scales (`make_scale` /
  `attach_scale`), per-field attribute contracts, new features. The legacy
  line receives only critical fixes and, occasionally, JSON-schema updates to
  stay interoperable.

It is written in the **Python 2.7 ∩ 3.x subset**: no type annotations, no
f-strings, no dataclasses. A lint test (`tests/legacy/test_sdhdf_27_compat.py`)
guards against Python-3-only syntax creeping in.

## Usage

```python
import sdhdf_27

tree = sdhdf_27.read_sdhdf("obs.hdf")     # dict tree
tree["root"]["groups"]["metadata"]...     # inspect
sdhdf_27.write_sdhdf(tree, "copy.hdf")
```

On a Python 2.7 environment, install with the bundled classic `setup.py`
(`python_requires=">=2.7"`, `h5py>=2.7`).

## Interoperability

Both lines share the same JSON schema documents, so files interoperate at the
format level even though the code does not share. `tests/legacy/` verify:

- a file created by the modern line (`create_sdhdf`) is read correctly by
  `sdhdf_27`;
- a file written by `sdhdf_27` is read back by the modern line and
  **validates against `bingo-1.0`** with zero errors/warnings.

## Python 2.7 runtime verification

The development environment has no Python 2.7 interpreter, so the legacy line
is exercised under Python 3. Real py2.7 runtime verification is deferred to
the CI phase (a py2.7 container/tox job isolated from the main matrix) — see
[the implementation plan](../reference/implementation-plan.md).
