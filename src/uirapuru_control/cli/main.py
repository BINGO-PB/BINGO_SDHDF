"""src/uirapuru_control/cli/main.py

Typer CLI entry point for uirapuru_control.

Phase 1 skeleton: ``run`` resolves/validates the configuration (``--dry-run``
prints the resolved settings); ``status`` and ``check-remote`` are reserved
and signal "not implemented yet" until their phases land (7 and 5).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path

import typer

from uirapuru_control.config import Settings, load_settings

app = typer.Typer(
    name="uirapuru_control",
    help="Uirapuru control application: scheduler, telemetry and metrics for SKARAB observations.",
)


def _load_settings(config: Path | None) -> Settings:
    """Resolve settings from an optional TOML file (defaults otherwise)."""
    settings: Settings = load_settings(config)
    return settings


def _not_implemented(phase: str) -> None:
    """Echo a clear message and exit non-zero for not-yet-implemented paths."""
    message = f"not implemented yet (planned Fase {phase})"
    typer.echo(message)
    raise typer.Exit(code=1)


@app.command()
def run(
    config: Path | None = typer.Option(None, "--config", help="TOML configuration file."),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Resolve and print the configuration, then exit."
    ),
) -> None:
    """Run the control scheduler (Phase 3); ``--dry-run`` validates the config."""
    settings = _load_settings(config)
    if dry_run:
        payload = json.dumps(settings.model_dump(mode="json"), indent=2, sort_keys=True)
        typer.echo(payload)
        return
    _not_implemented("3")


@app.command()
def status(
    config: Path | None = typer.Option(None, "--config", help="TOML configuration file."),
) -> None:
    """Show the persisted control state with safe recovery (Phase 7)."""
    _load_settings(config)
    _not_implemented("7")


@app.command()
def check_remote(
    config: Path | None = typer.Option(None, "--config", help="TOML configuration file."),
) -> None:
    """Validate the remote (SSH) target without starting an observation (Phase 5)."""
    settings = _load_settings(config)
    launcher_cfg = settings.launcher
    if launcher_cfg.kind == "local":
        message = "launcher=local; nothing to check remotely"
        typer.echo(message)
        return
    if not launcher_cfg.host:
        raise typer.BadParameter("launcher.kind=ssh requires launcher.host")
    from uirapuru_control.adapters.ssh_launcher import SshLauncher

    ssh = SshLauncher(
        host=launcher_cfg.host,
        user=launcher_cfg.user,
        identity_file=launcher_cfg.identity_file,
    )
    ok = ssh.check(timeout_s=launcher_cfg.connect_timeout_s)
    target = f"{launcher_cfg.user}@{launcher_cfg.host}" if launcher_cfg.user else launcher_cfg.host
    if not ok:
        message = f"ssh target {target} is not reachable"
        typer.echo(message)
        raise typer.Exit(code=1)
    message = f"ssh target {target} is reachable"
    typer.echo(message)
