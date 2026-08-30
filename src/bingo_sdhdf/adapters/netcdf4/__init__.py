"""src/bingo_sdhdf/adapters/netcdf4/__init__.py

Optional netCDF4 export adapter.

``netCDF4`` itself is imported lazily by :class:`NetcdfExporter`, so importing
this package never requires the optional dependency to be installed.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from bingo_sdhdf.adapters.netcdf4.exporter import NetcdfExporter

__all__ = ["NetcdfExporter"]
