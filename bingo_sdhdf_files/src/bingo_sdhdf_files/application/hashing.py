"""bingo_sdhdf_files/src/bingo_sdhdf_files/application/hashing.py

File hashing helper (SHA-256) used for bitstream/diagram/product integrity.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_CHUNK_SIZE = 1 << 20


def sha256_file(path: str | Path) -> str:
    """Return the lowercase hex SHA-256 digest of the file at ``path``."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()
