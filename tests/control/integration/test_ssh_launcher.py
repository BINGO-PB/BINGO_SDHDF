"""tests/control/integration/test_ssh_launcher.py

SSH launcher (Fase 5): argument validation and connectivity check over the
system ``ssh`` client (skipped when ``ssh localhost`` is unavailable). Remote
spawn is intentionally not implemented until Fase 6.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import shutil
import subprocess

import pytest

from uirapuru_control.adapters.ssh_launcher import SshLauncher
from uirapuru_control.domain.models import ObservationRequest, build_acquisition_spec


def _ssh_localhost_ok() -> bool:
    if shutil.which("ssh") is None:
        return False
    try:
        result = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", "localhost", "true"],
            capture_output=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def test_ssh_requires_host() -> None:
    with pytest.raises(ValueError):
        SshLauncher(host="")


def test_ssh_spawn_and_build_not_implemented_until_fase6() -> None:
    launcher = SshLauncher(host="skarab-acq.invalid")
    spec = build_acquisition_spec(ObservationRequest(name="x"), output_path="/tmp/x.hdf")
    with pytest.raises(NotImplementedError):
        launcher.build_remote_command(spec)
    with pytest.raises(NotImplementedError):
        launcher.spawn(spec)


@pytest.mark.skipif(not _ssh_localhost_ok(), reason="ssh localhost is not available")
def test_ssh_check_reachable_localhost() -> None:
    assert SshLauncher(host="localhost").check(timeout_s=5)


def test_ssh_check_unreachable_host() -> None:
    # unreachable host with a short timeout must fail cleanly (no exception)
    assert SshLauncher(host="192.0.2.1").check(timeout_s=1) is False
