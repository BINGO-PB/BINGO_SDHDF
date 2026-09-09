"""bingo_sdhdf_files/src/bingo_sdhdf_files/ports/__init__.py

Abstract interfaces (``typing.Protocol``) the application layer depends on.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf_files.ports.identity import MachineIdentityPort
from bingo_sdhdf_files.ports.registry import (
    ObservationDraft,
    ObservationInfo,
    ObservationRegistryPort,
    ProductDraft,
    SecretStorePort,
    UserInfo,
)
from bingo_sdhdf_files.ports.sdhdf import SdhdfFileCreatorPort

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
