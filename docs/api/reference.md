# API reference

Auto-generated from docstrings via
[mkdocstrings](https://mkdocstrings.github.io/). The public surface is
grouped by layer of the hexagonal architecture.

## Composition root — `factory`

The single place that knows the h5py backend is the default for `sdhdf_3x`.
Everything else stays decoupled (ports/adapters).

::: bingo_sdhdf.factory

## Domain models

The immutable structural contract (Pydantic meta-model) and the mutable
content tree (dataclasses, lazy payloads).

::: bingo_sdhdf.domain.schema_model
::: bingo_sdhdf.domain.data_model

## Ports (interfaces)

`typing.Protocol` interfaces the application layer depends on.

::: bingo_sdhdf.ports.storage
::: bingo_sdhdf.ports.schema_repository
::: bingo_sdhdf.ports.history

## Application use cases

::: bingo_sdhdf.application.create
::: bingo_sdhdf.application.sdhdf
::: bingo_sdhdf.application.validate
::: bingo_sdhdf.application.visualize
::: bingo_sdhdf.application.history
::: bingo_sdhdf.application.libraries
::: bingo_sdhdf.application.rows

## Adapters

Concrete backends that implement the ports.

::: bingo_sdhdf.adapters.json_schema.repository
::: bingo_sdhdf.adapters.hdf5_h5py.reader
::: bingo_sdhdf.adapters.hdf5_h5py.writer
::: bingo_sdhdf.adapters.netcdf4.exporter

---

# BingoOperations — `bingo_operations`

The decoupled observation-management application (DB ACCESS, Phase 11). See
the [database access guide](../user-guide/database-access.md) and
[ADR-0004](../adr/0004-database-access-layer.md).

## Composition root — `bingo_operations.factory`

Wires the SDHDF file creator, the environment secret store and the
sqlmodel-backed registry.

::: bingo_operations.factory

## Ports (interfaces)

::: bingo_operations.ports.registry
::: bingo_operations.ports.sdhdf
::: bingo_operations.ports.identity

## Application use cases

::: bingo_operations.application.run
::: bingo_operations.application.hashing

## Adapters

::: bingo_operations.adapters.postgres.models
::: bingo_operations.adapters.postgres.repository
::: bingo_operations.adapters.sdhdf
::: bingo_operations.adapters.env
::: bingo_operations.adapters.identity

## Settings

::: bingo_operations.settings

---

# Uirapuru Control — `uirapuru_control`

The control plane of a SKARAB/Uirapuru observation (scheduler, telemetry,
metrics, launcher). See [ADR-0007](../adr/0007-skarab-control.md), the
[control quickstart](../user-guide/control-quickstart.md) and the
[field-validation runbook](../user-guide/field-validation.md).

## Composition root — `uirapuru_control.factory`

Wires the scheduler with real adapters (local/SSH launcher, AF_UNIX
telemetry, HTTP metrics, JSON state store, rotating logger) and exposes the
`ControlStack` used by the CLI and the E2E tests.

::: uirapuru_control.factory

## Application use cases

::: uirapuru_control.application.scheduler
::: uirapuru_control.application.metrics
::: uirapuru_control.application.launch

## Ports (interfaces)

::: uirapuru_control.ports.controller
::: uirapuru_control.ports.launcher
::: uirapuru_control.ports.telemetry
::: uirapuru_control.ports.metrics
::: uirapuru_control.ports.clock
::: uirapuru_control.ports.state

## Adapters

::: uirapuru_control.adapters.json_state
::: uirapuru_control.adapters.logger
::: uirapuru_control.adapters.daemon
::: uirapuru_control.adapters.unix_telemetry
