"""The entries of one split folder, as a chain, and which of them is current.

The entries at one set of coordinates sit in one folder (`coords.split_folder`) and form one
chain: each names the entry it supersedes by content hash, and the entry that nothing
supersedes is *current*. Two entries that differ only in their conditions sit in different
folders, are both current, and neither supersedes the other (acceptance scenario 22).

This is the part of the record that a plan reads, to say what has landed at a point, and it
knows nothing of plans. Landing (`store`) reads the plan an entry names, so it sits above
both.
"""

from __future__ import annotations

import json
from pathlib import Path

from .. import coords
from ..errors import Refusal
from . import formats


class LandingRefused(Refusal):
    """A result may not land where and as it was proposed."""


def read(path):
    data = Path(path).read_bytes()
    return data, json.loads(data.decode("utf-8"))


def chain(entries, where):
    """The entries of one folder, oldest first. Refused, naming the coordinates, unless they
    form one chain: one entry that supersedes nothing, and each other entry superseding a
    different one of them."""
    if not entries:
        return []
    by_hash = {entry.hash: entry for entry in entries}
    successors = {}
    for entry in entries:
        if entry.supersedes is None:
            continue
        if entry.supersedes not in by_hash:
            raise LandingRefused(
                f"{where}: {entry.file_name} supersedes {entry.supersedes}, which is not an "
                "entry at these coordinates"
            )
        if entry.supersedes in successors:
            raise LandingRefused(
                f"{where}: {successors[entry.supersedes].file_name} and {entry.file_name} both "
                f"supersede {by_hash[entry.supersedes].file_name}; an entry has one successor"
            )
        successors[entry.supersedes] = entry
    first = [entry for entry in entries if entry.supersedes is None]
    heads = [entry for entry in entries if entry.hash not in successors]
    if len(first) != 1 or len(heads) != 1:
        names = sorted(entry.file_name for entry in (heads if len(heads) != 1 else first))
        raise LandingRefused(
            f"{where}: {len(heads)} current entries ({', '.join(names)}); one set of "
            "coordinates has one"
        )
    ordered = [first[0]]
    while ordered[-1].hash in successors:
        ordered.append(successors[ordered[-1].hash])
    if len(ordered) != len(entries):
        raise LandingRefused(f"{where}: the entries do not form one chain")
    return ordered


def folder_entries(root, folder):
    """`[(document, entry)]` for the entry files in one split folder."""
    found = []
    for path in sorted((Path(root) / folder).glob("*.json")):
        _, document = read(path)
        found.append((document, formats.read(document, str(folder / path.name))))
    return found


def ordered(root, coordinates, digest):
    """The entries that have landed at these coordinates, oldest first: one chain."""
    folder = coords.split_folder(coordinates, digest)
    entries = [entry for _, entry in folder_entries(root, folder)]
    return chain(entries, coordinates.named(digest))


def current(root, coordinates, digest):
    """The current entry at these coordinates, or None if none has landed."""
    landed = ordered(root, coordinates, digest)
    return landed[-1] if landed else None
