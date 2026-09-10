"""bingo_sdhdf_files/src/bingo_sdhdf_files/ports/registry.py

Observation-catalog ports and neutral data types.

The application layer depends only on these protocols (and the dataclasses
below), never on a concrete database adapter — PostgreSQL today, anything
else tomorrow.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class UserInfo:
    """Neutral view of a registered user (decoupled from the storage row)."""

    id: int
    name: str
    email: str | None = None
    institution: str | None = None
    stage: str | None = None
    project_id: int | None = None


@dataclass(frozen=True)
class ProductDraft:
    """A produced file to register against an observation."""

    kind: str
    name: str
    path: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class ObservationDraft:
    """An observation to open in the catalog."""

    name: str
    description: str | None = None
    project_id: int | None = None
    observer: str | None = None
    observer_user_id: int | None = None
    receiver_diagram: str | None = None
    backend_file: str | None = None
    date_start: datetime | None = None
    products: tuple[ProductDraft, ...] = ()


@dataclass(frozen=True)
class ObservationInfo:
    """Neutral view of a cataloged observation."""

    id: int
    name: str
    date_start: datetime | None = None
    date_end: datetime | None = None
    observer: str | None = None
    products: str | None = None


class ObservationAlreadyClosedError(RuntimeError):
    """A closed observation was modified without an explicit ``force``.

    Catalog policy: a closed observation is delivered data. Re-opening or
    re-closing it must be explicit (``force=True``; the CLI exposes it as
    ``--re-register``) and the recorded products are then **merged**, never
    dropped.
    """


class SecretStorePort(Protocol):
    """Provides the database connection URL."""

    def database_url(self) -> str | None:
        """Return the SQLAlchemy database URL, or ``None`` if unset."""
        ...


class ObservationRegistryPort(Protocol):
    """Authorized access to the observation catalog."""

    def initialize(self) -> None:
        """Create the table schema if it does not exist yet."""
        ...

    def create_user(
        self,
        *,
        name: str,
        password: str | None = None,
        email: str | None = None,
        institution: str | None = None,
        stage: str | None = None,
        project_id: int | None = None,
    ) -> UserInfo:
        """Register a user (password, when given, is stored hashed).

        Raises ``ValueError`` when the user name is already taken.
        """
        ...

    def authorize_machine(self, username: str) -> UserInfo:
        """Return the catalog user whose name is the OS (machine) user.

        Raises ``ValueError`` if the OS user is not registered — there is no
        auto-registration; users are added via the CLI (``users add``).
        """
        ...

    def list_users(self) -> list[UserInfo]:
        """Return every catalog user, ordered by name."""
        ...

    def set_password(self, *, name: str, password: str | None) -> UserInfo:
        """Set (or clear, with ``None``) the hashed password of a user.

        Raises ``ValueError`` for an unknown user.
        """
        ...

    def authenticate(self, *, username: str, password: str) -> UserInfo:
        """Return the user when ``password`` matches the stored hash.

        Raises ``ValueError`` when the user is unknown, has no password set or
        the password does not match (the same error for every case, so the
        caller cannot probe which users exist).
        """
        ...

    def ensure_project(self, *, name: str, description: str | None = None) -> int:
        """Get-or-create a project and return its id."""
        ...

    def register_observation(
        self, draft: ObservationDraft, *, force: bool = False
    ) -> ObservationInfo:
        """Open (create or update) an observation in the catalog.

        Raises :class:`ObservationAlreadyClosedError` when the observation is
        already closed and ``force`` is not set.
        """
        ...

    def is_closed(self, *, name: str) -> bool:
        """True when ``name`` is catalogued and already closed."""
        ...

    def close_observation(
        self,
        *,
        name: str,
        utc_end: datetime,
        products: Sequence[ProductDraft],
        force: bool = False,
    ) -> ObservationInfo:
        """Auto-fill ``UTC_END`` and register the products of an observation.

        Raises :class:`ObservationAlreadyClosedError` when the observation was
        already closed and ``force`` is not set; with ``force`` the new
        products are merged into the recorded ones.
        """
        ...

    def list_observations(self) -> list[ObservationInfo]:
        """Return every cataloged observation, newest first."""
        ...
