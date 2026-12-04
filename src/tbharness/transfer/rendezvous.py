"""The rendezvous: how two hosts that must not share a machine pass files to each other.

A run's description is written before the run and names no storage location, so the hosts of
a run meet through a transfer store whose location is given to each of them when it starts
and is recorded nowhere. Files are kept in the store by content hash. Each crossing, a set of
files that one host hands to another, is announced by a pointer written last, under a key made
of the run's identifier, the point and the crossing's name. A pointer holds only the names,
hashes and sizes of the files that cross. A host that waits polls for the key, then fetches
what the pointer names and checks every hash.

The store has three areas, and a host reaches them by the side of the barrier it is on:

    to-method     chosen settings (and, in root-cause ranking, case folders and their export
                  manifests). A truth host writes it; a method host reads it.
    from-method   what a method host sends on: prediction files, step manifests, environment
                  locks. A method host writes it; a truth host reads it.
    results       freezes, sweep tables, scores and proposed entries. A truth host writes it,
                  and whoever lands the result reads it. A method host has no access.

So a method host can fetch nothing that derives from truth except the crossings listed for
`to-method`, whatever it asks for: the freeze and the scores are in an area it is never given.
With the object-store backend the areas are three prefixes, and their separate access is the
store owner's to configure.

A pointer is also what makes a run resumable on another machine: a crossing that has been
announced is done, whoever announced it.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from .. import canon
from ..errors import Refusal
from . import local, objectstore

TO_METHOD, FROM_METHOD, RESULTS = "to-method", "from-method", "results"
AREAS = (TO_METHOD, FROM_METHOD, RESULTS)
METHOD, TRUTH, LANDING = "method", "truth", "landing"
READ, WRITE = "read", "write"
# What a host on each side may do in each area. Writing includes reading.
ACCESS = {
    METHOD: {TO_METHOD: READ, FROM_METHOD: WRITE},
    TRUTH: {TO_METHOD: WRITE, FROM_METHOD: READ, RESULTS: WRITE},
    LANDING: {RESULTS: READ},
}
ITEM_FIELDS = ("what", "name", "hash", "bytes")
_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._=-]*(/[A-Za-z0-9][A-Za-z0-9._=-]*)*")


class RendezvousRefused(Refusal):
    """A crossing is not what it was announced as, or an area is closed to this host."""


class WaitEnded(Exception):
    """A wait for another host passed its cap. Not a fault: the host ends cleanly, and the
    run resumes from the pointers in the store."""

    def __init__(self, area, key, seconds):
        super().__init__(f"nothing was announced under {key} in {area} within {seconds} seconds")
        self.area, self.key, self.seconds = area, key, seconds


def item(what, name, path):
    """One file of a crossing, as its pointer names it."""
    content_hash, size = canon.file_hash(path)
    return {"what": what, "name": name, "hash": content_hash, "bytes": size}


class Rendezvous:
    """A transfer store, as one host sees it. `areas` maps an area's name to its backend;
    `side` is the side of the barrier the host is on, or `LANDING`."""

    def __init__(self, areas, side):
        if side not in ACCESS:
            raise RendezvousRefused(f"{side!r} is not one of {sorted(ACCESS)}")
        self.side = side
        self._areas = {name: areas[name] for name in ACCESS[side]}

    def _area(self, area, need):
        allowed = ACCESS[self.side].get(area)
        if allowed is None or (need == WRITE and allowed != WRITE):
            raise RendezvousRefused(
                f"a {self.side} host does not {need} the {area!r} area of the transfer store"
            )
        return self._areas[area]

    def put(self, area, path):
        return self._area(area, WRITE).put(path)

    def announce(self, area, key, items):
        """Announce a crossing: put nothing here, only name what was put. Announcing again
        what was announced changes nothing; announcing something else under the key is
        refused."""
        if not _KEY.fullmatch(key):
            raise RendezvousRefused(f"{key!r} is not a pointer's key")
        for entry in items:
            if sorted(entry) != sorted(ITEM_FIELDS) or not canon.is_hash(entry["hash"]):
                raise RendezvousRefused(f"{key}: {entry!r} does not name a file by content hash")
        data = canon.canonical({"key": key, "files": list(items)})
        backend = self._area(area, WRITE)
        already = backend.pointer(key)
        if already is not None and already != data:
            raise RendezvousRefused(
                f"{key} in {area} was announced before, with other files; a crossing is "
                "announced once"
            )
        if already is None:
            backend.announce(key, data)

    def pointer(self, area, key):
        """The files announced under `key`, or None if nothing was."""
        data = self._area(area, READ).pointer(key)
        if data is None:
            return None
        document = json.loads(data.decode("utf-8"))
        if not isinstance(document, dict) or document.get("key") != key:
            raise RendezvousRefused(f"the pointer under {key} in {area} is not that key's")
        return document["files"]

    def fetch(self, area, entry, destination):
        """Copy the file a pointer names to `destination`, refusing it unless it has the
        content hash and the size the pointer gives (acceptance scenario 34)."""
        held = self._area(area, READ).fetch(entry["hash"])
        if held is None:
            raise RendezvousRefused(
                f"{entry['name']} ({entry['hash']}) was announced in {area} and is not there"
            )
        found_hash, found_bytes = canon.file_hash(held)
        if found_hash != entry["hash"] or found_bytes != entry["bytes"]:
            raise RendezvousRefused(
                f"{entry['name']}: the file in {area} has content {found_hash}, not the "
                f"{entry['hash']} it was announced with"
            )
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(held, destination)
        return destination

    def wait(self, area, key, longest_seconds, poll_seconds, clock, sleep):
        """The files announced under `key`, polling until they are or the cap has passed."""
        started = clock()
        while True:
            found = self.pointer(area, key)
            if found is not None:
                return found
            left = longest_seconds - (clock() - started)
            if left <= 0:
                raise WaitEnded(area, key, longest_seconds)
            sleep(min(poll_seconds, left))


def open_store(location, side, scratch):
    """The transfer store at `location`, as a host on `side` sees it. A location that names
    an object store is reached through its command-line client, with `scratch` as the local
    folder its files pass through; any other location is a folder."""
    names = tuple(ACCESS[side]) if side in ACCESS else AREAS
    if objectstore.is_location(location):
        return Rendezvous(objectstore.areas(location, names, scratch), side)
    return Rendezvous(local.areas(location, names), side)
