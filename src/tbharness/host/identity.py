"""The host's identifier, and where a step says it ran.

A step manifest names its host by a random identifier, never by a host name: the record is
public, and the identifier is all that landing needs to see that a method step and a
truth-reading step of one corpus did not share a machine (plan reading R16). The identifier is
written once, beside the marks, and lasts as long as they do.
"""

from __future__ import annotations

import os
import re
import secrets

from .. import manifest
from .marks import HostRefused

HOST_ID_FILE = "host-id"
_HOST_ID = re.compile(r"host-[0-9a-f]{32}")


def host_id(marks):
    """This host's identifier; created, exclusively, the first time it is asked for."""
    path = marks.require_folder() / HOST_ID_FILE
    try:
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
    except FileExistsError:
        pass
    else:
        try:
            os.write(handle, f"host-{secrets.token_hex(16)}\n".encode("ascii"))
            os.fsync(handle)
        finally:
            os.close(handle)
    found = path.read_text(encoding="ascii").strip()
    if not _HOST_ID.fullmatch(found):
        raise HostRefused(f"{path} does not hold a host identifier")
    return found


def place(text):
    """Where a step ran, as its manifest states it: `replica:<name>` or `off cloud`."""
    if not manifest.is_place(text, imported=False):
        raise HostRefused(
            f"{text!r} does not say where a step ran: replica:<name>, or {manifest.OFF_CLOUD!r}"
        )
    return text


def facts(marks, corpus, where):
    """The `host` field of a step's manifest: the identifier, the place, and the two marks as
    they stand now. Read it at the step's start, under the lock."""
    return {
        "id": host_id(marks),
        "place": place(where),
        "holds_truth": marks.holds_truth(corpus),
        "ran_method": marks.ran_method(corpus),
    }
