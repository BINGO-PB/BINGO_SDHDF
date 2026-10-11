"""bingo_sdhdf_files/src/bingo_sdhdf_files/cli/main.py

Typer CLI entry point for Bingo Sdhdf Files.

- ``bingo-sdhdf-files run --folder <obs> --output <file>`` creates an empty,
  schema-driven SDHDF file with metadata (per-beam ALT/AZ, auto ``UTC_END``,
  SHA-256 hashes) and, when a database is configured, opens/closes the
  observation in the catalog **automatically on close** (no database
  authentication required) and registers its products.
- ``bingo-sdhdf-files users add`` is the **registration entrypoint**: it adds
  a catalog user identified by the OS (machine) user name;
  ``users passwd`` sets or clears the optional (hashed) password.
- ``bingo-sdhdf-files whoami`` prints the OS user and, with a database,
  whether that machine user is registered (authentication uses the OS
  identity — there is **no auto-registration**).
- ``bingo-sdhdf-files db init`` / ``db status`` provision and inspect the
  catalog schema (S7).
- ``bingo-sdhdf-files repair <file>`` diagnoses a file whose acquisition did
  not end cleanly and finishes it: it stamps ``OBSERVATION_STATUS``
  (``closed``/``aborted``), fills ``UTC_END`` from the last integration's time,
  appends a history row naming the repair and — with ``--rebuild-layout`` —
  rewrites the file with the schema's resizable layout so it can be appended to
  again (``--check`` only reports, and exits 1 when something is wrong).

Catalog policy (S10): re-running an observation that is already **closed** is
refused unless ``--re-register`` is given (the products are then merged).

The database URL comes from ``--db-url`` or ``BINGO_SDHDF_FILES_DB_URL``
(the legacy ``BINGO_OPERATIONS_DB_URL`` is still honoured, deprecated).
The script also installs under its pre-S7 name ``bingooperations``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import typer

from bingo_sdhdf import factory as sdhdf_factory
from bingo_sdhdf.application.repair import RepairReport
from bingo_sdhdf_files.adapters.postgres.schema import initialize_schema, schema_status
from bingo_sdhdf_files.application.run import run_observation
from bingo_sdhdf_files.factory import (
    default_file_creator,
    default_machine_identity,
    registry_from_url,
)
from bingo_sdhdf_files.ports.registry import (
    ObservationAlreadyClosedError,
    ObservationRegistryPort,
)
from bingo_sdhdf_files.settings import DB_URL_ENV, LEGACY_DB_URL_ENV, Settings

app = typer.Typer(
    name="bingo-sdhdf-files",
    help="Bingo Sdhdf Files — catalog database + file init/close for BINGO.",
)

_users = typer.Typer(help="Manage catalog users.")
app.add_typer(_users, name="users")

_db = typer.Typer(help="Provision and inspect the catalog database.")
app.add_typer(_db, name="db")

_DB_URL_HELP = f"Database URL (default: env {DB_URL_ENV}; legacy {LEGACY_DB_URL_ENV} honoured)."


def _registry(db_url: str | None, no_register: bool = False) -> ObservationRegistryPort | None:
    """Build a registry from ``db_url`` (or env) unless registration is off."""
    settings = Settings.from_env()
    resolved = db_url if db_url is not None else settings.database_url
    if no_register or resolved is None:
        return None
    return registry_from_url(resolved)


def _resolve_db_url(db_url: str | None) -> str:
    """Resolve ``--db-url`` or the environment; fail when neither is set."""
    resolved = db_url if db_url is not None else Settings.from_env().database_url
    if resolved is None:
        raise typer.BadParameter(f"a database URL is required (--db-url or env {DB_URL_ENV})")
    return resolved


@app.command()
def run(
    folder: Path = typer.Option(
        ...,
        "--folder",
        help="Observation settings folder (observation_metadata.json + BITSTREAM + DIAGRAM_FILE).",
    ),
    output: Path = typer.Option(..., "--output", help="Output (empty) SDHDF file path."),
    db_url: str | None = typer.Option(None, "--db-url", help=_DB_URL_HELP),
    no_register: bool = typer.Option(
        False, "--no-register", help="Create the SDHDF file without database registration."
    ),
    beams: int = typer.Option(28, "--beams", help="Number of beam instances."),
    bands: int = typer.Option(1, "--bands", help="Number of band instances."),
    re_register: bool = typer.Option(
        False,
        "--re-register",
        help="Allow re-recording an already closed observation (products are merged).",
    ),
) -> None:
    """Create an empty SDHDF file for the observation in ``folder``."""
    registry = _registry(db_url, no_register=no_register)
    if registry is not None:
        registry.initialize()
    try:
        result = run_observation(
            folder=folder,
            output=output,
            file_creator=default_file_creator(),
            registry=registry,
            observer=default_machine_identity().username(),
            beams=beams,
            bands=bands,
            force=re_register,
        )
    except ObservationAlreadyClosedError as exc:
        typer.echo(f"refused: {exc}\n  hint: pass --re-register to update the catalog entry")
        raise typer.Exit(code=1) from exc
    status = "registered" if result.registered else "created (no database registration)"
    message = (
        f"Observation {result.observation_name!r} {status}.\n"
        f"  output: {result.output}\n"
        f"  hashes: {result.hashes or 'none'}"
    )
    typer.echo(message)


def _print_report(report: RepairReport) -> None:
    """Print a file's diagnosis in the operator's terms."""
    state = "readable" if report.openable else "NOT readable"
    typer.echo(f"file    : {report.path}  ({state})")
    typer.echo(
        f"status  : {report.status or '-'}   utc: {report.utc_start or '-'} -> "
        f"{report.utc_end or '-'}"
    )
    typer.echo(
        f"data    : {report.integrations} integration(s), last {report.last_utc or '-'}"
        f"   (declared: {report.declared_integrations})"
    )
    typer.echo(f"history : {report.history_rows} row(s)")
    typer.echo(f"layout  : {'appendable' if report.appendable else 'contiguous (not appendable)'}")
    if report.problems:
        typer.echo(f"findings: {len(report.problems)}")
        for problem in report.problems:
            typer.echo(f"  - {problem}")
    else:
        typer.echo("findings: none")


@app.command()
def repair(
    path: Path = typer.Argument(..., help="SDHDF file to diagnose or finish."),
    check: bool = typer.Option(
        False, "--check", help="Report only; exit 1 when the file needs repair."
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show the diagnosis and write nothing."),
    status: str = typer.Option(
        "closed", "--status", help="Verdict to stamp: closed (usable) or aborted."
    ),
    utc_end: str | None = typer.Option(
        None, "--utc-end", help="End time to record (default: the last integration's)."
    ),
    rebuild_layout: bool = typer.Option(
        False,
        "--rebuild-layout",
        help="Also rewrite the file with the schema layout so it can be appended to.",
    ),
) -> None:
    """Diagnose (``--check``) or finish an interrupted SDHDF file.

    An interrupted acquisition leaves a file whose ``OBSERVATION_STATUS`` is
    still ``open`` and whose ``UTC_END`` is empty: nothing in the file says the
    session is over. The repair records the verdict (status, end time, a history
    row) and, with ``--rebuild-layout``, gives the file the resizable layout the
    schema declares so a later append costs the new data instead of the whole
    file. Nothing is discarded, and the repair is always visible in the history
    table.
    """
    report = sdhdf_factory.inspect_sdhdf(path)
    if check:
        _print_report(report)
        if report.needs_repair:
            typer.echo("verdict : needs repair")
            raise typer.Exit(code=1)
        typer.echo("verdict : healthy")
        return
    try:
        after = sdhdf_factory.repair_sdhdf(
            path,
            status=status,
            utc_end=utc_end,
            host=default_machine_identity().username(),
            rebuild_layout=rebuild_layout,
            dry_run=dry_run,
        )
    except ValueError as exc:
        typer.echo(f"refused: {exc}")
        raise typer.Exit(code=1) from exc
    if dry_run:
        typer.echo("dry run: nothing was written; the diagnosis above is the current state")
        return
    _print_report(after)
    if after.needs_repair:
        typer.echo("verdict : repaired, findings remain (see above)")
        raise typer.Exit(code=1)
    typer.echo("verdict : repaired")


@_users.command("add")
def users_add(
    name: str = typer.Option(..., "--name", help="OS (machine) user name."),
    password: str | None = typer.Option(
        None,
        "--password",
        help="Optional password (hashed); OS identity is the default authentication.",
    ),
    email: str | None = typer.Option(None, "--email", help="E-mail address."),
    institution: str | None = typer.Option(None, "--institution", help="Institution."),
    stage: str | None = typer.Option(None, "--stage", help="User stage/role."),
    db_url: str | None = typer.Option(None, "--db-url", help=_DB_URL_HELP),
) -> None:
    """Register a catalog user identified by the OS (machine) user name."""
    registry = _registry(db_url)
    if registry is None:
        raise typer.BadParameter(f"a database URL is required (--db-url or env {DB_URL_ENV})")
    registry.initialize()
    created = registry.create_user(
        name=name,
        password=password,
        email=email,
        institution=institution,
        stage=stage,
    )
    typer.echo(f"Registered user {created.name!r} (id={created.id}).")


@_users.command("passwd")
def users_passwd(
    name: str = typer.Option(..., "--name", help="Catalog user name."),
    password: str | None = typer.Option(
        None, "--password", help="New password (stored hashed with PBKDF2-SHA256)."
    ),
    clear: bool = typer.Option(
        False, "--clear", help="Remove the password (OS identity remains the login)."
    ),
    db_url: str | None = typer.Option(None, "--db-url", help=_DB_URL_HELP),
) -> None:
    """Set (``--password``) or clear (``--clear``) a user's optional password."""
    if (password is None) == (not clear):
        raise typer.BadParameter("pass exactly one of --password or --clear")
    registry = _registry(db_url)
    if registry is None:
        raise typer.BadParameter(f"a database URL is required (--db-url or env {DB_URL_ENV})")
    registry.initialize()
    try:
        user = registry.set_password(name=name, password=None if clear else password)
    except ValueError as exc:
        typer.echo(f"refused: {exc}")
        raise typer.Exit(code=1) from exc
    state = "cleared" if clear else "updated"
    typer.echo(f"password {state} for user {user.name!r} (id={user.id}).")


