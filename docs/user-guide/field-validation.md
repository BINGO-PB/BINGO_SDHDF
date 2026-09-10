# Field validation — Uirapuru/BINGO (SKARAB hardware)

Runbook for the **field phase (Fase 8b)** of the Skarab Control plan: accept
the control+acquisition pipeline against a real SKARAB board. Everything in
loopback (no hardware) is already covered by CI
(`tests/control/integration/test_e2e_simulate.py` and
`test_control_service.py`); this page is the checklist to execute on a real
observing session.

> The loopback gates are green; the items marked ⬜ below require the field
> environment (SKARAB board, py2.7 `casperfpga` environment, real SPEAD
> packets) and close the phase only when executed on site.

## 1. Pre-flight (machine preparation)

| # | Item | Where / how | Status |
|---|---|---|---|
| 1 | Checkout of the repository on the **LAN acquisition machine** (the one with the SKARAB), at `launcher.remote_repo` | `git clone` + `pip install -e ".[dev]"` (py3 side) | ✅ documented |
| 2 | **`casperfpga` py2.7 environment** for `uirapuru_acquire` (conda) | per [ADR-0005](../adr/0005-acquisition-system.md) | ⬜ field |
| 3 | FPG bitstream (`.fpg`) for the board; registers (`acc_len`, `fft_shift`, `shift`) | `examples/observation.toml` → `[devices.skarab_01]` | ⬜ field |
| 4 | SPEAD2 / packet source if exercising `mode = "spead"` | real `spead2` on the LAN | ⬜ field |
| 5 | SSH key to the LAN machine (passwordless) | `ssh-keygen` + `ssh-copy-id` | ✅ documented |

## 2. Control-plane validation (no hardware required)

Run these first — they must be green before touching the board:

```bash
# control machine
uirapuru_control check-remote --config control.toml          # ssh reachable
uirapuru_control run --config control.toml --dry-run          # resolved config
# loopback smoke with the real apps (no hardware)
uirapuru_control run --config control.toml --plan observation.toml \
    --output-dir ./products --db-url sqlite:///catalog.db --simulate
uirapuru_control status --config control.toml                 # COMPLETED
```

Acceptance (loopback): exit 0; SDHDF validates against `bingo-1.0` (0
errors); catalog has the observation; `metadata/history` has ≥ 1 line per
flush; `GET /status` showed `acquiring` during the run; no orphan Uirapuru
processes after `SIGTERM`.

## 3. Field acceptance checklist (First Light)

| # | Item | Acceptance criteria | Status |
|---|---|---|---|
| 1 | SSH spawn against the real LAN machine | `launcher.kind = "ssh"`, remote observation reaches `acquiring` | ⬜ field |
| 2 | `uirapuru_acquire` connects to the SKARAB (real `casperfpga`) | controller status/properties reported | ⬜ field |
| 3 | FPG loaded + registers applied | config step `CONFIGURED`; wrong register → `ABORTED` | ⬜ field |
| 4 | Data stream (BRAM and/or SPEAD) reaches `uirapuru_record` | frames > 0 on `GET /status` | ⬜ field |
| 5 | SDHDF product valid `bingo-1.0` with expected dimensions | `validate_sdhdf` ok; `nchannels` matches mezzanine | ⬜ field |
| 6 | Catalog entry closed with product hash | `bingo-sdhdf-files`/SQLite lists the observation | ⬜ field |
| 7 | Latencies acceptable (ssh command, UDP stream) | bounds recorded in the session log | ⬜ field |
| 8 | Link loss / controller failure → forced stop `ABORTED` | manual cable pull test; no orphan processes | ⬜ field |
| 9 | Supervision: kill the AS mid-run → restart (≤ `max_restarts`) or `ERROR` | policy applied; state persisted | ⬜ field |
| 10 | Full First Light session end-to-end | `COMPLETED`; file + catalog + history + telemetry | ⬜ field |

## 4. Notes & safety

- The control plane is **hardware-agnostic**: all field specifics live in the
  SSH-launched apps. No control-plane code change should be required on site
  beyond the `launcher.kind = "ssh"` configuration.
- Keep a backup of the `.fpg` and record register values before loading.
- Use `--no-simulate` only after the loopback and `--simulate`-on-remote
  checks above pass.
- Report the filled checklist (table above) back to the collaboration to
  close Fase 8b.
