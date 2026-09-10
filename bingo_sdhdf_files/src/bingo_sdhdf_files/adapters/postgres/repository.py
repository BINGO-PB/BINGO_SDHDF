"""bingo_sdhdf_files/src/bingo_sdhdf_files/adapters/postgres/repository.py

sqlmodel-backed implementation of :class:`ObservationRegistryPort`.

Works against PostgreSQL in production and SQLite for development/tests —
the application layer only sees the port. Authentication uses the OS
(machine) user identity: ``authorize_machine`` resolves the catalog user by
name and does **not** auto-register. An optional password, when provided at
registration, is stored as a PBKDF2-SHA256 hash (stdlib) for a future GUI
login.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from bingo_sdhdf_files.adapters.postgres.models import (
    Observation,
    ObservationUser,
    Project,
    User,
)
from bingo_sdhdf_files.ports.registry import (
    ObservationAlreadyClosedError,
    ObservationDraft,
    ObservationInfo,
    ProductDraft,
    UserInfo,
)

_PBKDF2_ITERATIONS = 200_000


def _hash_password(password: str, salt: bytes) -> str:
    """Return ``iterations$salt_hex$digest_hex`` for ``password`` + ``salt``."""
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"{_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    """Constant-time check of ``password`` against a ``_hash_password`` value."""
    try:
        iterations_text, salt_hex, digest_hex = stored.split("$", 2)
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return secrets.compare_digest(digest.hex(), digest_hex)


def _merge_products(existing: str | None, products: Sequence[ProductDraft]) -> str:
    """Union of ``kind:path`` entries; existing first, so nothing is dropped."""
    entries: list[str] = []
    seen: set[str] = set()
    for line in (existing or "").splitlines():
        entry = line.strip()
        if entry and entry not in seen:
            seen.add(entry)
            entries.append(entry)
    for product in products:
        entry = f"{product.kind}:{product.path}"
        if entry not in seen:
            seen.add(entry)
            entries.append(entry)
    return "\n".join(entries)


def _to_user_info(user: User) -> UserInfo:
    assert user.id is not None
    return UserInfo(
        id=user.id,
        name=user.name,
        email=user.email,
        institution=user.institution,
        stage=user.stage,
        project_id=user.project_id,
    )


def _to_observation_info(observation: Observation) -> ObservationInfo:
    assert observation.id is not None
    return ObservationInfo(
        id=observation.id,
        name=observation.name,
        date_start=observation.date_start,
        date_end=observation.date_end,
        observer=observation.observer,
        products=observation.products,
    )


class PostgresObservationRegistry:
    """SQLModel-backed observation catalog (PostgreSQL / SQLite)."""

    def __init__(self, database_url: str) -> None:
        self._engine = create_engine(database_url)

    def initialize(self) -> None:
        SQLModel.metadata.create_all(self._engine)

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
        salt = secrets.token_bytes(16)
        password_hash = _hash_password(password, salt) if password else None
        with Session(self._engine) as session:
            existing = session.exec(select(User).where(User.name == name)).first()
            if existing is not None:
                raise ValueError(f"user {name!r} already exists")
            user = User(
                name=name,
                email=email,
                institution=institution,
                stage=stage,
                project_id=project_id,
                password_hash=password_hash,
            )
            session.add(user)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise ValueError(f"user {name!r} already exists") from exc
            session.refresh(user)
            return _to_user_info(user)

    def list_users(self) -> list[UserInfo]:
        with Session(self._engine) as session:
            rows = session.exec(select(User).order_by(User.name)).all()
            return [_to_user_info(row) for row in rows]

    def authorize_machine(self, username: str) -> UserInfo:
        with Session(self._engine) as session:
            user = session.exec(select(User).where(User.name == username)).first()
            if user is None:
                raise ValueError(
                    f"OS user {username!r} is not registered; add it with "
                    "'bingo-sdhdf-files users add --name <user>'"
                )
            return _to_user_info(user)

    def set_password(self, *, name: str, password: str | None) -> UserInfo:
        with Session(self._engine) as session:
            user = session.exec(select(User).where(User.name == name)).first()
            if user is None:
                raise ValueError(f"unknown user {name!r}")
            salt = secrets.token_bytes(16)
            user.password_hash = _hash_password(password, salt) if password else None
            session.add(user)
            session.commit()
            session.refresh(user)
            return _to_user_info(user)

    def authenticate(self, *, username: str, password: str) -> UserInfo:
        with Session(self._engine) as session:
            user = session.exec(select(User).where(User.name == username)).first()
            stored = user.password_hash if user is not None else None
        if stored is None or not _verify_password(password, stored):
            # Unknown user, no password set and wrong password all look alike.
            raise ValueError(f"invalid credentials for {username!r}")
        assert user is not None
        return _to_user_info(user)

    def ensure_project(self, *, name: str, description: str | None = None) -> int:
        with Session(self._engine) as session:
            project = session.exec(select(Project).where(Project.project_name == name)).first()
            if project is None:
                project = Project(project_name=name, description=description)
                session.add(project)
                session.commit()
                session.refresh(project)
            assert project.project_id is not None
            return project.project_id

    def is_closed(self, *, name: str) -> bool:
        with Session(self._engine) as session:
            observation = session.exec(select(Observation).where(Observation.name == name)).first()
            return observation is not None and observation.date_end is not None

    def register_observation(
        self, draft: ObservationDraft, *, force: bool = False
    ) -> ObservationInfo:
        with Session(self._engine) as session:
            observation = session.exec(
                select(Observation).where(Observation.name == draft.name)
            ).first()
            if observation is not None and observation.date_end is not None and not force:
                raise ObservationAlreadyClosedError(
                    f"observation {draft.name!r} is closed; re-open it explicitly (force)"
                )
            if observation is None:
                observation = Observation(name=draft.name)
                session.add(observation)
            observation.description = draft.description
            observation.project_id = draft.project_id
            observation.observer = draft.observer
            observation.receiver_diagram = draft.receiver_diagram
            observation.backend_file = draft.backend_file
            observation.date_start = draft.date_start
            session.commit()
            session.refresh(observation)
            assert observation.id is not None
            if draft.observer_user_id is not None:
                link = session.exec(
                    select(ObservationUser).where(
                        ObservationUser.observation_id == observation.id,
                        ObservationUser.user_id == draft.observer_user_id,
                    )
                ).first()
                if link is None:
                    session.add(
                        ObservationUser(
                            observation_id=observation.id,
                            user_id=draft.observer_user_id,
                        )
                    )
                    session.commit()
            return _to_observation_info(observation)

    def close_observation(
        self,
        *,
        name: str,
        utc_end: datetime,
        products: Sequence[ProductDraft],
        force: bool = False,
    ) -> ObservationInfo:
        with Session(self._engine) as session:
            observation = session.exec(select(Observation).where(Observation.name == name)).first()
            if observation is None:
                raise KeyError(f"unknown observation {name!r}")
            if observation.date_end is not None and not force:
                raise ObservationAlreadyClosedError(
                    f"observation {name!r} is already closed; re-register it explicitly (force)"
                )
            observation.date_end = utc_end
            observation.products = _merge_products(observation.products, products)
            session.add(observation)
            session.commit()
            session.refresh(observation)
            return _to_observation_info(observation)

    def list_observations(self) -> list[ObservationInfo]:
        with Session(self._engine) as session:
            rows = session.exec(
                select(Observation).order_by(Observation.date_start.desc())  # type: ignore[union-attr]
            ).all()
            return [_to_observation_info(row) for row in rows]
