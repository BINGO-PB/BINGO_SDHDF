"""src/bingo_operations/ports/__init__.py

Abstract interfaces (``typing.Protocol``) the application layer depends on.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_operations.ports.identity import MachineIdentityPort
from bingo_operations.ports.registry import (
    ObservationDraft,
    ObservationInfo,
    ObservationRegistryPort,
    ProductDraft,
    SecretStorePort,
    UserInfo,
)
from bingo_operations.ports.sdhdf import SdhdfFileCreatorPort

__all__ = [
    "MachineIdentityPort",
    "ObservationDraft",
    "ObservationInfo",
    "ObservationRegistryPort",
    "ProductDraft",
    "SecretStorePort",
    "SdhdfFileCreatorPort",
    "UserInfo",
]
