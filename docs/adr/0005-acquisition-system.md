# ADR-0005 — Acquisition System (Uirapuru)

> **Relocated (2026-09).** The acquisition applications described here
> (`uirapuru_acquire`, `uirapuru_record`, `uirapuru_orchestrator` and the
> control plane `uirapuru_control`) now live in the **UIRAPURU** repository
> (`src/uirapuru_telescope/`), which consumes this engine as a dependency.
> This ADR is kept as the record of the original decision; paths in the
> "Decision" section refer to the previous in-repo layout.

- **Status:** accepted — initial testable skeleton delivered
- **Date:** 2026-08
- **Deciders:** BINGO collaboration software group
- **Relates to:** [todo.md § Acquisition System](../reference/requirements-traceability.md), [ADR-0001](0001-hexagonal-architecture.md), [ADR-0004](0004-database-access-layer.md)

## Context

The Uirapuru telescope needs an **acquisition system**: control a SKARAB board
(CASPER), receive the data stream (SPEAD over UDP) and persist it to SDHDF.
The controller-side toolchain is **Python 2.7 in a conda environment**
(`casperfpga`, the CASPER flow), while the recording side runs **Python ≥ 3.12**
on the same machine (where `bingo_sdhdf`/`bingo_operations` live). The
controller and the recorder are separate processes coordinated by an
orchestrator.

Constraints:

1. **Python 2.7 / 3.12 split.** The SKARAB controller must run in the py2.7
   conda env; the recorder uses the modern stack. They share only a tiny,
   version-agnostic wire format over UDP.
2. **Hardware decoupling.** SKARAB/SPEAD behavior cannot be exercised in CI or
   on developer machines, so the controller's hardware interactions sit behind
   duck-typed ports with simulated adapters.
3. **Reuse.** The recorder must produce SDHDF files with `bingo_sdhdf` and
   register observations/products in the `bingo_operations` catalog, so the
   Acquisition System plugs into the existing pipeline.

## Decision

Adopt **three decoupled top-level applications** in the workspace:

- **`uirapuru_acquire/`** — acquisition controller (py2.7+py3 common subset):
  - `ports.py` — duck-typed interfaces (`SkarabController`, `FrameSource`,
    `StreamServer`); no `typing.Protocol` (py2.7).
  - `adapters/` — real `casperfpga` SKARAB controller (lazy import),
    simulated SKARAB (`--simulate`), socket SPEAD receiver, and a UDP stream
    server with a large send buffer.
  - `config.py` (TOML-subset parser), `logger.py` (stdout +
    `/var/log/uirapuru/`), `daemon.py` (`--daemon`), `ansi.py` (colored
    status/properties).
  - `uirapuru_acquire.py` — CLI entrypoint.
- **`uirapuru_record/`** — recording client (Python ≥ 3.12):
  - `ports/` (receiver, SDHDF sink) + `adapters/` (UDP receiver with a large
    receive buffer, `SdhdfRecordSink`).
  - The sink writes the waterfall through `bingo_sdhdf` and registers the
    observation/product through `bingo_operations` on close.
  - `uirapuru_record.py` — CLI entrypoint.
- **`uirapuru_orchestrator/`** — starts the recorder then the controller as
  subprocesses and stops them in the right order (controller first, recorder
  finalizes the file). `uirapuru_orchestrator.py` — CLI entrypoint.

**Wire format:** a fixed header (`URPU`, accumulation number, timestamp,
channel count) plus `float32` spectra — a stand-in for SPEAD items. The real
SPEAD parser is an adapter swap on the receiver; the protocol lives in
`uirapuru_acquire/frame.py` (mirrored in `uirapuru_record/frame.py`).

## Consequences

- **Positive:** the whole pipeline is testable without hardware
  (`--simulate` + localhost UDP + SQLite): `tests/acquire`, `tests/record`,
  `tests/orchestrator` cover config, codec, fake SKARAB, the SDHDF sink, and
  an end-to-end orchestrator run producing a valid SDHDF and catalog entry.
- **Positive:** the controller code stays py2.7+py3 compatible (guarded by
  `tests/acquire/test_py27_syntax.py`), and `casperfpga` is only imported on
  the SKARAB machine.
- **Positive:** the recorder reuses the existing SDHDF/catalog stack instead
  of forking it.
- **Negative:** UDP is lossy by design; a full-quality pipeline may later
  need a reliable transport (e.g. ZMQ) or flow control.
- **Negative:** the recorder currently materializes the SDHDF on close (in
  memory); periodic flushing is a future refinement for long acquisitions.

## Alternatives considered

- **Single monolithic process (controller + recorder):** rejected — the py2.7
  and py3.12 runtimes cannot share a process.
- **ZMQ transport:** viable; UDP was chosen first for simplicity and lower
  latency on the acquisition machine. ZMQ can replace
  `UdpStreamServer`/`UdpStreamReceiver` behind the same ports.
- **Recording inside `bingo_operations`:** rejected — the Acquisition System
  stays decoupled; it only calls the existing catalog through the public API.

## Open questions

1. Real SPEAD parser (spead2) and item map for the Uirapuru FPG.
2. ~~Periodic SDHDF flushing / chunked writes for long acquisitions.~~ →
   **Resolved in [ADR-0006](0006-sdhdf-next-sprint.md):** the sink now flushes
   every `flush_interval` frames and records a `metadata/history` row per
   write; BRAM/SPEAD data sources and Unix-socket/UDP transports are selectable
   by DI.
3. conda py2.7 environment provisioning with `casperfpga` pinned.
4. Daemon supervision (systemd vs `--daemon` fork) on the acquisition machine.
