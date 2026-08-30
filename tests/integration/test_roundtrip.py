"""tests/integration/test_roundtrip.py

Integration test: read the canonical template
(``refs/sdhdf_template_v4.0.hdf``), write it back, and verify structural,
metadata, dimension-scale, and payload fidelity.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
import pytest

from bingo_sdhdf.factory import read_sdhdf, write_sdhdf


def _paths(path: Path) -> list[str]:
    with h5py.File(path, "r") as f:
        names: list[str] = []
        f.visit(names.append)
        return names


def _compare_object(
    expected: h5py.Group | h5py.Dataset, actual: h5py.Group | h5py.Dataset
) -> list[str]:
    problems: list[str] = []
    for key in sorted(expected.attrs.keys()):
        if key not in actual.attrs:
            problems.append(f"missing attribute {key!r}")
    for key in sorted(actual.attrs.keys()):
        if key not in expected.attrs:
            problems.append(f"unexpected attribute {key!r}")

    if not isinstance(expected, h5py.Dataset):
        return problems

    for index in range(max(len(expected.dims), len(actual.dims))):
        if expected.dims[index].label != actual.dims[index].label:
            problems.append(
                f"dimension {index} label {expected.dims[index].label!r} != "
                f"{actual.dims[index].label!r}"
            )
        if len(list(expected.dims[index].keys())) != len(list(actual.dims[index].keys())):
            problems.append(
                f"dimension {index} has {len(list(expected.dims[index].keys()))} "
                f"scales, got {len(list(actual.dims[index].keys()))}"
            )

    if expected.dtype != actual.dtype:
        problems.append(f"dtype {expected.dtype} != {actual.dtype}")
    if expected.shape != actual.shape:
        problems.append(f"shape {expected.shape} != {actual.shape}")
    if not np.array_equal(expected[...], actual[...]):
        problems.append("payload differs")

    for key in sorted(expected.attrs.keys()):
        expected_value = expected.attrs[key]
        actual_value = actual.attrs[key]
        if hasattr(expected_value, "dtype") and expected_value.dtype.names:
            for field in expected_value.dtype.names:
                if str(expected_value[0][field]) != str(actual_value[0][field]):
                    problems.append(
                        f"attribute {key!r}.{field}: "
                        f"{expected_value[0][field]!r} != {actual_value[0][field]!r}"
                    )
        elif str(expected_value) != str(actual_value):
            problems.append(f"attribute {key!r} value differs")
    return problems


def _assert_fidelity(reference: Path, roundtrip: Path) -> None:
    expected_paths = _paths(reference)
    assert _paths(roundtrip) == expected_paths

    with h5py.File(reference, "r") as expected_file, h5py.File(roundtrip, "r") as actual_file:
        for path in expected_paths:
            problems = _compare_object(expected_file[path], actual_file[path])
            assert not problems, f"{path}: {problems}"


def test_roundtrip_template_preserves_everything(template_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "roundtrip.hdf"
    document = read_sdhdf(template_path, lazy=False)
    write_sdhdf(document, output)
    _assert_fidelity(template_path, output)


def test_roundtrip_lazy_document_materializes_on_write(template_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "lazy_roundtrip.hdf"
    document = read_sdhdf(template_path, lazy=True)
    write_sdhdf(document, output)
    _assert_fidelity(template_path, output)


def test_roundtrip_twice_is_stable(template_path: Path, tmp_path: Path) -> None:
    first = tmp_path / "first.hdf"
    second = tmp_path / "second.hdf"
    write_sdhdf(read_sdhdf(template_path, lazy=False), first)
    write_sdhdf(read_sdhdf(first, lazy=False), second)
    _assert_fidelity(first, second)
    _assert_fidelity(template_path, second)


@pytest.mark.parametrize(
    "path",
    [
        "beam_0/band_0/astronomy_data/data",
        "beam_0/band_0/astronomy_data/frequency",
        "beam_0/metadata/band_parameters",
        "metadata/primary_header",
    ],
)
def test_roundtrip_key_nodes_reachable(template_path: Path, tmp_path: Path, path: str) -> None:
    output = tmp_path / "roundtrip.hdf"
    write_sdhdf(read_sdhdf(template_path, lazy=False), output)
    with h5py.File(output, "r") as f:
        assert path in f
