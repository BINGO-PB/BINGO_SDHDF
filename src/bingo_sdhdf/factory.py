"""src/bingo_sdhdf/factory.py

Composition root: wire the default (h5py) storage adapters to the use cases.

The rest of the package stays hexagonal — application depends on ports, never
on adapters. This module is the single place that knows the h5py backend is the
default for ``sdhdf_3x``.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Reader, Hdf5Writer
from bingo_sdhdf.application.sdhdf import (
    read_sdhdf as _read,
)
from bingo_sdhdf.application.sdhdf import (
    write_sdhdf as _write,
)
from bingo_sdhdf.domain.data_model import SdhdfDocument


def default_reader() -> Hdf5Reader:
    """Return a default :class:`~bingo_sdhdf.ports.storage.StorageReaderPort`
    implementation (h5py backend)."""
    return Hdf5Reader()


def default_writer() -> Hdf5Writer:
    """Return a default :class:`~bingo_sdhdf.ports.storage.StorageWriterPort`
    implementation (h5py backend)."""
    return Hdf5Writer()


def read_sdhdf(path: str | Path, *, lazy: bool = True) -> SdhdfDocument:
    """Read an SDHDF file with the default h5py reader."""
    return _read(path, reader=default_reader(), lazy=lazy)


def write_sdhdf(document: SdhdfDocument, path: str | Path) -> None:
    """Write a domain document with the default h5py writer."""
    _write(document, path, writer=default_writer())
