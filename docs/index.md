# BINGO_SDHDF

**Schema-driven engine to read, write, validate, and inspect SDHDF v4.0
files** (Spectral-Domain Hierarchical Data Format) for the BINGO radio
telescope collaboration.

The SDHDF group/dataset/attribute hierarchy is described in JSON schema
documents under [`schemas/`](user-guide/schema-customization.md), validated
at runtime with
[Pydantic](https://docs.pydantic.dev/), so the structure can be inspected,
customized (via an overlay schema), and kept in sync with the reference
template without touching engine code.

## Quick links

- [Quickstart](user-guide/quickstart.md) — create, read, validate, inspect,
  and export an SDHDF file in a few lines.
- [Schema customization](user-guide/schema-customization.md) — how the BINGO
  variant is derived from the v4.0 base.
- [Legacy line `sdhdf_27`](user-guide/legacy-line.md) — the frozen Python
  2.7-compatible reader/writer.
- [Database access (proposal)](user-guide/database-access.md) — the planned
  PostgreSQL / sqlmodel persistence layer (DB ACCESS).
- [Uirapuru control (control plane)](user-guide/control-quickstart.md) — the
  scheduler/monitor/launcher for SKARAB observations
  ([ADR-0007](adr/0007-skarab-control.md)).
- [API reference](api/reference.md) — the public `bingo_sdhdf` surface.
- [Architecture decisions](adr/0001-hexagonal-architecture.md) — why the
  code is laid out the way it is.
- [Requirements traceability](reference/requirements-traceability.md) — every
  item of the project brief mapped to docs, code, and tests.
- [Glossary](reference/glossary.md) — SDHDF/BINGO terms and acronyms.
- [Implementation plan](reference/implementation-plan.md) — the phased
  roadmap.
- [Collaboration guide (AGENTS)](reference/agents.md) — the enforced design
  and quality standards.
- [Changelog](reference/changelog.md) and
  [License](reference/license.md).

## Design at a glance

```mermaid
flowchart LR
    subgraph app[application / use cases]
        C[create_sdhdf] & R[read_sdhdf] & V[validate_sdhdf] & H[record_history]
    end
    subgraph ports[ports / interfaces]
        P1[SchemaRepositoryPort] & P2[StorageReaderPort] & P3[StorageWriterPort] & P4[HistoryRecorderPort]
    end
    subgraph domain[domain models]
        D1[schema meta-model] & D2[content tree]
    end
    subgraph adapters[adapters]
        A1[json_schema] & A2[hdf5_h5py] & A3[netcdf4] & A4[sdhdf_27 legacy]
    end
    app --> ports
    ports --> adapters
    domain --> app
    A1 -. loads .-> D1
    D2 -. built by .-> app
```

- **`domain/`** never imports from `adapters/`.
- **`application/`** (use cases) depends only on `ports/`
  (`typing.Protocol` interfaces), never on a concrete adapter.
- **`factory.py`** is the composition root that wires the default h5py
  backend, JSON schema repository, and use cases together.

See [ADR-0001](adr/0001-hexagonal-architecture.md) for the rationale and
[AGENTS.md](reference/agents.md) for the enforced design & quality standards.

## Project layout

```
src/bingo_sdhdf/   # library source (hexagonal architecture)
schemas/           # JSON structural schema(s) for SDHDF v4.0 (+ BINGO variant)
tests/             # unit / integration / performance / legacy tests
refs/              # reference paper + canonical v4.0 template file
tools/             # schema generators + module-header checker
sdhdf_27/          # frozen Python 2.7-compatible legacy line
docs/              # this documentation site
```

## Status

Early development, pre-alpha. See
[the implementation plan](reference/implementation-plan.md) for the
phased roadmap. Phases 0–7 are delivered (schema, I/O, create, validate,
visualize, history, netCDF export, legacy line, test-suite completion).

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,docs]"
pre-commit install
pytest
```

To build and preview these docs locally:

```bash
mkdocs serve
```

## License

BSD-3-Clause — see [LICENSE](reference/license.md).
