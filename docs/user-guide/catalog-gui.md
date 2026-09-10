# Catalog GUI — `bingo-sdhdf-catalog`

Web application over the observation catalog: browse observations and their
products, administer users and consume a JSON API. The stack decision is in
[ADR-0008](../adr/0008-catalog-gui-stack.md).

## 1. Install & configure

```bash
pip install -e "bingo_sdhdf_catalog"            # add "bingo_sdhdf_files[db]" for PostgreSQL
```

| Variable | Default | Meaning |
|----------|---------|---------|
| `BINGO_SDHDF_FILES_DB_URL` | — (required) | Catalog DSN; same variable as the CLI (legacy `BINGO_OPERATIONS_DB_URL` still honoured) |
| `BINGO_SDHDF_CATALOG_SECRET` | random per process | Session signing key — **set it** in production, otherwise sessions die on restart |
| `BINGO_SDHDF_CATALOG_ADMINS` | empty | Comma-separated users allowed to manage users |
| `BINGO_SDHDF_CATALOG_HOST` / `_PORT` | `127.0.0.1` / `8000` | Bind address |

Accounts live in the catalog and are created with
`bingo-sdhdf-files users add --name <user> --password <secret>` (or from the
Users page once you are an administrator).

## 2. Run

```bash
export BINGO_SDHDF_FILES_DB_URL=postgresql+psycopg://bingo:******@db-host:5432/bingo
export BINGO_SDHDF_CATALOG_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export BINGO_SDHDF_CATALOG_ADMINS=operator
bingo-sdhdf-catalog                 # http://127.0.0.1:8000
```

The app speaks plain HTTP: on a shared network put it behind a reverse proxy
(or an SSH tunnel) and terminate TLS there.

## 3. Pages

| Page | What it does |
|------|--------------|
| `/login` | Sign in with a catalog user + password (`authenticate`; PBKDF2-SHA256 policy) |
| `/observations` | List with filters: name substring, observer, open/closed |
| `/observations/{name}` | Detail: catalog id, dates, observer and the registered products (`kind:path`) |
| `/users` | **Administrators only**: list users, add a user, set/clear a password |
| `/health` | Catalog reachability + observation counts |
| `/api/docs` | OpenAPI UI |

## 4. JSON API (`/api/v1`)

| Endpoint | Returns |
|----------|---------|
| `GET /health` | `{"status": "ok", "observations": N}` |
| `GET /observations` | every observation, newest first |
| `GET /observations/{name}` | one observation (404 when unknown) |

The API uses the same session cookie as the UI; bearer tokens are a future
step for machine-to-machine consumers.

## 5. Security & limitations

- Sessions are signed cookies (`itsdangerous`); every state-changing form
  carries a per-session **CSRF token** (in the form `action` query string).
- The GUI never runs SQL: it goes through `ObservationRegistryPort`, so SQLite
  and PostgreSQL behave identically.
- RBAC is a static administrator list (`BINGO_SDHDF_CATALOG_ADMINS`); roles are
  future work.
- Product **hashes are not in the catalog** — the `products` column stores
  `kind:path`; the SHA-256 digests live in the SDHDF file
  (`BITSTREAM_HASH`/`DIAGRAM_HASH`). Surfacing them from the file is a future
  step.

## 6. Tests

```bash
pytest tests/catalog                 # SQLite + TestClient (no server needed)
BINGO_TEST_POSTGRES_URL=postgresql+psycopg://user:pass@host:5432/bingo_sdhdf_test pytest -m postgres
```
