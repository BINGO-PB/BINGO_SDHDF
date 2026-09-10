"""tests/operations/test_cli.py

Typer CLI: ``bingo-sdhdf-files run``, ``bingo-sdhdf-files users add``
(OS-identity registration entrypoint) and ``bingo-sdhdf-files whoami``.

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


def test_cli_db_init_and_status(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'catalog.db'}"
    init = _runner.invoke(app, ["db", "init", "--db-url", db_url])
    assert init.exit_code == 0, init.output
    assert "catalog schema ready" in init.output
    for table in ("users", "project", "observations", "observation_users"):
        assert table in init.output

    status = _runner.invoke(app, ["db", "status", "--db-url", db_url])
    assert status.exit_code == 0, status.output
    assert "dialect: sqlite" in status.output
    assert "catalog schema OK" in status.output


def test_cli_db_status_reports_missing_tables(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'empty.db'}"
    status = _runner.invoke(app, ["db", "status", "--db-url", db_url])
    assert status.exit_code == 1
    assert "missing tables" in status.output


def test_cli_db_init_requires_url(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("BINGO_SDHDF_FILES_DB_URL", raising=False)
    monkeypatch.delenv("BINGO_OPERATIONS_DB_URL", raising=False)
    result = _runner.invoke(app, ["db", "init"])
    assert result.exit_code != 0
    assert "database URL is required" in result.output


def test_cli_run_refuses_a_closed_observation(observation_folder: Path, tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'cat.db'}"
    args = [
        "run",
        "--folder",
        str(observation_folder),
        "--output",
        str(tmp_path / "obs.hdf"),
        "--beams",
        "2",
        "--bands",
        "1",
        "--db-url",
        db_url,
    ]
    first = _runner.invoke(app, args)
    assert first.exit_code == 0, first.output

    # a closed observation is delivered data: refused without --re-register
    refused = _runner.invoke(app, args)
    assert refused.exit_code == 1
    assert "refused" in refused.output
    assert "--re-register" in refused.output

    forced = _runner.invoke(app, [*args, "--re-register"])
    assert forced.exit_code == 0, forced.output
    assert "registered" in forced.output


def test_cli_users_passwd_set_and_clear(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'cat.db'}"
    add = _runner.invoke(app, ["users", "add", "--name", "alice", "--db-url", db_url])
    assert add.exit_code == 0, add.output

    updated = _runner.invoke(
        app, ["users", "passwd", "--name", "alice", "--password", "s3cret", "--db-url", db_url]
    )
    assert updated.exit_code == 0, updated.output
    assert "password updated" in updated.output

    neither = _runner.invoke(app, ["users", "passwd", "--name", "alice", "--db-url", db_url])
    assert neither.exit_code != 0
    assert "exactly one" in neither.output

    both = _runner.invoke(
        app,
        ["users", "passwd", "--name", "alice", "--password", "x", "--clear", "--db-url", db_url],
    )
    assert both.exit_code != 0

    cleared = _runner.invoke(
        app, ["users", "passwd", "--name", "alice", "--clear", "--db-url", db_url]
    )
    assert cleared.exit_code == 0, cleared.output
    assert "password cleared" in cleared.output

    unknown = _runner.invoke(
        app, ["users", "passwd", "--name", "ghost", "--password", "x", "--db-url", db_url]
    )
    assert unknown.exit_code == 1
    assert "refused" in unknown.output
