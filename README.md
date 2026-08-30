# BINGO_SDHDF

Schema-driven engine to read, write, validate, and inspect files compliant
with **SDHDF v4.0** (Spectral-Domain Hierarchical Data Format), built for the
BINGO radio telescope collaboration.

The SDHDF group/dataset/attribute hierarchy is described in JSON schema
documents (`schemas/`), validated at runtime with [Pydantic](https://docs.pydantic.dev/),
so the structure can be inspected, customized (via an overlay schema), and
kept in sync with the reference template without touching engine code.

## Status

Early development. See
[.promps/implementation_plan.md](.promps/implementation_plan.md) for the full
phased roadmap and architecture rationale.

## Project layout

```
src/bingo_sdhdf/   # library source (hexagonal architecture)
schemas/           # JSON structural schema(s) for SDHDF v4.0
tests/             # unit / integration / performance tests
ref/               # reference paper + canonical v4.0 template file
docs/              # user & API documentation
```

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
pytest
```

## License

BSD-3-Clause — see [LICENSE](LICENSE).
