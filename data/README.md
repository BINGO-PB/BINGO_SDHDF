# `data/` — local-only observation fixtures

Only this README is versioned. The directory holds **large binary fixtures**
that are useful for manual exploration but are out of scope for the engine
tests, so they are kept out of the repository (see `.gitignore` →
`data/*.hdf`).

## `uwl_190830_222632.hdf` — legacy SDHDF v1.9 (not tracked, ~423 MiB)

A real observation written by the Parkes **UWL/Medusa** backend with
`HEADER_DEFINITION_VERSION = 1.9`. It uses a convention that differs
materially from the v4.0 contract this engine targets (flat `FIELD`/
`FIELD_UNIT` attributes, `config/` instead of `configuration/`, no
`flags`/`weights`, `cal_data_on`/`cal_data_off`, `band_SB0`-style names).

It was used during early scoping to confirm that **v1.9 is out of scope**; see
[`docs/user-guide/migration-from-sdfits.md`](../docs/user-guide/migration-from-sdfits.md)
and `.promps/implementation_plan.md`.

**Why it is not tracked.** The file is 423 MiB and GitHub rejects any file
larger than 100 MiB, so it was removed from the whole git history on
2026-09-15 (the working copy here is intact and ignored). The file that was
formerly at this path has blob id:

```
833c710935427e3950b92429b9cbb88c1963c65f
```

**How to get it.** Copy it from the pre-rewrite backup bundle
(`backups/SDHDF-pre-rewrite-2026-09-15.bundle`, stored outside the repository)
or from another collaborator's checkout; verify with:

```bash
git hash-object data/uwl_190830_222632.hdf   # -> 833c7109...c65f
```
