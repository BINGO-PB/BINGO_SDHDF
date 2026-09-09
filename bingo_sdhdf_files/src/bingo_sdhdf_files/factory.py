"""bingo_sdhdf_files/src/bingo_sdhdf_files/factory.py

Composition root: wire the default adapters (bingo_sdhdf file creator, env
secret store, sqlmodel-backed registry, OS machine identity) to the use cases.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf_files.adapters.env import EnvSecretStore
from bingo_sdhdf_files.adapters.identity import SystemMachineIdentity
from bingo_sdhdf_files.adapters.postgres import PostgresObservationRegistry
from bingo_sdhdf_files.adapters.sdhdf import BingoSdhdfFileCreator
from bingo_sdhdf_files.ports.identity import MachineIdentityPort
from bingo_sdhdf_files.ports.registry import ObservationRegistryPort, SecretStorePort
from bingo_sdhdf_files.ports.sdhdf import SdhdfFileCreatorPort
from bingo_sdhdf_files.settings import Settings


def default_file_creator() -> SdhdfFileCreatorPort:
    """Return the default SDHDF file creator (bingo_sdhdf-backed)."""
    return BingoSdhdfFileCreator()


def env_secret_store(settings: Settings | None = None) -> SecretStorePort:
    """Return the environment-backed secret store."""
    return EnvSecretStore(settings)


def default_machine_identity() -> MachineIdentityPort:
    """Return the OS-user identity provider (``getpass.getuser()``)."""
    return SystemMachineIdentity()


def registry_from_url(database_url: str) -> ObservationRegistryPort:
    """Return a sqlmodel-backed observation registry for ``database_url``."""
    return PostgresObservationRegistry(database_url)
