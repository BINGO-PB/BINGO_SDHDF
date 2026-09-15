# Migrating from SDFITS / FITS

[Toomey et al. (2024)](https://arxiv.org/abs/2402.17973) motivate SDHDF as a
modern alternative to SDFITS and FITS for spectral-domain radio-astronomy
data: FITS is row-major table/header oriented with no native hierarchy, while
SDHDF maps naturally onto HDF5's tree of groups, datasets, and attributes.

This page collects practical notes for teams moving from SDFITS/FITS to SDHDF
using `bingo_sdhdf`.

## Conceptual mapping

| SDFITS / FITS concept          | SDHDF (this engine)                                      |
|--------------------------------|----------------------------------------------------------|
| Header keywords (`SIMPLE`, `BSCALE`, …) | `(description, unit, default)` triplet attributes per node |
| A table (`BINTABLE`)           | a compound-dtype dataset (`sdhdf_table`) with a field contract |
| A primary science image/array  | a `sdhdf_waterfall` dataset with `DIMENSION_LABELS` |
| Frequency axis / `CRVAL`-style WCS | a sibling `sdhdf_frequency` dataset wired as a dimension scale |
| FITS file = one observation    | an HDF5 file with `beam_{n}` / `band_{n}` hierarchy |
| Extensions (`EXTNAME`)         | groups with `SDHDF_CLASS` typing |

Two real-world observations drove early scoping:

- The canonical **v4.0 template** (`refs/sdhdf_template_v4.0.hdf`) is the
  format this engine targets.
- A legacy **v1.9 file** (`data/uwl_190830_222632.hdf`, a Parkes UWL/Medusa
  backend) uses a materially different convention — flat `FIELD`/
  `FIELD_UNIT` attributes, `config/` instead of `configuration/`, no
  `flags`/`weights`, `cal_data_on`/`cal_data_off` split, variable band names
  like `band_SB0`. The 423 MiB file itself is **not versioned** (it is
  git-ignored; see `data/README.md` for how to obtain it).

**Scope decision:** this engine targets `HEADER_DEFINITION_VERSION = 4.0`
only. Old-version files (like the v1.9 fixture) are kept as real-world
fixtures for a possible future migration/import tool, but v1.9 support is out
of scope for the domain/adapters layers.

## Migration workflow with this engine

1. **Inspect the target contract** — `factory.visualize_sdhdf()` or the tree
   renderer to see the exact group/dataset hierarchy you must produce.
2. **Define the mapping** — for each FITS header keyword, choose the SDHDF
   node and the triplet attribute it maps to; for each table, map columns to
   table fields.
3. **Build the file** — use `create_sdhdf` / `SdhdfBuilder` to instantiate
   the structure from the schema, then `set_rows` / `set_other_libraries` to
   fill metadata (see [Quickstart](quickstart.md)).
4. **Populate the science arrays** — read the FITS array (e.g. with
   `astropy.io.fits`), assign it to the `sdhdf_waterfall` node's `data`, and
   attach the matching `frequency` values.
5. **Validate** — `factory.validate_sdhdf(path, version="bingo-1.0")` and
   iterate until the report is clean.
6. **Record provenance** — `record_history` / `record_software_version` to
   log the FITS→SDHDF conversion as a processing step, so the provenance of
   the conversion itself is captured.

## If you are reading (not writing)

Point `read_sdhdf` at a v4.0 file and walk the content tree; large waterfalls
stay lazy until requested. The legacy `sdhdf_27` reader serves the same
purpose on Python 2.7 tooling.

## References

- Toomey, Tremblay, et al. (2024). *SDHDF: A new file format for
  spectral-domain radio astronomy data.* arXiv:2402.17973 — design rationale
  and the motivation vs. SDFITS/FITS.
- `refs/sdhdf_template_v4.0.hdf` — canonical empty-value v4.0 template this
  engine reproduces.
