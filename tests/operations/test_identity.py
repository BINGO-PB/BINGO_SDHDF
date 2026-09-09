"""tests/operations/test_identity.py

OS (machine) user identity provider used for authentication.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import getpass

import pytest

from bingo_sdhdf_files.adapters.identity import SystemMachineIdentity


def _raise_keyerror() -> str:
    raise KeyError("getpass.getuser is unavailable")


def test_system_machine_identity_returns_os_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(getpass, "getuser", lambda: "operator")
    assert SystemMachineIdentity().username() == "operator"


def test_system_machine_identity_fallback_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(getpass, "getuser", _raise_keyerror)
    monkeypatch.delenv("USER", raising=False)
    monkeypatch.setenv("LOGNAME", "fallback-user")
    assert SystemMachineIdentity().username() == "fallback-user"


def test_system_machine_identity_ultimate_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(getpass, "getuser", _raise_keyerror)
    monkeypatch.delenv("USER", raising=False)
    monkeypatch.delenv("LOGNAME", raising=False)
    assert SystemMachineIdentity().username() == "unknown"
