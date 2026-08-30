# Quickstart

`bingo_sdhdf` is a schema-driven SDHDF v4.0 engine. This page walks through
the main operations. Every snippet assumes:

```python
from bingo_sdhdf import factory
```

## Create an (empty) BINGO file

```python
factory.create_sdhdf("obs.hdf")                       # default: BINGO variant
factory.create_sdhdf("obs.hdf", beams=28, bands=2)    # 28 feed horns, 2 sub-bands
```

This writes an empty file whose structure comes entirely from the schema
(`bingo-1.0` by default): repeatable `beam_{n}`/`band_{n}` groups are
instantiated, table rows carry the schema defaults, and data arrays get the
shapes derived from `band_parameters` (e.g. `1 × 2 × 1500 × 1`).

## Fill metadata through the builder

```python
from bingo_sdhdf.factory import default_schema_repository, default_writer
from bingo_sdhdf.application.create import SdhdfBuilder

builder = SdhdfBuilder(default_schema_repository(), "bingo-1.0", beams=28, bands=2)
builder.fill_defaults()
builder.set_row("metadata/primary_header", {"PROJECT_ID": "BINGO-1", "TELESCOPE": "BINGO"})
builder.set_row("configuration/controller_configuration", {"IP": "10.0.0.7"})
builder.set_other_libraries(python=["numpy", "astropy"], c=["hdf5"])
builder.write("obs.hdf", writer=default_writer())
```

`set_row` merges into existing rows; unknown fields raise `ValueError`.

## Read a file

```python
doc = factory.read_sdhdf("obs.hdf", lazy=True)   # lazy: payloads loaded on demand
print(doc.version)                               # "4.0"
node = doc.find("metadata/primary_header")
print(node.data["PROJECT_ID"])                   # b'BINGO-1'
```

With `lazy=False`, dataset payloads are read eagerly as numpy arrays. With
`lazy=True` they stay as `LazyDataset` handles until `.load()` is called —
important for large waterfalls.

## Validate against the schema

```python
report = factory.validate_sdhdf("obs.hdf", version="bingo-1.0")
report.ok                                  # True if no errors
for issue in report.errors:                # ValidationIssue(level, path, message)
    print(issue.path, issue.message)
```

Validation checks missing/unexpected groups and datasets, `SDHDF_CLASS`
mismatches, table fields, and enum values (e.g. backend `MODEL`). The literal
`"None"` marker is treated as "not defined", not a violation.

## Inspect the structure

```python
print(factory.visualize_sdhdf("obs.hdf"))
```

renders the tree (metadata only — payloads are never loaded):

```
/  [sdhdf_file]
  configuration  [sdhdf_configuration]
    instrument_configuration  [sdhdf_table, fields=...]
  beam_0  [sdhdf_beam]
    band_0  [sdhdf_band]
      astronomy_data  [sdhdf_data]
        data  [sdhdf_waterfall, float32, shape=(1, 2, 1500, 1)]
```

## Record provenance

```python
factory.record_history(
    "obs.hdf",
    process="bingo_acquire",
    description="Recorded science data",
    host="bingo-acq",
)
factory.record_software_version("obs.hdf", process="bingo_acquire",
                                software="bingo-sdhdf", version="0.1.0")

for entry in factory.query_history("obs.hdf"):
    print(entry.process, entry.date, entry.host)
```

## Export to netCDF4

```python
factory.export_netcdf("obs.hdf")          # writes obs.nc next to the source
```

(Requires the optional `netcdf` extra: `pip install "bingo-sdhdf[netcdf]"`.)
Tables become netCDF4 groups with one variable per column over a `row`
dimension; data arrays become variables.

## The legacy line

The frozen Python 2.7-compatible reader/writer (`sdhdf_27`) reads and writes
the same files:

```python
import sdhdf_27

tree = sdhdf_27.read_sdhdf("obs.hdf")     # plain dict tree
sdhdf_27.write_sdhdf(tree, "copy.hdf")
```

See [Legacy line](legacy-line.md) for its scope.
