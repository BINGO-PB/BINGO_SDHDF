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

# Bingo Sdhdf Files — `bingo_sdhdf_files`

Companion services over the standalone engine (DB ACCESS, Phase 11; renamed
from `bingo_operations` in S5): catalog database + file init/close tooling.
See the [database access guide](../user-guide/database-access.md) and
[ADR-0004](../adr/0004-database-access-layer.md).

## Composition root — `bingo_sdhdf_files.factory`

Wires the SDHDF file creator, the environment secret store and the
sqlmodel-backed registry.

::: bingo_sdhdf_files.factory

## Ports (interfaces)

::: bingo_sdhdf_files.ports.registry
::: bingo_sdhdf_files.ports.sdhdf
::: bingo_sdhdf_files.ports.identity

## Application use cases

::: bingo_sdhdf_files.application.run
::: bingo_sdhdf_files.application.hashing

## Adapters

::: bingo_sdhdf_files.adapters.postgres.models
::: bingo_sdhdf_files.adapters.postgres.repository
::: bingo_sdhdf_files.adapters.sdhdf
::: bingo_sdhdf_files.adapters.env
::: bingo_sdhdf_files.adapters.identity

## Settings

::: bingo_sdhdf_files.settings

---

# Bingo Sdhdf Catalog — `bingo_sdhdf_catalog`

Web GUI + JSON API over the catalog (FastAPI + Jinja2; see
[ADR-0008](../adr/0008-catalog-gui-stack.md)). A hexagonal adapter: it only
uses the `bingo_sdhdf_files` ports, never SQL directly.

## Settings — `bingo_sdhdf_catalog.config`

::: bingo_sdhdf_catalog.config

## Application factory — `bingo_sdhdf_catalog.app`

::: bingo_sdhdf_catalog.app

## HTTP layer

::: bingo_sdhdf_catalog.deps
::: bingo_sdhdf_catalog.auth
::: bingo_sdhdf_catalog.api
::: bingo_sdhdf_catalog.pages
