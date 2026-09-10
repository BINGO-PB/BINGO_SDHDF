"""tests/operations/test_settings.py

Environment resolution for the catalog connection: the canonical
``BINGO_SDHDF_FILES_DB_URL`` wins, and the legacy ``BINGO_OPERATIONS_DB_URL``
name is still honoured with a deprecation warning (S7 rename).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import logging

from bingo_sdhdf_files.settings import DB_URL_ENV, LEGACY_DB_URL_ENV, Settings


def test_env_prefers_canonical_name(monkeypatch) -> None:
    monkeypatch.setenv(DB_URL_ENV, "sqlite:///canonical.db")
    monkeypatch.setenv(LEGACY_DB_URL_ENV, "sqlite:///legacy.db")
    assert Settings.from_env().database_url == "sqlite:///canonical.db"


def test_env_legacy_name_is_honoured_with_warning(monkeypatch, caplog) -> None:
    monkeypatch.delenv(DB_URL_ENV, raising=False)
    monkeypatch.setenv(LEGACY_DB_URL_ENV, "sqlite:///legacy.db")
    with caplog.at_level(logging.WARNING):
        settings = Settings.from_env()
    assert settings.database_url == "sqlite:///legacy.db"
    assert "deprecated" in caplog.text


def test_env_empty_when_nothing_set(monkeypatch) -> None:
    monkeypatch.delenv(DB_URL_ENV, raising=False)
    monkeypatch.delenv(LEGACY_DB_URL_ENV, raising=False)
    assert Settings.from_env().database_url is None
