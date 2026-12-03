"""Environment locks: what an environment holds, named by content hash.

A lock is the list of distributions an environment's own interpreter reports
(`importlib.metadata`), one `name==version` line each, sorted. It is not `pip freeze`, which
prints the path a package was built at. Every step's manifest names the environment it ran in
by the content hash of its lock, and the lock itself is kept in the record under
`record/_env/<first 16 hex characters>.txt`.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import canon, coords
from .errors import Refusal

FOLDER = coords.RECORD / "_env"
# Run by the environment's own interpreter.
PROBE = (
    "from importlib import metadata\n"
    "found = {(d.metadata['Name'], d.version) for d in metadata.distributions()}\n"
    "print('\\n'.join(f'{name}=={version}' for name, version in sorted(found)))\n"
)
_LINE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*==[A-Za-z0-9][A-Za-z0-9._+!-]*")


class LockRefused(Refusal):
    """What an interpreter reported is not a list of distributions."""


def written(text):
    """A lock in its written form: one distribution per line, sorted without regard to case,
    a trailing newline. Refused if a line is not `name==version`."""
    lines = sorted({line.strip() for line in text.splitlines() if line.strip()}, key=str.lower)
    if not lines:
        raise LockRefused("the environment reports no distribution")
    for line in lines:
        if not _LINE.fullmatch(line):
            raise LockRefused(f"{line!r} is not a distribution written name==version")
    return "\n".join(lines) + "\n"


def lock_hash(text):
    return canon.content_hash(written(text).encode("utf-8"))


def store(root, text):
    """Keep a lock in the record of the checkout at `root`; return its content hash. A lock
    already kept is left as it is."""
    data = written(text).encode("utf-8")
    name = canon.content_hash(data)
    path = Path(root) / FOLDER / f"{name.removeprefix(canon.PREFIX)[:16]}.txt"
    if path.exists():
        if path.read_bytes() != data:
            raise LockRefused(f"{path} holds another lock under the same name")
        return name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return name
