"""tests/operations/test_hashing.py

SHA-256 file hashing used for bitstream/diagram/product integrity.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from bingo_sdhdf_files.application.hashing import sha256_file


def test_sha256_file_matches_hashlib(tmp_path: Path) -> None:
    path = tmp_path / "asset.bin"
    path.write_bytes(b"hello bingo")
    assert sha256_file(path) == hashlib.sha256(b"hello bingo").hexdigest()


def test_sha256_file_empty(tmp_path: Path) -> None:
    path = tmp_path / "empty.bin"
    path.write_bytes(b"")
    assert sha256_file(path) == hashlib.sha256(b"").hexdigest()


def test_sha256_file_large_chunked(tmp_path: Path) -> None:
    payload = b"x" * (1 << 20) + b"tail"
    path = tmp_path / "large.bin"
    path.write_bytes(payload)
    assert sha256_file(path) == hashlib.sha256(payload).hexdigest()