@app.command()
def whoami(
    db_url: str | None = typer.Option(None, "--db-url", help=_DB_URL_HELP),
) -> None:
    """Print the OS (machine) user and its catalog registration status."""
    machine_user = default_machine_identity().username()
    registry = _registry(db_url)
    if registry is None:
        typer.echo(f"machine user: {machine_user}  (no database configured)")
        return
    registry.initialize()
    try:
        user = registry.authorize_machine(username=machine_user)
    except ValueError as exc:
        typer.echo(f"machine user: {machine_user}  -> NOT registered")
        raise typer.Exit(code=1) from exc
    typer.echo(f"machine user: {machine_user}  -> registered (id={user.id})")


@_db.command("init")
def db_init(
    db_url: str | None = typer.Option(None, "--db-url", help=_DB_URL_HELP),
) -> None:
    """Create the catalog tables on the target database (idempotent)."""
    tables = initialize_schema(_resolve_db_url(db_url))
    typer.echo("catalog schema ready:")
    for name in tables:
        typer.echo(f"  - {name}")


@_db.command("status")
def db_status(
    db_url: str | None = typer.Option(None, "--db-url", help=_DB_URL_HELP),
) -> None:
    """Report connectivity, table presence and row counts (exit 1 if incomplete)."""
    status = schema_status(_resolve_db_url(db_url))
    typer.echo(f"dialect: {status.dialect}")
    typer.echo(f"database: {status.database}")
    for name, count in status.counts.items():
        typer.echo(f"  - {name}: {count} row(s)")
    if status.missing:
        typer.echo("missing tables: " + ", ".join(status.missing))
        raise typer.Exit(code=1)
    typer.echo("catalog schema OK")


if __name__ == "__main__":
    app()
