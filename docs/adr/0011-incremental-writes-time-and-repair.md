# ADR-0011 — Incremental writes, per-integration time and the repair endpoint

- **Status:** accepted
- **Date:** 2026-10-11
- **Deciders:** BINGO collaboration software group
- **Relates to:** [ADR-0003](0003-json-schema-single-source-of-truth.md) (schema
  as source of truth), [ADR-0009](0009-bingo-v1-schema-review.md) (BINGO
  extensions), [BINGO schema](../bingo_schema.md),
  [tools/generate_v4_schema.py](../../tools/generate_v4_schema.py),
  [tools/generate_bingo_schema.py](../../tools/generate_bingo_schema.py)

## Context

Three findings from the 2026-10 code review, all about the *file* the acquisition
produces:

1. **Nothing is written incrementally.** `Hdf5Writer` opens the file with
   `h5py.File(path, "w")`, and `record_history` was documented as
   "read-modify-write": it read the whole document (`lazy=False`, i.e. the whole
   waterfall) and wrote it all back to add one row. The recorder flushes every
   `--flush-interval` frames, so a session's I/O grew with the square of its
   length: measured on a 69.6 MB file (4197 integrations), one flush cost
   **659 ms** while appending the same data cost **1.0 ms** — ~670×, and worse as
   the session advances. For a 24 h session (~86k integrations, ~1.4 GB) a flush
   would take seconds and the total I/O hundreds of GB.
2. **The spectra carry no time.** `SDHDF v4.0` labels data dimension 0 `time`
   and ships a `frequency` dimension scale, but **no equivalent time scale**:
   nothing maps an integration index to a UTC instant. Worse, the recorder
   already receives the frame timestamps (`acc_n`, `timestamp`) and discarded
   them (`for index, (_acc, _ts, spectrum) in enumerate(self._frames)`), and the
   frequency axis it wrote was fabricated (`np.linspace(980.0, 1260.0)`).
3. **An interrupted session is indistinguishable from a finished one.** The
   file's only end-of-session marker was `UTC_END` (a BINGO extension), which
   the recorder *never filled* — so a completed session and a killed one both
   read `UTC_END = None`. There was no status field, no repair path, and the
   engine has no CLI of its own.

The reference template settles the first point: it declares the waterfall
arrays with **`maxshape=(None, None, None, None)` and `chunks=(1, 2, 1024, 1)`**
— one integration per chunk, i.e. SDHDF v4.0 is *built* for incremental writes,
and the engine was writing contiguous datasets and losing that.

## Decision

### 1. The layout is part of the schema

`generate_v4_schema.py` now emits each dataset's `dtype` and — for chunked
datasets — its `layout` (`maxshape`/`chunks`), read from the reference template;
contiguous datasets record no layout, because their `maxshape` is just their
current shape (an artefact of the template, not a contract).

`generate_bingo_schema.py` overrides the layout where a *session* grows a
dataset: `history`, `software_versions` (1 row/chunk), `frequency`
(`[None, None]`, chunks `[1, 1500]`), `observation_parameters` (256 rows/chunk)
and the new `time` axis. `DatasetSchema`/`DatasetNode` carry it, the writer
passes it to `create_dataset`, and the **reader** reads it back — without that,
every read-modify-write froze the file's layout again (which is how real files
ended up contiguous).

### 2. A new port for growing a file in place

`StorageAppenderPort` (`append_waterfall`, `append_table_rows`,
`set_table_field`) with the h5py adapter `Hdf5Appender`, plus the use cases
`append_integrations` / `append_history` / `append_software_version`
(`application/append.py`) and the factory shortcuts. Appending resizes the
dataspace along axis 0 and writes only the new block.

Three rules keep the file honest while it grows:

- the **time axis grows with the waterfall** (the two sizes are validated
  against each other: a waterfall that outruns its axis is refused, not
  mislabelled);
- `NUMBER_OF_INTEGRATIONS` in the band's parameters table is **updated** on every
  append, so the file never declares a count it does not hold;
- a file written before the layout existed (contiguous, fixed shape) **cannot**
  be appended to; the adapter raises `AppendNotSupportedError`, and
  `factory.record_history` falls back to the old read-modify-write with a
  `UserWarning` naming the migration (`repair --rebuild-layout`).

### 3. The per-integration time axis: seconds since `UTC_START`

BINGO adds a `time` dataset next to `frequency` in `astronomy_data` and
`calibrator_data`: `sdhdf_class = "sdhdf_timestamp"`, `float64`, unit `s`,
dimension labels `["time"]`, attributes `DATA_TYPE`/`TIME`/
`TIME_SYSTEM = UTC`/`EPOCH = "UTC_START"`/`UNIT`. It is made a dimension scale
and **attached to the waterfall's `time` dimension**, exactly like `frequency`
— a reader gets the time of each integration without a lookup table, and the
absolute instant is `primary_header.UTC_START + time`.

