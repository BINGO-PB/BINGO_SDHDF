"""bingo_sdhdf_files/src/bingo_sdhdf_files/cli/main.py

Typer CLI entry point for BingoOperations.

- ``bingooperations run --folder <obs> --output <file>`` creates an empty,
  schema-driven SDHDF file with metadata (per-beam ALT/AZ, auto ``UTC_END``,
  SHA-256 hashes) and, when a database is configured, opens/closes the
  observation in the catalog **automatically on close** (no database
  authentication required) and registers its products.
- ``bingooperations users add`` is the **registration entrypoint**: it adds a
  catalog user identified by the OS (machine) user name.
- ``bingooperations whoami`` prints the OS user and, with a database,
  whether that machine user is registered (authentication uses the OS
  identity — there is **no auto-registration**).

The database URL comes from ``--db-url`` or ``BINGO_OPERATIONS_DB_URL``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import typer

from bingo_sdhdf_files.application.run import run_observation
from bingo_sdhdf_files.factory import (
    default_file_creator,
    default_machine_identity,
    registry_from_url,
)
from bingo_sdhdf_files.ports.registry import ObservationRegistryPort
from bingo_sdhdf_files.settings import Settings

app = typer.Typer(
    name="bingooperations",
    help="BingoOperations — observation management for the BINGO collaboration.",
)

_users = typer.Typer(help="Manage catalog users.")
app.add_typer(_users, name="users")


def _registry(db_url: str | None, no_register: bool = False) -> ObservationRegistryPort | None:
    """Build a registry from ``db_url`` (or env) unless registration is off."""
    settings = Settings.from_env()
    resolved = db_url if db_url is not None else settings.database_url
    if no_register or resolved is None:
        return None
    return registry_from_url(resolved)


@app.command()
def run(
    folder: Path = typer.Option(
        ...,
        "--folder",
        help="Observation settings folder (observation_metadata.json + BITSTREAM + DIAGRAM_FILE).",
    ),
    output: Path = typer.Option(..., "--output", help="Output (empty) SDHDF file path."),
    db_url: str | None = typer.Option(
        None, "--db-url", help="Database URL (default: env BINGO_OPERATIONS_DB_URL)."
    ),
    no_register: bool = typer.Option(
        False, "--no-register", help="Create the SDHDF file without database registration."
    ),
    beams: int = typer.Option(28, "--beams", help="Number of beam instances."),
    bands: int = typer.Option(2, "--bands", help="Number of band instances."),
) -> None:
    """Create an empty SDHDF file for the observation in ``folder``."""
    registry = _registry(db_url, no_register=no_register)
    if registry is not None:
        registry.initialize()
    result = run_observation(
        folder=folder,
        output=output,
        file_creator=default_file_creator(),
        registry=registry,
        observer=default_machine_identity().username(),
        beams=beams,
        bands=bands,
    )
    status = "registered" if result.registered else "created (no database registration)"
    message = (
        f"Observation {result.observation_name!r} {status}.\n"
        f"  output: {result.output}\n"
        f"  hashes: {result.hashes or 'none'}"
    )
    typer.echo(message)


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
    db_url: str | None = typer.Option(
        None, "--db-url", help="Database URL (default: env BINGO_OPERATIONS_DB_URL)."
    ),
) -> None:
    """Register a catalog user identified by the OS (machine) user name."""
    registry = _registry(db_url)
    if registry is None:
        raise typer.BadParameter(
            "a database URL is required (--db-url or env BINGO_OPERATIONS_DB_URL)"
        )
    registry.initialize()
    created = registry.create_user(
        name=name,
        password=password,
        email=email,
        institution=institution,
        stage=stage,
    )
    typer.echo(f"Registered user {created.name!r} (id={created.id}).")


@app.command()
def whoami(
    db_url: str | None = typer.Option(
        None, "--db-url", help="Database URL (default: env BINGO_OPERATIONS_DB_URL)."
    ),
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


if __name__ == "__main__":
    app()
