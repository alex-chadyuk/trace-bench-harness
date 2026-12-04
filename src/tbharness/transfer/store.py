"""The staging check, over any content-addressed store.

A store is anything with two methods: `put(path)`, which keeps a file and returns
`(content hash, size)`, and `fetch(content_hash)`, which returns the path of a local copy of
the file kept under that hash, or None if it holds none. `transfer.local.FolderStore` is the
folder backend, and `transfer.objectstore.ObjectArea` the object-store one. A store with
areas and pointers, through which the hosts of a run pass files to each other, is
`transfer.rendezvous`.
"""

from __future__ import annotations

import copy

from .. import canon
from ..errors import Refusal


class StagingRefused(Refusal):
    """A file an entry names is not staged, or is not the file the entry names."""


def verify(store, name, expected_hash, expected_bytes):
    """Fetch the file kept under `expected_hash`, hash it again, and refuse unless it is that
    file, of that size. `name` is what the entry calls the file."""
    held = store.fetch(expected_hash)
    if held is None:
        raise StagingRefused(f"{name} ({expected_hash}) is not staged")
    found_hash, found_bytes = canon.file_hash(held)
    if found_hash != expected_hash:
        raise StagingRefused(
            f"{name}: the staged file's content is {found_hash}, not the {expected_hash} the "
            "entry names"
        )
    if found_bytes != expected_bytes:
        raise StagingRefused(
            f"{name}: the staged file is {found_bytes} bytes, the entry says {expected_bytes}"
        )


def stage(document, store, now):
    """A copy of a proposed entry in which every prediction file it holds has been checked in
    the store and carries a receipt (`{"checked": now}`).

    Only well-formed items are touched (`{"hash": ..., "bytes": ...}`); anything else is left
    for the format's own check to refuse. A receipt already present is replaced: a receipt is
    written by this check and by nothing else."""
    staged = copy.deepcopy(document)
    predictions = staged.get("predictions") if isinstance(staged, dict) else None
    if not isinstance(predictions, dict):
        return staged
    for name in sorted(predictions):
        item = predictions[name]
        if not isinstance(item, dict) or not canon.is_hash(item.get("hash")):
            continue
        if type(item.get("bytes")) is not int:
            continue
        verify(store, f"predictions.{name}", item["hash"], item["bytes"])
        item["receipt"] = {"checked": now}
    return staged


def without_receipts(document):
    """The canonical bytes of an entry with its staging receipts removed: what two landings of
    one result share. Bytes, so that the comparison is of what is written (1 is not 1.0)."""
    stripped = copy.deepcopy(document)
    for item in stripped.get("predictions", {}).values():
        if isinstance(item, dict):
            item.pop("receipt", None)
    return canon.canonical(stripped)
