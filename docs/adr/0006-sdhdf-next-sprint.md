# ADR-0006 — SDHDF NEXT SPRINT: compression, metadata, parallel write & acquisition backends

> **Note (2026-09).** The acquisition-backend section below describes work that
> now lives in the **UIRAPURU** repository (`src/uirapuru_telescope/`), which
> consumes this engine as a dependency. The storage-engine items (compression,
> metadata, parallel write) remain in this repository.

- **Status:** accepted — delivered and tested
- **Date:** 2026-09
- **Deciders:** BINGO collaboration software group
- **Relates to:** [todo.md § Features](../reference/requirements-traceability.md), [ADR-0001](0001-hexagonal-architecture.md), [ADR-0003](0003-json-schema-single-source-of-truth.md), [ADR-0005](0005-acquisition-system.md)

## Context

Two NEXT SPRINT blocks in the brief add storage-engine and acquisition
capabilities:

1. **SDHDF engine:** gzip/bitshuffle compression, best-effort parallel write,
   a chunked acquisition cycle that records a `metadata/history` line per
   write, and `primary_header` fields for file size and creation time.
2. **Acquisition System:** the controller needs two data-source modes
   (**BRAM** register polling — mirroring the PERALEX tutorial — or **SPEAD**
   packets) and two transports (**Unix sockets** on the same machine or
   **SPEAD/UDP** point-to-point), selected by configuration through
   dependency injection.

Constraints:

- The **JSON schema stays the single source of truth** (ADR-0003): new
  metadata fields must come from the schema, not from hardcoded lists.
- **Hexagonal architecture** (ADR-0001): the acquisition backends and the
  storage features must sit behind ports; the CLI/composition root selects
  them, and `domain/` never imports adapters.
- The **controller remains Python 2.7 compatible** (ADR-0005): any new
  acquire-side code must stay in the py2.7+py3 common subset.
- **Parallel write** depends on an MPI-enabled `h5py`; it must degrade
  gracefully where that build is unavailable.

## Decision

### Storage engine (`src/bingo_sdhdf/`)

- Add optional `compression` / `compression_opts` to `DatasetSchema` and
  `DatasetNode` (from the JSON schema). `SdhdfBuilder(compression=...)`
  applies the filter only to data-array classes (waterfall, frequency, flags,
  weights). gzip uses `compression_opts or 4`; bitshuffle requires
  `hdf5plugin`.
- `Hdf5Writer.write(..., parallel=False)` uses the **mpio** driver when
  `mpi4py` is importable, otherwise logs a warning and falls back to serial.
  `tools/build_parallel_h5py.sh` + `Makefile` target `env-mpi` build the conda
  env `bingo-sdhdf-mpi` (Python 3.12, `hdf5=*=*mpi*`, `openmpi`, `mpi4py`,
  `pip install --no-binary=h5py "h5py[mpi]"`, `hdf5plugin`).
- `primary_header` gains `FILE_CREATED` (UTC, `|S19`) and `FILE_SIZE`
  (int64). `FILE_CREATED` is stamped only if unset (preserved across
  rewrites); `FILE_SIZE` is refreshed on close by reopening the file.
- `SdhdfRecordSink` writes in **chunks**: every `flush_interval` frames the
  waterfall is persisted and a `metadata/history` row
  (`chunk N: X frames flushed`) is appended; the remaining frames are flushed
  on close.

### Acquisition backends (`uirapuru_acquire/` / `uirapuru_record/`)

- `uirapuru_acquire/application/factory.py::build_pipeline(cfg)` is the
  composition root: it returns `(controller, source, stream)` chosen by
  `cfg["simulate"]`, `cfg["mode"]` (`bram`|`spead`) and `cfg["transport"]`
  (`udp`|`unix`).
- **BRAM mode:** `BramFrameSource` polls `controller.read_bram_frame(nch)`
  (added to the duck-typed `SkarabController` port, `FakeSkarabController`
  and `CasperfpgaSkarabController`), packing each spectrum into a frame.
- **Unix transport:** `UnixStreamServer` (AF_UNIX datagram, retry-on-connect,
  cleans up on close) and `UnixStreamReceiver` (binds the socket path, unlinks
  on close). The CLI addresses the receiver by **socket path** instead of
  host:port.
- CLIs expose `--mode`, `--transport`, `--unix-socket` (acquire) and
  `--transport`, `--unix-socket`, `--flush-interval`, `--compression`
  (record); the orchestrator passes them through.

## Consequences

- **Positive:** compression is preserved across read-modify-write (the
  reader now captures `compression`/`compression_opts`), fixing the previous
  filter loss.
- **Positive:** chunked flushing bounds the in-memory waterfall and gives
  per-write provenance in `metadata/history`, closing the ADR-0005 open
  question about periodic flushing.
- **Positive:** DI lets CI/developers run every backend pairing
  (`simulate` × `bram`/`spead` × `udp`/`unix`) without hardware
  (`tests/acquire/test_factory.py`).
- **Positive:** the controller stays py2.7-safe (guarded by
  `tests/acquire/test_py27_syntax.py`); `casperfpga_adapter.py` uses no
  `__future__` annotations.
- **Negative:** parallel write is best-effort — real MPI performance needs
  the `env-mpi` conda environment and a multi-process writer that is not yet
  implemented (single-process mpio today).
- **Negative:** bitshuffle needs `hdf5plugin`; without it the builder warns
  and compression is skipped.

## Alternatives considered

- **Compression only in the writer:** rejected — the reader must preserve the
  filter for read-modify-write and validation.
- **Parallelism via a dedicated CLI subcommand only:** rejected — a `Makefile`
  + script provision the MPI h5py environment so `make env-mpi && make test`
  is the documented path.
- **Transport as a library (ZMQ):** deferred; Unix sockets + UDP cover the
  same-machine and point-to-point cases behind the same `StreamServer` port.

## Open questions

1. Real SPEAD parser (spead2) and item map for the Uirapuru FPG.
2. Multi-process parallel writer for large waterfall volumes.
3. conda py2.7 environment provisioning with `casperfpga` pinned.
