"""bingo_sdhdf_files/src/bingo_sdhdf_files/__init__.py

BingoOperations: observation-management and acquisition-settings application
for the BINGO radio telescope collaboration.

Turns an observation-settings folder into an empty, schema-driven SDHDF file
(with metadata, auto-populated ``UTC_END`` and SHA-256 hashes of the
``BITSTREAM``/``DIAGRAM_FILE`` assets) and — when a database is configured —
registers users, observations and products in a PostgreSQL catalog via
sqlmodel. Implemented decoupled from the ``bingo_sdhdf`` engine: it depends
only on its public factory through a port adapter.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
