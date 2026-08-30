# -*- coding: utf-8 -*-
"""sdhdf_27._selftest

Round-trip smoke test for the legacy line, runnable under **Python 2.7** in
CI (see .github/workflows/ci.yml, job ``legacy-sdhdf-27``). It deliberately
avoids pytest, the modern ``bingo_sdhdf`` package, and every Python-3-only
construct — only the Python 2.7 + 3.x common subset.

Exit code is 0 on success and 1 on failure.
"""

from __future__ import absolute_import, print_function

import os
import sys

import numpy as np

# Make ``sdhdf_27`` importable no matter where this script is invoked from
# (repo root is one level above this file's directory).
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from sdhdf_27 import read_sdhdf, write_sdhdf


def _header():
    """A minimal metadata/primary_header group carrying the version."""
    return {
        "name": "primary_header",
        "sdhdf_class": "sdhdf_metadata",
        "description": "primary header",
        "attributes": {
            "HEADER_DEFINITION_VERSION": {
                "description": "SDHDF header version",
                "unit": "None",
                "value": "4.0",
            }
        },
        "groups": {},
        "datasets": {},
    }


def _history():
    """A minimal table dataset (compound dtype, one row)."""
    return {
        "sdhdf_class": "sdhdf_table",
        "description": "processing history",
        "attributes": {},
        "fields": [("PROCESS", "|S64"), ("DATE", "|S19")],
        "rows": [{"PROCESS": "bingo_acquire", "DATE": "2026-08-30-10:00:00"}],
    }


def _waterfall():
    """A minimal data array with dimension labels."""
    return {
        "sdhdf_class": "sdhdf_waterfall",
        "description": "science data",
        "attributes": {},
        "dtype": "float32",
        "dimension_labels": ["time", "frequency"],
        "data": np.zeros((2, 3), dtype="float32"),
    }


def _tree():
    return {
        "version": "4.0",
        "root": {
            "name": "/",
            "sdhdf_class": "sdhdf_file",
            "description": "selftest root",
            "attributes": {},
            "groups": {
                "metadata": {
                    "name": "metadata",
                    "sdhdf_class": "sdhdf_metadata",
                    "description": "metadata",
                    "attributes": {},
                    "groups": {"primary_header": _header()},
                    "datasets": {"history": _history()},
                },
                "beam_0": {
                    "name": "beam_0",
                    "sdhdf_class": "sdhdf_beam",
                    "description": "beam",
                    "attributes": {},
                    "groups": {
                        "band_0": {
                            "name": "band_0",
                            "sdhdf_class": "sdhdf_band",
                            "description": "band",
                            "attributes": {},
                            "groups": {
                                "astronomy_data": {
                                    "name": "astronomy_data",
                                    "sdhdf_class": "sdhdf_data",
                                    "description": "astronomy data",
                                    "attributes": {},
                                    "groups": {},
                                    "datasets": {"data": _waterfall()},
                                }
                            },
                            "datasets": {},
                        }
                    },
                    "datasets": {},
                },
            },
            "datasets": {},
        },
    }


def _assert(condition, message):
    if not condition:
        print("FAILED: " + message)
        sys.exit(1)


def main():
    tree = _tree()
    path = "_sdhdf27_selftest.hdf"
    write_sdhdf(tree, path)
    reread = read_sdhdf(path)

    _assert(reread["version"] == "4.0", "version round-trip")
    root = reread["root"]
    _assert(root["sdhdf_class"] == "sdhdf_file", "root class")
    history = root["groups"]["metadata"]["datasets"]["history"]
    _assert(history["rows"][0]["PROCESS"] == "bingo_acquire", "table row value")
    data = root["groups"]["beam_0"]["groups"]["band_0"]["groups"]["astronomy_data"]["datasets"]["data"]
    _assert(data["dtype"] == "float32", "array dtype")
    _assert(data["dimension_labels"] == ["time", "frequency"], "dimension labels")
    _assert(data["data"].shape == (2, 3), "array shape")

    print("sdhdf_27 py2.7 selftest OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
