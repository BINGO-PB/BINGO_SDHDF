"""src/bingo_sdhdf/adapters/__init__.py

Concrete adapter implementations of the ports in :mod:`bingo_sdhdf.ports`.

Currently provided:

- :mod:`bingo_sdhdf.adapters.json_schema` — ``SchemaRepositoryPort`` backed by
  ``schemas/*.json`` files (Phase 1);
- :mod:`bingo_sdhdf.adapters.hdf5_h5py` — ``StorageReaderPort`` /
  ``StorageWriterPort`` backed by h5py (Phase 2, the ``sdhdf_3x`` backend).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Reader, Hdf5Writer
from bingo_sdhdf.adapters.netcdf4 import NetcdfExporter

__all__ = ["Hdf5Reader", "Hdf5Writer", "NetcdfExporter"]
