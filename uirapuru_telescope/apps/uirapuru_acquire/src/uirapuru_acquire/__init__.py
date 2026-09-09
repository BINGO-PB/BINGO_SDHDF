"""uirapuru_telescope/apps/uirapuru_acquire/src/uirapuru_acquire/__init__.py

Acquisition controller for the Uirapuru telescope: loads the FPG on the
SKARAB board, configures it, receives data packets (SPEAD CASPER over UDP)
and streams them to a recording client running in another process.

Written in the Python 2.7 + 3.x common subset (like ``sdhdf_27``): no type
annotations, f-strings or dataclasses. Runs from a conda Python 2.7
environment; tests run it under Python 3.

# BINGO Collaboration
# @BINGO-PB
"""

__version__ = "0.1.0"
