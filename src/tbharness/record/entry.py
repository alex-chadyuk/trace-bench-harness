"""The entry as the harness works with it, whatever format it was written in.

Each entry format has a reader (`record/formats/`). A reader checks a document against its
format and returns an `Entry`: the current in-memory form, the same for every format. A field
the format did not carry comes back as `NOT_RECORDED`. No reader supplies a value in its
place, and `NOT_RECORDED` has no canonical form, so it can be shown but never written into
the record.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import canon, coords
from .schema import EntryRefused


class _NotRecorded:
    """The value of a field that an entry's format did not carry."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self):
        return "not recorded"

    def __bool__(self):
        return False


NOT_RECORDED = _NotRecorded()


@dataclass(frozen=True)
class Entry:
    """One result, read from the record.

    Fields that every format carries are plain values. The rest are objects in the shape the
    current format gives them, in which anything an older format did not carry is
    `NOT_RECORDED`."""

    format: int
    hash: str  # the content hash of the entry's bytes; its identity, and what `supersedes` names
    coordinates: coords.Coordinates
    conditions: dict
    conditions_digest: str
    versions: dict
    plan: object
    freeze: object  # None where the entry has none (a validation read)
    test_read_started: object
    budget: dict
    compute: dict
    steps: list
    predictions: dict
    scores: dict
    supersedes: object  # the hash of the entry this one supersedes, or None
    extra: dict  # what only this entry's format carries

    @property
    def stamp(self):
        """The first part of the entry's file name: when its last step ended, or `v0`."""
        return self.extra["stamp"]

    @property
    def file_name(self):
        return coords.entry_file(self.stamp, self.hash)


def format_of(document, what):
    """The format an entry states. An entry that states none is refused, naming it
    (acceptance scenario 35)."""
    if not isinstance(document, dict):
        raise EntryRefused(f"{what} is not a JSON object")
    if "format" not in document:
        raise EntryRefused(f"{what} states no format")
    stated = document["format"]
    if type(stated) is not int:
        raise EntryRefused(f"{what} states format {stated!r}, which is not a format number")
    return stated


def entry_hash(document):
    return canon.hash_of(document)
