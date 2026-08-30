# -*- coding: utf-8 -*-
"""sdhdf_27._util

Small helpers shared by the reader and writer.

Deliberately written in a Python 2.7 + 3.x compatible subset (no type
annotations, no f-strings) — this module belongs to the frozen legacy line.
"""

from __future__ import absolute_import, print_function


def decode(value):
    """Decode a possibly-bytes value to text (py2/py3 safe)."""
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return value


def encode(value):
    """Encode a possibly-text value to bytes (py2/py3 safe)."""
    if isinstance(value, bytes):
        return value
    return value.encode("utf-8")
