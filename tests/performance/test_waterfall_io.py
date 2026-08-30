"""tests/performance/test_waterfall_io.py

Performance regression tests: large waterfall arrays, chunked I/O on disk, and
memory-bounded lazy reads. Thresholds are deliberately generous so they catch
pathological regressions without flaking on slow CI machines.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf.adapters.hdf5_h5py import Hdf5Writer
from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.domain.data_model import DatasetNode, LazyDataset
from bingo_sdhdf.factory import default_schema_repository, read_sdhdf

pytestmark = pytest.mark.performance


def _write_large_waterfall(path: Path, channels: int, bins: int) -> Path:
    """Write a synthetic SDHDF file whose waterfall payload is
    ``1 x 1 x channels x bins`` float32."""
    builder = SdhdfBuilder(default_schema_repository(), "bingo-1.0")
    builder.fill_defaults()
    builder._materialize_arrays()  # give flags/weights/frequency real dtypes+shapes
    data = builder.document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(data, DatasetNode)
    payload = np.arange(1, 1 + channels * bins, dtype=np.float32).reshape(1, 1, channels, bins)
    data.data = payload
    data.shape = payload.shape
    Hdf5Writer().write(builder.document, path)
    return path


def test_large_waterfall_roundtrip(tmp_path: Path) -> None:
    path = _write_large_waterfall(tmp_path / "large.hdf", channels=2048, bins=2048)
    document = read_sdhdf(path, lazy=False)
    data = document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(data, DatasetNode)
    assert data.dtype == "float32"
    assert data.shape == (1, 1, 2048, 2048)
    assert data.data is not None
    assert data.data[0, 0, 0, 0] == 1.0
    assert data.data[0, 0, -1, -1] == 2048 * 2048


def _write_chunked_minimal_sdhdf(path: Path) -> None:
    """A minimal SDHDF file whose waterfall dataset uses chunked storage (as a
    production telescope backend would)."""
    payload = np.arange(1, 1 + 2048 * 2048, dtype=np.float32).reshape(1, 1, 2048, 2048)

    def triplet(h5obj, name: str, description: str, unit: str, value: str) -> None:
        dtype = np.dtype(
            [
                ("description", f"S{len(description)}"),
                ("unit", f"S{len(unit)}"),
                ("default", f"S{len(value)}"),
            ]
        )
        h5obj.attrs[name] = np.array([(description, unit, value)], dtype=dtype)

    with h5py.File(path, "w") as f:
        triplet(f, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_file")
        triplet(f, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "root")
        beam = f.create_group("beam_0")
        triplet(beam, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_beam")
        triplet(beam, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "beam")
        band = beam.create_group("band_0")
        triplet(band, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_band")
        triplet(band, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "band")
        astro = band.create_group("astronomy_data")
        triplet(astro, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_data")
        triplet(astro, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "astronomy")
        data = astro.create_dataset("data", data=payload, chunks=(1, 1, 256, 256))
        triplet(data, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_waterfall")
        triplet(data, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "data")
        metadata = f.create_group("metadata")
        triplet(metadata, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        triplet(metadata, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "metadata")
        header = metadata.create_group("primary_header")
        triplet(header, "SDHDF_CLASS", "SDHDF class name", "None", "sdhdf_metadata")
        triplet(header, "SDHDF_DESCRIPTION", "SDHDF object description", "None", "primary")
        triplet(header, "HEADER_DEFINITION_VERSION", "header version", "None", "4.0")
    return path


def test_reader_handles_chunked_datasets(tmp_path: Path) -> None:
    path = _write_chunked_minimal_sdhdf(tmp_path / "chunked.hdf")
    with h5py.File(path, "r") as f:
        ds = f["beam_0/band_0/astronomy_data/data"]
        assert ds.chunks is not None
    document = read_sdhdf(path, lazy=False)
    data = document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(data, DatasetNode)
    assert data.dtype == "float32"
    assert data.shape == (1, 1, 2048, 2048)
    assert data.data is not None
    assert data.data[0, 0, 0, 0] == 1.0
    assert data.data[0, 0, -1, -1] == 2048 * 2048


def test_lazy_read_is_memory_bounded(tmp_path: Path) -> None:
    import tracemalloc

    path = _write_large_waterfall(tmp_path / "big.hdf", channels=4096, bins=4096)

    tracemalloc.start()
    eager = read_sdhdf(path, lazy=False)
    eager_peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    tracemalloc.start()
    lazy = read_sdhdf(path, lazy=True)
    lazy_peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    # the eager read materializes the 64 MB payload; the lazy read must not
    assert lazy_peak < eager_peak

    lazy_data = lazy.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(lazy_data.data, LazyDataset)
    eager_data = eager.find("beam_0/band_0/astronomy_data/data")
    assert eager_data.data is not None
    np.testing.assert_array_equal(lazy_data.data.load(), eager_data.data)


def test_large_roundtrip_within_time_budget(tmp_path: Path) -> None:
    import time

    start = time.perf_counter()
    path = _write_large_waterfall(tmp_path / "timed.hdf", channels=2048, bins=2048)
    document = read_sdhdf(path, lazy=False)
    elapsed = time.perf_counter() - start
    assert elapsed < 30, f"large round-trip took {elapsed:.1f}s"
    assert document.version == "4.0"
