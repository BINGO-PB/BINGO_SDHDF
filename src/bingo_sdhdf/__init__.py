"""src/bingo_sdhdf/__init__.py

BINGO_SDHDF: schema-driven SDHDF v4.0 read/write engine.

Package layout follows a hexagonal (ports & adapters) architecture:

- :mod:`bingo_sdhdf.domain` — Pydantic models and value objects describing
  the SDHDF v4.0 structural schema, independent of any storage backend.
- :mod:`bingo_sdhdf.ports` — abstract interfaces (``typing.Protocol``) that
  the application layer depends on.
- :mod:`bingo_sdhdf.adapters` — concrete implementations of the ports
  (e.g. JSON-file-backed schema repository, h5py-backed storage).
- :mod:`bingo_sdhdf.application` — use cases orchestrating domain + ports.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

__version__ = "0.1.0"
