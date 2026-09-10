"""bingo_sdhdf_catalog/src/bingo_sdhdf_catalog/__init__.py

Bingo Sdhdf Catalog: FastAPI web application over the observation catalog
(browse observations/products, administer users, JSON API). A hexagonal
adapter: it never touches SQL directly, only the ``bingo_sdhdf_files`` ports.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

__version__ = "0.1.0"
