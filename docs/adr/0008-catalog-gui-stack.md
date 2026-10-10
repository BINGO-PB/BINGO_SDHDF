# ADR-0008 — Catalog GUI stack (FastAPI + Jinja2)

- **Status:** accepted
- **Date:** 2026-09-09
- **Deciders:** BINGO collaboration software group
- **Relates to:** [ADR-0001](0001-hexagonal-architecture.md), [ADR-0004](0004-database-access-layer.md), [catalog GUI guide](../user-guide/catalog-gui.md)

## Context

The observation catalog (ADR-0004) was delivered as a CLI plus a library
(`bingo_sdhdf_files`); ADR-0004 already anticipated "a GUI application" and a
password-based login. The GUI has to:

- authenticate people with the catalog password policy (PBKDF2-SHA256, already
  implemented as `Registry.authenticate`);
- browse/filter observations and inspect their registered products;
- let administrators manage users (add, set/clear password);
- remain usable from an isolated telescope LAN (no CDN, no JS build step);
- be testable under the repository gates (pytest, strict mypy, CI).

## Decision

Build the GUI as a **separate top-level project** `bingo_sdhdf_catalog`
(distribution `bingo-sdhdf-catalog`) on **FastAPI + Jinja2 templates**, and
keep it a **hexagonal adapter**: it consumes `bingo_sdhdf_files` ports
(`ObservationRegistryPort`) and never touches SQL or the ORM directly.

Details:

- **Sessions**: signed cookie (`SessionMiddleware`); login delegates to
  `authenticate`; a per-session CSRF token protects state-changing forms.
- **Two faces, one app**: server-rendered HTML for people and a `/api/v1` JSON
  API for programs, so future consumers reuse the service instead of the
  database.
- **Authorisation**: administrative pages are gated by
  `BINGO_SDHDF_CATALOG_ADMINS` (static list; roles are future work).
- **No asset pipeline**: inline CSS and plain HTML forms keep deployment to a
  single process (`bingo-sdhdf-catalog`, uvicorn).

## Alternatives considered

- **Streamlit** — the fastest path to a data dashboard and the best option if
  the goal were a throwaway viewer with charts. Rejected as the primary stack
  because it is not an API, its authentication is third-party
  (`streamlit-authenticator`), each user session re-executes the script, and it
  is hard to cover with the repository's CI gates. A future Streamlit page can
  consume `/api/v1` without duplicating catalog logic.
- **Extending the stdlib HTTP server** used by the control plane
  (`uirapuru_control.adapters.http_metrics`, now in the UIRAPURU repository) —
  adequate for one JSON endpoint
  and a static dashboard; forms, sessions, templating and input validation
  would all be hand-rolled.
- **Django** — batteries included (admin, ORM, auth) but heavyweight for a
  read-mostly catalog, and its ORM would duplicate the SQLModel models owned by
  `bingo_sdhdf_files`.

## Consequences

- **Positive:** reuses the password policy and the port-based registry; tested
  at HTTP level with `TestClient` (plus `postgres`-marked runs against a real
  server); deploys as an ordinary service next to the database; the JSON API is
  reusable by scripts and dashboards.
- **Positive:** consistent with the repository layering — domain/ports stay
  free of web concerns.
- **Negative:** the project maintains its own templates/CSS instead of a
  component library.
- **Negative:** RBAC is limited to a static admin list; product hashes are not
  surfaced (they live in the SDHDF file); bearer-token API access is pending.
