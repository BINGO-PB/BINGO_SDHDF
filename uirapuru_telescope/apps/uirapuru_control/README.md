# uirapuru-control

Control plane of the Uirapuru/BINGO telescope: scheduler, telemetry,
metrics/monitor, launcher (local/SSH) and `status` with safe recovery for
SKARAB observations.

Member of the `uirapuru_telescope` uv workspace. The code was migrated here
from the former `bingo-sdhdf` distribution in sprint S2 (2026-09); see
`.promps/barosil.md` for the ecosystem vision/progress.

## Commands

```bash
uirapuru_control --help
uirapuru_control run --config <control.toml> --plan <observation.toml> --simulate
uirapuru_control status --config <control.toml> [--abort]
```
