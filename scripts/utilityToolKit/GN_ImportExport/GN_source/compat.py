# -*- coding: utf-8 -*-
"""Small Python 2 / 3 compatibility helpers for GN tools."""

try:
    string_types = (basestring,)
except NameError:
    string_types = (str,)


def to_text(value):
    """Return text (unicode on py2, str on py3) from str/bytes."""
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return value
