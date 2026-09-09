# uirapuru-telescope — meta-package (uv workspace)

Meta-package (uv workspace, multi-member) of the Uirapuru/BINGO telescope
applications. It groups the control/aquisition plane apps that consume the
standalone `bingo_sdhdf` engine:

| Member | Package | App role |
|---|---|---|
| `apps/uirapuru_acquire` | `uirapuru-acquire` | SKARAB controller/configurator + data source (BRAM/SPEAD) |
| `apps/uirapuru_record` | `uirapuru-record` | acquisition software / data server → SDHDF |
| `apps/uirapuru_orchestrator` | `uirapuru-orchestrator` | coordinates acquire + record |
| `apps/uirapuru_control` | `uirapuru-control` | control plane (scheduler/monitor/launcher) |

This is the **skeleton** created in sprint `2026-09-uirapuru-telescope`; the
code migration from the current layout happens in the following sprints (see
`.promps/barosil.md` §5.2).

## Workspace commands

```bash
cd uirapuru_telescope
uv sync            # install the meta + all members (editable)
uv run -- python -c "import uirapuru_control; print('ok')"
uv build           # build the distributions of the workspace
```
