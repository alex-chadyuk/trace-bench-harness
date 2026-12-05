"""The inventory of saved predictions (plan D7).

The earlier harness recorded no hash of a prediction file in a run record. What it did
track, for a run folder it pushed to its object store, is a manifest of that folder
(`artifacts.json`, `<name>-artifacts.json`, or `artifacts-<name>.json` where two machines'
folders landed side by side): every file with its size and the SHA-256 of its bytes, and
never a location. The inventory reads those manifests from the imported commit.

A prediction file that a manifest names is entered under the hash the earlier harness
recorded, whether or not the import holds the file; a file no manifest names is hashed at
the import, if it is held. The dry run then checks every file against the staging store: a
file a manifest names must be staged under exactly that hash, and a held file must be the
content its manifest names.
"""

from __future__ import annotations

import json
import zlib
from pathlib import Path

MANIFESTS = "*artifacts*.json"
BY_THE_PREDECESSOR = "by the predecessor"
AT_IMPORT = "at import"
TO_FETCH = "to-fetch.json"
_CHUNK = 1 << 20


def manifests(corpus_folder):
    """The tracked manifests under one corpus's results, each with what it names:
    `[(the manifest's path, {a file's path as the run that wrote it recorded it: (sha256,
    bytes)})]`, sorted by path."""
    found = []
    for manifest in sorted(Path(corpus_folder).rglob(MANIFESTS)):
        with open(manifest, encoding="utf-8") as handle:
            document = json.load(handle)
        files = {
            f"{document['run_name']}/{key}": (item["sha256"], item["bytes"])
            for key, item in document["files"].items()
        }
        found.append((manifest, files))
    return found


def named(corpus_folder):
    """Every file the tracked manifests under one corpus's results name: `{the file's path
    as the run that wrote it recorded it: {(sha256, bytes): the manifest's path}}`. A path
    has more than one item when two manifests state different content for it, as they do
    for a run record that two machines each wrote."""
    found = {}
    for manifest, files in manifests(corpus_folder):
        for wrote, stated in files.items():
            found.setdefault(wrote, {}).setdefault(stated, manifest)
    return found


def compressed_bytes(path):
    """The size of a file's bytes after gzip-style compression at the usual level: what a
    prediction file would take in a compressed store."""
    packer = zlib.compressobj(6, zlib.DEFLATED, 31)
    size = 0
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            size += len(packer.compress(chunk))
    return size + len(packer.flush())
