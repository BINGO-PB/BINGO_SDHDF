"""tests/operations/test_cli.py

Typer CLI: ``bingooperations run``, ``bingooperations users add`` (OS-identity
registration entrypoint) and ``bingooperations whoami``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import getpass
from pathlib import Path

from typer.testing import CliRunner

from bingo_sdhdf_files.cli.main import app

_runner = CliRunner()


def test_cli_run_no_register(observation_folder: Path, tmp_path: Path) -> None:
    output = tmp_path / "obs.hdf"
    result = _runner.invoke(
        app,
        [
            "run",
            "--folder",
            str(observation_folder),
            "--output",
            str(output),
            "--beams",
            "2",
            "--bands",
            "1",
            "--no-register",
        ],
    )
    assert result.exit_code == 0, result.output
    assert output.is_file()


def test_cli_run_registers(tmp_path: Path, observation_folder: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'cat.db'}"
    output = tmp_path / "obs.hdf"
    result = _runner.invoke(
        app,
        [
            "run",
            "--folder",
            str(observation_folder),
            "--output",
            str(output),
            "--db-url",
            db_url,
            "--beams",
            "2",
            "--bands",
            "1",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "registered" in result.output


def test_cli_users_add_requires_db() -> None:
    result = _runner.invoke(app, ["users", "add", "--name", "alice", "--password", "pw"])
    assert result.exit_code != 0


def test_cli_users_add_without_password(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'cat.db'}"
    result = _runner.invoke(
        app, ["users", "add", "--name", "alice", "--email", "a@b.org", "--db-url", db_url]
    )
    assert result.exit_code == 0, result.output
    assert "Registered user 'alice'" in result.output


def test_cli_whoami_registered(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(getpass, "getuser", lambda: "operator")
    db_url = f"sqlite:///{tmp_path / 'cat.db'}"
    add = _runner.invoke(app, ["users", "add", "--name", "operator", "--db-url", db_url])
    assert add.exit_code == 0, add.output
    result = _runner.invoke(app, ["whoami", "--db-url", db_url])
    assert result.exit_code == 0, result.output
    assert "machine user: operator" in result.output
    assert "registered" in result.output


def test_cli_whoami_not_registered(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(getpass, "getuser", lambda: "ghost")
    db_url = f"sqlite:///{tmp_path / 'cat.db'}"
    result = _runner.invoke(app, ["whoami", "--db-url", db_url])
    assert result.exit_code != 0
    assert "NOT registered" in result.output
