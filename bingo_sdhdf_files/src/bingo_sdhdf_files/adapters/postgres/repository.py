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

from sqlmodel import Session, SQLModel, create_engine, select

from bingo_sdhdf_files.adapters.postgres.models import (
    Observation,
    ObservationUser,
    Project,
    User,
)
from bingo_sdhdf_files.ports.registry import (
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
            user = User(
                name=name,
                email=email,
                institution=institution,
                stage=stage,
                project_id=project_id,
                password_hash=password_hash,
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            return _to_user_info(user)

    def authorize_machine(self, username: str) -> UserInfo:
        with Session(self._engine) as session:
            user = session.exec(select(User).where(User.name == username)).first()
            if user is None:
                raise ValueError(
                    f"OS user {username!r} is not registered; add it with "
                    "'bingo-sdhdf-files users add --name <user>'"
                )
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

    def register_observation(self, draft: ObservationDraft) -> ObservationInfo:
        with Session(self._engine) as session:
            observation = session.exec(
                select(Observation).where(Observation.name == draft.name)
            ).first()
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
        self, *, name: str, utc_end: datetime, products: Sequence[ProductDraft]
    ) -> ObservationInfo:
        with Session(self._engine) as session:
            observation = session.exec(select(Observation).where(Observation.name == name)).first()
            if observation is None:
                raise KeyError(f"unknown observation {name!r}")
            observation.date_end = utc_end
            observation.products = "\n".join(
                f"{product.kind}:{product.path}" for product in products
            )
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
