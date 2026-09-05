"""tests/control/unit/test_control_cli.py

Typer CLI skeleton for uirapuru_control: ``--help`` lists the commands,
``run --dry-run`` resolves and prints the configuration, and the reserved
subcommands (``status``, ``check-remote``) signal "not implemented yet".

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from uirapuru_control.cli.main import app

_runner = CliRunner()


def test_cli_help_lists_commands() -> None:
    result = _runner.invoke(app, ["--help"])
    assert result.exit_code == 0, result.output
    assert "uirapuru_control" in result.output
    for name in ("run", "status", "check-remote"):
        assert name in result.output


def test_cli_run_dry_run_prints_resolved_config(example_config: Path) -> None:
    result = _runner.invoke(app, ["run", "--config", str(example_config), "--dry-run"])
    assert result.exit_code == 0, result.output
    assert '"metrics"' in result.output
    assert '"port": 9100' in result.output
    assert '"kind": "unix"' in result.output


def test_cli_run_defaults_without_config(tmp_path: Path) -> None:
    result = _runner.invoke(app, ["run", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert '"launcher"' in result.output
    assert '"kind": "local"' in result.output


def test_cli_run_without_dry_run_not_implemented() -> None:
    result = _runner.invoke(app, ["run"])
    assert result.exit_code != 0
    assert "not implemented yet" in result.output


def test_cli_status_not_implemented(example_config: Path) -> None:
    result = _runner.invoke(app, ["status", "--config", str(example_config)])
    assert result.exit_code != 0, result.output
    assert "not implemented yet" in result.output


def test_cli_check_remote_local_is_noop(example_config: Path) -> None:
    result = _runner.invoke(app, ["check-remote", "--config", str(example_config)])
    assert result.exit_code == 0, result.output
    assert "local" in result.output


def test_cli_check_remote_ssh_requires_host(write_config) -> None:
    path = write_config('[launcher]\nkind = "ssh"\n')
    result = _runner.invoke(app, ["check-remote", "--config", str(path)])
    assert result.exit_code != 0
    assert "requires launcher.host" in result.output
