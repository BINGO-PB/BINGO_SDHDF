# -*- coding: utf-8 -*-
"""sdhdf_27

Minimal, frozen-scope SDHDF reader/writer compatible with Python 2.7.

This is the legacy line of BINGO_SDHDF. It is intentionally kept small and
frozen: no type annotations, no f-strings, no dataclasses — only constructs
that run on both Python 2.7 and Python 3.x. It shares the JSON schemas in
``schemas/`` with the modern ``bingo_sdhdf`` package, so both lines stay
interoperable at the file-format level even though the code does not.
"""

from __future__ import absolute_import, print_function

__version__ = "0.1.0"

from sdhdf_27.reader import read_sdhdf
from sdhdf_27.writer import write_sdhdf
