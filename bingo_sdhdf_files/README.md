# bingo_sdhdf_files

Companion services over the standalone [`bingo_sdhdf`](../README.md) engine:
a **catalog database** (sqlmodel; SQLite/PostgreSQL) and the **file
init/close** tooling that turns an observation-settings folder into a valid
SDHDF file (metadata, hashes, product registration).

Extracted and renamed from the former `bingo_operations` in sprint S5
(2026-09) so the engine distribution stays pure (`bingo-sdhdf` ships only
the engine). See `.promps/barosil.md` for the ecosystem vision/progress.

## Commands

```bash
bingo-sdhdf-files db init                 # provision the catalog schema
bingo-sdhdf-files db status               # connectivity + tables + row counts
bingo-sdhdf-files run --folder <obs> --output obs.hdf [--db-url sqlite:///catalog.db]
bingo-sdhdf-files users add
bingo-sdhdf-files whoami
```

The pre-S7 script name `bingooperations` is still installed as a deprecated
alias, and the legacy `BINGO_OPERATIONS_DB_URL` env var is still honoured
(deprecated) in favour of `BINGO_SDHDF_FILES_DB_URL`.

The engine (`bingo_sdhdf`) is declared as a dependency (uv resolves the
standalone engine project and, in the Uirapuru workspace, wires it through the
workspace `[tool.uv.sources]`) and must be installed in the same environment.
