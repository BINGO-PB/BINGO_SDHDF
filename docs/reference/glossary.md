# Glossary

Quick-reference for the terms, acronyms, and concepts used across this
documentation site and the `bingo_sdhdf` codebase.

## SDHDF & astronomy

| Term | Meaning |
|------|---------|
| **SDHDF** | *Spectral-Domain Hierarchical Data Format* — an HDF5-based file format for spectral-domain radio astronomy data (Toomey et al. 2024). See `refs/2402.17973v1.pdf`. |
| **SDFITS / FITS** | *Simple Data FITS* / *Flexible Image Transport System* — older astronomy data formats that SDHDF improves on. See [Migrating from SDFITS](../user-guide/migration-from-sdfits.md). |
| **Header definition version** | Version of the SDHDF structural contract. This project targets **4.0** only. Older files (e.g. v1.9 from the Parkes UWL backend) are out of scope. |
| **Beam** | One spatial feed/pencil beam. BINGO has **28 feed horns → `beam_0` … `beam_27`**. |
| **Band** | Frequency sub-band produced by the correlator. BINGO runs **1 band by default** (`band_0`) in the 980–1260 MHz range; more bands are valid when other receivers/backends are attached. |
| **Waterfall** | The main science data array (`data`) — a time × frequency (× polarisation × bin) matrix. |
| **Flags / Weights** | Per-sample quality flag and weighting datasets associated with a waterfall. |
| **Frequency dataset** | The frequency axis (dimension scale) the waterfall data is labelled against. |
| **Dimension scale / `DIMENSION_LABELS`** | HDF5 mechanism linking data arrays to named axes (e.g. the `frequency` scale). |
| **ALT / AZ** | *Altitude* and *Azimuth* — telescope pointing coordinates (required on the beam in the DB ACCESS proposal). |
| **UTC_START / UTC_END** | Observation start/end timestamps (UTC). `UTC_END` is auto-populated on file close (proposal). |
| **SDHDF_CLASS** | Attribute tagging each group/dataset with its SDHDF node type (e.g. `sdhdf_beam`, `sdhdf_waterfall`). |

## BINGO project

| Term | Meaning |
|------|---------|
| **BINGO** | *Baryon Acoustic Oscillations from Integrated Neutral Gas Observations* — the radio telescope collaboration this engine is built for. |
| **BINGO schema (`bingo-1.0`)** | The project-specific SDHDF variant (`schemas/bingo_sdhdf_v1.0.json`), derived from the v4.0 base, not forked. |
| **Observations_Settings** | Proposed folder layout: one subfolder per named observation, holding the `BITSTREAM` and `DIAGRAM_FILE` sources the app hashes. |
| **BITSTREAM / DIAGRAM_FILE** | Backend firmware bitstream and receiver diagram files, referenced by name in `configuration` and **hashed** (SHA-256) by the app. |

## Architecture & code

| Term | Meaning |
|------|---------|
| **Hexagonal (ports & adapters)** | Layering that keeps `domain/` pure and makes `application/` depend only on `ports/` interfaces, never concrete adapters. See [ADR-0001](../adr/0001-hexagonal-architecture.md). |
| **Port** | Abstract interface (`typing.Protocol`) — e.g. `StorageReaderPort`, `StorageWriterPort`, `SchemaRepositoryPort`, `HistoryRecorderPort`. |
| **Adapter** | Concrete backend implementing a port — e.g. `hdf5_h5py`, `json_schema`, `netcdf4`, (proposed) `postgres`. |
| **Use case** | A function in `application/` (`read_sdhdf`, `validate_sdhdf`, `record_history`, …) that depends only on ports. |
| **Composition root** | `factory.py` — the single place that wires default adapters to use cases. |
| **Schema registry** | Repository of available schema versions keyed by name (`"4.0"`, `"bingo-1.0"`). |
| **Schema overlay / variant** | Customization mechanism: a derived schema (BINGO variant) instead of editing the base contract. |
| **LazyDataset** | A handle returned instead of loading a large dataset eagerly; call `.load()` to materialize. |
| **Content tree** | The domain representation of a parsed file: `SdhdfDocument` → `GroupNode` / `DatasetNode`. |
| **`sdhdf_3x`** | Modern product line (Python ≥ 3.11), actively developed. |
| **`sdhdf_27`** | Frozen legacy product line (Python 2.7 + 3.x compatible). See [ADR-0002](../adr/0002-dual-product-line-sdhdf-27.md). |
| **Provenance / history** | `metadata/history` and `metadata/software_versions` tables recording what processed a file, when, and on which host. |
| **ADR** | *Architecture Decision Record* — a short document capturing a design decision and its rationale. |

## Tooling & format

| Term | Meaning |
|------|---------|
| **HDF5 / h5py** | The storage container format and the Python library used by the primary adapter. |
| **netCDF4** | Optional export format (via the dedicated `NetcdfExporter` adapter). |
| **Pydantic** | Validation library used for the schema meta-model and content-tree types (`frozen=True` for contracts). |
| **sqlmodel** | Proposed ORM (SQLAlchemy-based) for the PostgreSQL persistence layer (DB ACCESS proposal). |
| **mypy / ruff / pytest** | Type checker, linter/formatter, and test runner enforcing the quality gates in [AGENTS.md](agents.md). |

## See also

- [Requirements traceability](requirements-traceability.md) — where each
  requirement lives.
- [BINGO schema (proposal)](../bingo_schema.md) — the BINGO variant contract.
