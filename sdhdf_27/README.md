# sdhdf_27 — legacy SDHDF line (Python 2.7)

Minimal, **frozen-scope** SDHDF reader/writer compatible with Python 2.7, the
legacy line of **BINGO_SDHDF**.

- Reads and writes SDHDF v4.0 files, sharing the JSON schemas in
  `schemas/` with the modern `bingo_sdhdf` package — both lines stay
  interoperable at the file-format level.
- Written in a Python 2.7 + 3.x compatible subset: no type annotations, no
  f-strings, no dataclasses (verified by `tests/legacy/test_sdhdf_27_compat.py`).
- **Out of scope (frozen):** dimension scales (`make_scale`/`attach_scale`),
  per-field attribute contracts, lazy loading, new features, refactors beyond
  bug fixes.

## Install (Python 2.7)

```bash
pip install sdhdf_27/       # or: cd sdhdf_27 && python setup.py install
```

## Usage

```python
from sdhdf_27 import read_sdhdf, write_sdhdf

tree = read_sdhdf("obs.hdf")        # -> plain dict tree
write_sdhdf(tree, "obs_copy.hdf")   # write the tree back to HDF5
```

The dict tree keeps groups/datasets, `SDHDF_CLASS`, triplet attributes,
table rows and data arrays (see `sdhdf_27/reader.py` docstring).
