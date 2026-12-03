"""The folder backend of the transfer store.

    <root>/sha256/<first two hex characters>/<64 hex characters>

Used by the tests, by a third party who copies the folder between two machines, and as the
staging area of a result that is landed from one machine.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .. import canon
from .store import StagingRefused


class FolderStore:
    def __init__(self, root):
        self.root = Path(root)
        if not self.root.is_dir():
            raise StagingRefused(f"{self.root} is not a folder")

    def _path(self, content_hash):
        if not canon.is_hash(content_hash):
            raise StagingRefused(f"{content_hash!r} is not a content hash")
        digest = content_hash.removeprefix(canon.PREFIX)
        return self.root / "sha256" / digest[:2] / digest

    def put(self, path):
        """Keep a copy of the file at `path`; return `(content hash, size)`."""
        content_hash, size = canon.file_hash(path)
        kept = self._path(content_hash)
        if not kept.exists():
            kept.parent.mkdir(parents=True, exist_ok=True)
            partial = kept.with_name(kept.name + ".partial")
            shutil.copyfile(path, partial)
            os.replace(partial, kept)
        return content_hash, size

    def fetch(self, content_hash):
        """The path of the file kept under `content_hash`, or None. The caller verifies it."""
        kept = self._path(content_hash)
        return kept if kept.is_file() and not kept.is_symlink() else None


class FolderArea(FolderStore):
    """One area of a rendezvous store, as a folder: files by content hash, as above, and
    pointers beside them, `<root>/pointers/<key>.json`."""

    def _pointer(self, key):
        return self.root / "pointers" / f"{key}.json"

    def pointer(self, key):
        """The bytes of the pointer under `key`, or None if nothing was announced there."""
        path = self._pointer(key)
        return path.read_bytes() if path.is_file() and not path.is_symlink() else None

    def announce(self, key, data):
        """Write the pointer under `key`: whole, or not at all."""
        path = self._pointer(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".partial")
        partial.write_bytes(data)
        os.replace(partial, path)


def areas(root, names):
    """The areas of a rendezvous store kept in the folder `root`, which must exist."""
    root = Path(root)
    if not root.is_dir():
        raise StagingRefused(f"{root} is not a folder")
    found = {}
    for name in names:
        (root / name).mkdir(exist_ok=True)
        found[name] = FolderArea(root / name)
    return found
