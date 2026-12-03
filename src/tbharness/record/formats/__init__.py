"""One reader per entry format.

A module `f<N>.py` here reads entry format N. It exposes `FORMAT`, `SCHEMA`, `SCHEMA_FILES`,
`check(document, what)` (refuse a document that is not a complete, consistent entry of that
format, naming the fault) and `read(document, what)` (the `Entry` it stands for). Readers are
found by scanning this package, so a new format adds a module and a schema file and edits
neither an existing reader nor an existing schema.
"""

from __future__ import annotations

import importlib
import pkgutil
import re

from ..entry import format_of
from ..schema import EntryRefused

_READER = re.compile(r"f\d+")


def readers():
    """`{format number: reader module}` for every format this harness can read."""
    found = {}
    for info in pkgutil.iter_modules(__path__):
        if _READER.fullmatch(info.name):
            module = importlib.import_module(f"{__name__}.{info.name}")
            found[module.FORMAT] = module
    return found


def reader(document, what):
    """The reader of the format a document states."""
    stated = format_of(document, what)
    known = readers()
    if stated not in known:
        raise EntryRefused(f"{what} states format {stated}; this harness reads {sorted(known)}")
    return known[stated]


def read(document, what):
    return reader(document, what).read(document, what)
