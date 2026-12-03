"""Coordinates, and where a result sits in the record.

Every sub-command addresses its work by the same coordinates:

    scenario · algorithm · benchmark version · rung · variant · conditions · seed · split

*Algorithm* is a roster entry (`floor/bigram/none/frozen`). *Conditions* are shown in full in
the record and stand in paths as a 16-character digest (`tbharness.conditions`).

    record/<scenario>/<benchmark>/<rung>/<variant>/<entry slug>/<digest>/conditions.json
    record/<scenario>/<benchmark>/<rung>/<variant>/<entry slug>/<digest>/seed=<k>/<split>/<stamp>-<sha8>.json

One file per entry. `stamp` is `v0` for an imported entry and a UTC time otherwise; `sha8` is
the first eight hex characters of the content hash of the entry's bytes, so that an edit to a
landed entry shows in the tree.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .errors import Refusal

RECORD = Path("record")
SPLITS = ("val", "test")
IMPORT_STAMP = "v0"
CONDITIONS_FILE = "conditions.json"
FIELDS = ("scenario", "entry", "benchmark", "rung", "variant", "seed", "split")

_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_DIGEST = re.compile(r"[0-9a-f]{16}")
_TIME = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z")
# a stamp never holds a run of twelve digits: the date and the time are kept apart by a letter
_ENTRY_FILE = re.compile(r"(v0|\d{8}T\d{6}Z)-([0-9a-f]{8})\.json")


class CoordinatesRefused(Refusal):
    """Coordinates that cannot name a place in the record."""


@dataclass(frozen=True)
class Coordinates:
    scenario: str
    entry: str
    benchmark: str
    rung: str
    variant: str
    seed: int
    split: str

    def __post_init__(self):
        for field in ("scenario", "benchmark", "rung", "variant"):
            _segment(getattr(self, field), field)
        if not isinstance(self.entry, str) or not self.entry:
            raise CoordinatesRefused(f"entry {self.entry!r} is not a roster entry's name")
        for part in self.entry.split("/"):
            _segment(part, "entry")
            if "__" in part:
                raise CoordinatesRefused(f"entry {self.entry!r}: a name may not hold '__'")
        if type(self.seed) is not int or self.seed < 0:
            raise CoordinatesRefused(f"seed {self.seed!r} is not a non-negative integer")
        if self.split not in SPLITS:
            raise CoordinatesRefused(f"split {self.split!r} is not one of {SPLITS}")

    @classmethod
    def of(cls, document):
        """The coordinates an entry's `coordinates` field holds."""
        if not isinstance(document, dict):
            raise CoordinatesRefused(f"coordinates {document!r} are not an object")
        for field in FIELDS:
            if field not in document:
                raise CoordinatesRefused(f"coordinates are missing {field!r}")
        unknown = sorted(set(document) - set(FIELDS))
        if unknown:
            raise CoordinatesRefused(f"coordinates hold unknown field(s) {unknown}")
        return cls(**document)

    def as_document(self):
        return {field: getattr(self, field) for field in FIELDS}

    def named(self, digest):
        """One line that names these coordinates, for a refusal."""
        return (
            f"{self.scenario} · {self.entry} · {self.benchmark} · {self.rung} · {self.variant} · "
            f"{digest} · seed {self.seed} · {self.split}"
        )


def _segment(value, what):
    if not isinstance(value, str) or not _SEGMENT.fullmatch(value) or value in (".", ".."):
        raise CoordinatesRefused(f"{what} {value!r} cannot be part of a path in the record")
    return value


def entry_slug(entry):
    """A roster entry's name as one path segment: `/` becomes `__`."""
    return entry.replace("/", "__")


def entry_of_slug(slug):
    return slug.replace("__", "/")


def check_digest(digest):
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise CoordinatesRefused(f"{digest!r} is not a 16-character conditions digest")
    return digest


def point_folder(coordinates, digest):
    """The folder of one algorithm under one set of conditions, relative to the checkout."""
    return (
        RECORD
        / coordinates.scenario
        / coordinates.benchmark
        / coordinates.rung
        / coordinates.variant
        / entry_slug(coordinates.entry)
        / check_digest(digest)
    )


def split_folder(coordinates, digest):
    """The folder that holds the entries of one set of coordinates."""
    return point_folder(coordinates, digest) / f"seed={coordinates.seed}" / coordinates.split


def stamp_of(time):
    """A recorded time (`2026-12-02T15:30:00Z`) as a file-name stamp (`20261202T153000Z`)."""
    match = _TIME.fullmatch(time) if isinstance(time, str) else None
    if not match:
        raise CoordinatesRefused(f"{time!r} is not a UTC time written YYYY-MM-DDTHH:MM:SSZ")
    year, month, day, hour, minute, second = match.groups()
    return f"{year}{month}{day}T{hour}{minute}{second}Z"


def is_time(text):
    return isinstance(text, str) and _TIME.fullmatch(text) is not None


def entry_file(stamp, entry_hash):
    """An entry's file name, from its stamp and the content hash of its bytes."""
    name = f"{stamp}-{entry_hash.removeprefix('sha256:')[:8]}.json"
    if not _ENTRY_FILE.fullmatch(name):
        raise CoordinatesRefused(f"{name!r} is not an entry's file name")
    return name


def parse(path):
    """`(coordinates, digest, stamp, sha8)` of an entry's path relative to the checkout."""
    parts = Path(path).parts
    if len(parts) != 10 or parts[0] != RECORD.name:
        raise CoordinatesRefused(f"{path} is not an entry's place in the record")
    _, scenario, benchmark, rung, variant, slug, digest, seed, split, name = parts
    named = _ENTRY_FILE.fullmatch(name)
    if not seed.startswith("seed=") or not seed[5:].isdigit() or not named:
        raise CoordinatesRefused(f"{path} is not an entry's place in the record")
    coordinates = Coordinates(
        scenario, entry_of_slug(slug), benchmark, rung, variant, int(seed[5:]), split
    )
    return coordinates, check_digest(digest), named.group(1), named.group(2)
