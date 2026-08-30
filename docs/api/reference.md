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
