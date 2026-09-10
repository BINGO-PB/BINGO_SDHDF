# bingo_sdhdf_catalog

Web application (FastAPI + Jinja2) over the [`bingo_sdhdf_files`](../bingo_sdhdf_files/README.md)
observation catalog:

- **browse** observations (filter by name/observer/status) and their products;
- **administer** catalog users (add, set/clear password);
- expose a small **JSON API** (`/api/v1/observations`, `/api/v1/health`).

The GUI is a hexagonal *adapter*: it talks to the catalog through
`bingo_sdhdf_files` ports (`ObservationRegistryPort`), so SQLite and
PostgreSQL behave identically. Authentication uses the catalog passwords
(`BINGO_SDHDF_FILES_DB_URL`, `users passwd`); the acquisition flow keeps using
the OS machine identity.

## Running

```bash
export BINGO_SDHDF_FILES_DB_URL=postgresql+psycopg://user:pass@db-host:5432/bingo
export BINGO_SDHDF_CATALOG_SECRET='<random-secret>'      # session signing key
export BINGO_SDHDF_CATALOG_ADMINS='operator,pi'          # users allowed to administer
bingo-sdhdf-catalog                                      # http://127.0.0.1:8000
```

See the [catalog GUI guide](../docs/user-guide/catalog-gui.md) for the full
runbook and [ADR-0008](../docs/adr/0008-catalog-gui-stack.md) for the stack
decision.
