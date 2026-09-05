"""src/uirapuru_control/adapters/ssh_launcher.py

SSH launcher (Fase 5): runs the acquisition on a LAN machine via the system
``ssh`` client (no extra dependency). Fase 5 delivers connectivity checking
(:meth:`SshLauncher.check`) and command building; spawning a remote
observation is wired in Fase 6 (remote python/venv + metadata transfer).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import subprocess

from uirapuru_control.domain.models import AcquisitionSpec
from uirapuru_control.ports.launcher import LaunchedProcess


def _ssh_base(host: str, user: str = "", identity_file: str = "") -> list[str]:
    base = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5"]
    if identity_file:
        base += ["-i", identity_file]
    target = f"{user}@{host}" if user else host
    base.append(target)
    return base


class SshLauncher:
    """Validates/builds remote commands over the system ``ssh`` client."""

    def __init__(
        self,
        *,
        host: str,
        user: str = "",
        identity_file: str = "",
    ) -> None:
        if not host:
            raise ValueError("an ssh host is required")
        self._host = host
        self._user = user
        self._identity_file = identity_file

    def _base(self) -> list[str]:
        return _ssh_base(self._host, self._user, self._identity_file)

    def check(self, timeout_s: float = 10.0) -> bool:
        """Return whether the remote host answers ``ssh ... true``."""
        command = self._base() + ["true"]
        try:
            result = subprocess.run(command, capture_output=True, timeout=timeout_s)
        except (OSError, subprocess.TimeoutExpired):
            return False
        return result.returncode == 0

    def build_remote_command(self, spec: AcquisitionSpec) -> list[str]:
        """Build the remote argv (not executed in Fase 5)."""
        del spec
        raise NotImplementedError("remote spawn wiring lands in Fase 6")

    def spawn(self, spec: AcquisitionSpec) -> LaunchedProcess:
        """Start a remote observation (implemented in Fase 6)."""
        del spec
        raise NotImplementedError("remote spawn wiring lands in Fase 6")