**Revision (2026-10-23) — seconds, not MJD days.** The axis was first written
as MJD (`float64`, unit `d`). The acquisition cadence is *sub-second*, and a
`float64` MJD around 6e4 days already has a resolution of ~1 µs, before the
UNIX→MJD conversion adds its own rounding: adjacent integrations could land on
the same representable value and the axis stopped being strictly monotonic.
Storing **seconds since `UTC_START`** keeps ~1e-11 s resolution across a
day-long session (the magnitude is the session length, not 1.8e9 s or 5e9 s)
and `EPOCH = "UTC_START"` keeps the axis self-describing. Only the seconds
scale is interpreted: a dataset still marked `UNIT = "d"` is a pre-revision
MJD axis and is not reinterpreted silently.

The BINGO schema already had a per-integration slot (`observation_parameters`,
one row per integration, with a `UTC` field) that nobody filled. The scale is the
*axis*; the table remains the place for per-integration metadata, and the two
are now consistent by construction (both are resizable). Filling
`observation_parameters` is left to the recorder.

### 4. `OBSERVATION_STATUS` makes "open" a fact

`metadata/primary_header` gains `OBSERVATION_STATUS` (`|S8`, default `open`,
values `open`/`closed`/`aborted`). It is stamped `open` when the file is created
and must be moved to `closed`/`aborted` at the end of the session — including by
the repair path. A file that says `open` is a file whose acquisition did not
finish, which is precisely what a reader (and the operator) needed to know.

### 5. Repair is a first-class, visible operation

`application/repair.py` provides:

- `inspect_sdhdf(path)` — read-only diagnosis: openable? status, `UTC_START`/
  `UTC_END`, integrations vs the declared count, time-axis agreement, history
  rows, appendable layout, and a list of human-readable findings. Safe to run on
  a file being triaged;
- `repair_sdhdf(...)` — stamps the verdict (`closed`/`aborted`), fills `UTC_END`
  (from the last integration's time offset resolved against `UTC_START`, else
  from the clock), appends a `sdhdf repair` history row (with the findings as
  arguments), and — with `rebuild_layout` — rewrites the file with the schema's
  resizable layout. `dry_run` reports without writing; **nothing is ever
  discarded**.

The operator entry point is `bingo-sdhdf-files repair <file>` with `--check`
(exit 1 when something is wrong), `--dry-run`, `--status closed|aborted`,
`--utc-end` and `--rebuild-layout`. The catalog side (re-closing the run,
re-hashing the product) stays where it already exists — the telescope catalog's
`run close --re-register` / `verify`.

## Consequences

- **A chunked acquisition is now linear.** One flush costs what it adds
  (measured: 1.0 ms per integration, 10.1 ms for 100) instead of the whole file
  (659 ms at 69.6 MB). The `sdhdf_waterfall` datasets keep the template's own
  layout, so the gain does not need a format change.
- **Files become readable as time series**: `data` dim 0 has an attached MJD
  scale, so "which UTC is integration i" is answered by the file itself.
- **Repair is explicit and auditable**, never silent: status + history row +
  findings list. A repaired file can be told apart from a clean one forever.
- **Legacy files are not broken, they are diagnosed**: they report "contiguous
  (not appendable)" and one `repair --rebuild-layout` fixes them permanently;
  until then `record_history` rewrites them with a warning.
- **The recorder must adopt this** (next step, UIRAPURU repo): write the MJD
  axis, use `append_integrations` per flush instead of read-modify-write, and
  stamp `OBSERVATION_STATUS`/`UTC_END` at close. Until then the engine is
  capable and the files are correct-but-unfinished (`status = open`), which is
  exactly what `repair` reports.
- **A lazy read keeps the file open** (`LazyDataset` holds the h5py handle): a
  process that appends must not keep a lazily-read document of the same file
  alive, or the append fails with "file is already open for read-only". The
  recorder reads on demand; this is documented here because it cost a test.
- **Two things are deliberately left open**: truncating a partially flushed
  integration (reported, not acted on) and filling `observation_parameters` per
  integration (the slot exists and is resizable).

## Verification

`tests/integration/test_incremental_append.py` (13 tests: growth in place, time
axis in step, declared count, history without touching the waterfall, contiguous
refusal + warned fallback, layout preserved across read-modify-write) and
`tests/unit/test_repair.py` + `tests/operations/test_cli_repair.py` (18 tests:
inspect read-only, missing/not-HDF5 files, status/`UTC_END` stamping, the history
row, `dry-run`, unknown status, layout rebuild that is really appendable
afterwards). Engine suite: 95% coverage, mypy strict clean, ruff clean.
