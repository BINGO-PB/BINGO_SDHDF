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
bingooperations run --folder <obs> --output obs.hdf [--db-url sqlite:///catalog.db]
bingooperations users add
bingooperations whoami
```

The engine (`bingo_sdhdf`) must be installed in the same environment.
