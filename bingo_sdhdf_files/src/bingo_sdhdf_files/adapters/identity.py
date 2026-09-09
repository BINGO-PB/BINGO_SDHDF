"""bingo_sdhdf_files/src/bingo_sdhdf_files/adapters/identity.py

Machine-identity adapter backed by the OS login (``getpass.getuser()``).

The authenticated identity is the machine user — the person logged into the
acquisition machine. Tests inject a fixed identity instead of this adapter.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import getpass
import os

_FALLBACK = "unknown"


class SystemMachineIdentity:
    """Reports the current OS user, with a defensive fallback."""

    def username(self) -> str:
        """Return the OS user running the app (best effort)."""
        try:
            return getpass.getuser()
        except (ImportError, KeyError, OSError):
            return os.environ.get("USER") or os.environ.get("LOGNAME") or _FALLBACK
