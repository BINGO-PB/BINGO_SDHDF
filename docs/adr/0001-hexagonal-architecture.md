# ADR-0001 — Hexagonal (ports & adapters) architecture

- **Status:** accepted
- **Date:** 2026-08
- **Deciders:** BINGO collaboration software group

## Context

The SDHDF v4.0 engine must serve two coexisting product lines: a modern
Python ≥ 3.11 implementation (`sdhdf_3x`) and a frozen Python 2.7-compatible
legacy line (`sdhdf_27`). Both must interoperate at the file-format level.
The codebase must also remain testable in isolation and allow the storage
backend (h5py today, something else tomorrow) and the schema source (JSON
files today, a registry later) to be swapped without touching the use cases.

A naive layered design that imports concrete adapters directly from the
application layer would couple every use case to the h5py backend, making the
legacy backend impossible to swap in and forcing I/O concerns into domain
logic.

## Decision

Adopt a **hexagonal (ports & adapters)** layout:

- `domain/` — pure models: the Pydantic schema meta-model (immutable
  contract) and the content tree dataclasses (mutable observation state,
  lazy payloads). Never imports `adapters/`.
- `ports/` — abstract interfaces as `typing.Protocol`:
  `SchemaRepositoryPort`, `StorageReaderPort`, `StorageWriterPort`,
  `HistoryRecorderPort`.
- `application/` — use cases (`create_sdhdf`, `read_sdhdf`, `write_sdhdf`,
  `validate_sdhdf`, `visualize_sdhdf`, `record_history`, …). Depends only on
  `ports/`, never on a concrete adapter.
- `adapters/` — concrete backends (`json_schema`, `hdf5_h5py`, `netcdf4`)
  that implement the ports.
- `factory.py` — the composition root that wires the default adapters to the
  use cases.

## Consequences

- **Positive:** use cases are testable with mocked/fake ports (see
  `tests/unit/test_ports.py`); the storage backend and schema source are
  swappable; the legacy `sdhdf_27` backend can be kept completely outside
  `src/` while still interoperating at the file level.
- **Positive:** I/O-boundary `Any`/numpy types are contained at adapter and
  domain-payload boundaries rather than leaking through the use cases.
- **Negative:** an extra layer of indirection; new backends must implement
  the port contracts.

## Alternatives considered

- **Direct adapter imports from application:** rejected — couples use cases
  to h5py and blocks the legacy swap.
- **A single monolithic I/O module:** rejected — cannot host two product
  lines cleanly and is harder to test.
