"""A method's output folder is data.

After a method process has exited, the harness walks its output folder without following any
link, and refuses the step if the folder holds anything but the files its scenario declares: a
symbolic link, a file with a second hard link, a device, a pipe or a socket, a folder, or a
file nobody declared. What remains is hashed and sent on. Nothing in the folder is ever
imported, unpickled or executed by the harness.

The walk is the reason a method process cannot hand the harness a path to follow: a link in
the output folder that pointed at a truth file, or at a credential, would otherwise be read by
whichever step came next, outside the container.
"""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

from .. import canon
from ..errors import Refusal

# What a method process writes, by scenario and by what its entry emits. A scenario's own
# module will own its row once scenarios are plugins.
DECLARED = {
    ("structure", "scores"): ("scores.json",),
    ("structure", "graph"): ("prediction.json",),
}
_CHUNK = 1 << 20


class OutputRefused(Refusal):
    """A method's output folder holds something its scenario does not declare."""


def declared(scenario, emits):
    """The files an entry of this scenario writes."""
    if (scenario, emits) not in DECLARED:
        raise OutputRefused(
            f"no output is declared for scenario {scenario!r} emitting {emits!r}; declared: "
            f"{sorted(DECLARED)}"
        )
    return DECLARED[scenario, emits]


def _hash(path):
    """`(content hash, size)` of a regular file, opened without following a link."""
    handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        digest, size = hashlib.sha256(), 0
        while block := os.read(handle, _CHUNK):
            digest.update(block)
            size += len(block)
    finally:
        os.close(handle)
    return canon.PREFIX + digest.hexdigest(), size


def walk(folder, names):
    """`[[name, content hash, bytes], ...]` of an output folder, sorted by name. Refused,
    naming the first offending item, unless the folder holds exactly the files `names`, each
    a regular file with one link."""
    folder = Path(folder)
    status = os.lstat(folder)
    if not stat.S_ISDIR(status.st_mode):
        raise OutputRefused(f"the output folder {folder.name} is not a folder")
    listing = []
    for item in sorted(os.scandir(folder), key=lambda entry: entry.name):
        status = os.lstat(item.path)
        mode = status.st_mode
        if stat.S_ISLNK(mode):
            raise OutputRefused(f"output {item.name!r} is a symbolic link")
        if stat.S_ISDIR(mode):
            raise OutputRefused(f"output {item.name!r} is a folder, which no scenario declares")
        if not stat.S_ISREG(mode):
            raise OutputRefused(f"output {item.name!r} is a device, a pipe or a socket")
        if status.st_nlink != 1:
            raise OutputRefused(f"output {item.name!r} is a hard-linked file")
        if item.name not in names:
            raise OutputRefused(
                f"output {item.name!r} is not a file the scenario declares {sorted(names)}"
            )
        listing.append([item.name, *_hash(item.path)])
    missing = sorted(set(names) - {row[0] for row in listing})
    if missing:
        raise OutputRefused(f"the method process did not write {missing[0]!r}")
    return listing
