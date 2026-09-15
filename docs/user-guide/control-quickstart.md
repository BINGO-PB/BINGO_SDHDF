# Uirapuru control — quickstart (control plane)

`uirapuru_control` is the **control plane** of a Uirapuru/BINGO observation
(see [ADR-0007](../adr/0007-skarab-control.md)): it owns the scheduler,
the SKARAB configuration step, the telemetry/monitor and the launch of the
acquisition software. It does **not** reimplement the acquisition plane —
`uirapuru_acquire`, `uirapuru_record` and `uirapuru_orchestrator` run as
subprocesses (locally or over SSH) behind ports.

```mermaid
flowchart LR
    OP[Operador / Dashboard] --> CLI[uirapuru_control CLI]
    CLI --> SCH[Scheduler]
    SCH --> LC[Launcher local/ssh]
    SCH --> TM[Telemetria AF_UNIX]
    TM --> MON[Métricas HTTP /status]
    LC --> OR[uirapuru_orchestrator]
    OR --> RC[uirapuru_record -> SDHDF]
    OR --> AC[uirapuru_acquire --simulate | hardware]
    RC --> CAT[bingo_sdhdf_files catálogo]
```

## Install / entry point

The package ships in the `bingo-sdhdf` distribution:

```bash
pip install -e ".[dev]"
uirapuru_control --help
uirapuru_control run --config examples/uirapuru_control.toml --dry-run
```

## Two configuration files

- **Control settings** (`--config`): the control-plane TOML parsed by
  `uirapuru_control.config` (sections `control`, `scheduler`, `launcher`,
  `metrics`, `telemetry`). See `examples/uirapuru_control.toml`.
- **Observation plan** (`--plan`): the single source for a whole session —
  hosts, SKARAB devices (bitstream/registers), the session, the SDHDF
  metadata and the observation series. See `examples/observation.toml` or
  the annotated `notebooks/observation_example/observation.toml` (parsed by
  `uirapuru_control.domain.plan`).

### Session, stream source and calibration mode

The plan carries the three things that decide *what* is produced:

- `[session]` — `name` and optional `output_dir`. **One SDHDF file per
  session** (`<output_dir>/<name>.hdf`): every observation of the series
  appends to it, so a calibration pass and the sky pass that follows it land
  in the same file.
- per-device `source` — `"bram"` (the controller pushes the frames itself) or
  `"spead"` (a true SPEAD-64-48 stream: the orchestrator then runs **three**
  children — controller → `uirapuru-acquire` receiver → recorder). In `spead`
  mode you also set `spead_port` (default `9999`) and `stream_transport`
  (`"udp"`, the real one, or `"unix"` for a loopback socket).
- per-observation `mode` — `"sky"` fills `astronomy_data`; `"hot"`,
  `"warm"` and `"cold"` are calibrator loads: their spectra go to
  `calibrator_data` **in the same file**, `primary_header.CALIBRATION_MODE`
  becomes `ON` and the load name is written in the `metadata/history`. The
  registration on the catalog is forced (a session is one catalog row).

```toml
# --- observation plan (observation.toml) -------------------------------------
[session]
name = "uirapuru_first_light"
output_dir = "products"

[devices.skarab_01]
source = "spead"            # "bram" | "spead"
spead_port = 9999
stream_transport = "udp"    # "udp" | "unix"

[[observations]]
id = "01"                   # required (the device defaults to skarab_01)
name = "obs_01_sky"
duration_s = 120.0
mode = "sky"                # "sky" | "hot" | "warm" | "cold"

[[observations]]
id = "02"
name = "obs_02_hot"
duration_s = 60.0
mode = "hot"                # appended to the same SDHDF file
```

If the plan has no `[metadata]` block, the SDHDF groups come from the
`--metadata` JSON passed to `uirapuru_control run`; when the block is
present it wins, and no JSON file is needed.

```toml
# --- control settings (control.toml) -----------------------------------------
[control]
log_dir = "/var/log/uirapuru"          # rotating file logs
state_path = "/var/lib/uirapuru/control_state.json"  # persisted lifecycle
pid_file = "/tmp/uirapuru_control.pid" # daemon PID / single-instance guard

[scheduler]
poll_interval_s = 0.5
stop_timeout_s = 30.0
max_restarts = 3        # AS supervision: restart with backoff, then ERROR
restart_backoff_s = 5.0

[launcher]
kind = "local"          # "local" | "ssh"
# kind = "ssh"
# host = "skarab-acq.lan"
# user = "bingo"
# remote_repo = "/srv/bingo-sdhdf"

[metrics]
host = "127.0.0.1"
port = 9100             # GET /status, /health, dashboard

[telemetry]
socket_path = "/tmp/uirapuru_control_telemetry.sock"
```

## Running an observation

```bash
# resolve/validate the config without running anything
uirapuru_control run --config control.toml --dry-run

# validate the SSH target (kind = "ssh")
uirapuru_control check-remote --config control.toml

# execute the plan (loopback: --simulate spawns uirapuru_orchestrator)
uirapuru_control run --config control.toml --plan observation.toml \
    --output-dir ./products --db-url sqlite:///catalog.db --simulate

# background daemon (double-fork + PID file; logs to control.log_dir)
uirapuru_control run --config control.toml --plan observation.toml --daemon
```

Each observation prints a JSON `ObservationResult`; a terminal
`ABORTED`/`ERROR` exits non-zero. `SIGTERM`/`SIGINT` triggers an **ordered
shutdown**: stop the acquisition (recorder finalizes the SDHDF + catalog),
stop the HTTP server, remove the PID file, exit 0.

## Status and safe recovery

Every lifecycle transition is persisted (best-effort) to `control.state_path`:

```bash
uirapuru_control status --config control.toml        # last lifecycle
uirapuru_control status --config control.toml --abort  # recover interrupted
```

- Terminal state (`completed`/`aborted`/`error`) → printed, exit 0.
- Interrupted state (e.g. `acquiring` left by a crash/SIGKILL) → reported
  with exit 1; `--abort` marks it `aborted` consistently. A new `run` also
  detects a stale interrupted session and aborts it before starting.

## What the control plane produces

- A valid **SDHDF** file (`bingo-1.0`) via `uirapuru_record`, with a
  `metadata/history` line per flushed chunk — one file per session, holding
  `astronomy_data` (sky) and `calibrator_data` (hot/warm/cold) together.
- A **catalog** entry (SQLite/PostgreSQL) registered when the file closes.
- Monitor telemetry at `GET http://<metrics.host>:<metrics.port>/status`.

Under `--simulate` the loopback chain also has a **fake SKARAB**: the
controller loads the bitstream on a simulated board and either pushes frames
itself (`source = "bram"`) or emits a real INAF **SPEAD-64-48** stream that
`uirapuru-acquire` decodes (`source = "spead"`). A complete worked example —
session, stream, file inspection, waterfall — is the notebook
`notebooks/01_E2E_BINGO_SDHDF.ipynb`.

Full lifecycle details and phase history: `.promps/skarab_control.md`
(phases 1–7) and the field runbook:
[Field validation (Uirapuru/SKARAB)](field-validation.md).
