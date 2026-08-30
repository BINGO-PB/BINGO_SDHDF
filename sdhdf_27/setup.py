# -*- coding: utf-8 -*-
"""setup.py for the sdhdf_27 legacy line.

This is a classic setuptools setup (installable with Python 2.7's pip). It is
kept separate from the modern PEP 621 ``pyproject.toml`` packaging of
``bingo_sdhdf``, which requires Python >= 3.10.
"""

from setuptools import setup

setup(
    name="sdhdf-27",
    version="0.1.0",
    description="Frozen, Python 2.7-compatible SDHDF reader/writer (legacy "
    "line of BINGO_SDHDF).",
    packages=["sdhdf_27"],
    install_requires=["h5py>=2.7", "numpy"],
    python_requires=">=2.7",
)
