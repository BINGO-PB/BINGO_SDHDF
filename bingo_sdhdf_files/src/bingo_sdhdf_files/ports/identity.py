"""bingo_sdhdf_files/src/bingo_sdhdf_files/ports/identity.py

Machine-identity port: who is the operating-system user running the app.

The application layer authenticates against the observation catalog using the
OS user as the identity (the machine login already authenticated the person),
so no application-specific password is needed for authentication.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from typing import Protocol


class MachineIdentityPort(Protocol):
    """Provides the OS (machine) user running the application."""

    def username(self) -> str:
        """Return the current operating-system user name."""
        ...
