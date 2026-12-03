"""The written forms: canonical JSON, content hashes, folder hashes.

Everything the record addresses by content is addressed through this module, and nothing here
may change once entries have landed: a different byte anywhere changes every hash and every
conditions digest after it. `tests/data/canonical-vectors.json` holds inputs with their
expected bytes and hashes, and a test fails if that file changes.

- **Canonical JSON** is `json.dumps(value, sort_keys=True, separators=(",", ":"),
  ensure_ascii=False, allow_nan=False)` encoded as UTF-8: sorted keys, no spaces, Python's
  shortest round-trip form for floats. A value is first coerced to its declared type where it
  has one (`coerce`), so that 1 and 1.0 cannot stand for one setting under two digests.
- **A content hash** is the SHA-256 of raw bytes, written `sha256:<64 lowercase hex>`. The
  earlier harness and the benchmark's corpus manifests use the same hash without the prefix,
  so a hash they recorded carries over unchanged in value.
- **A folder hash** is the content hash of the canonical JSON of `[[relative path, content
  hash, bytes], ...]`, sorted by path.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path

from .errors import Refusal

PREFIX = "sha256:"
_HASH = re.compile(r"sha256:[0-9a-f]{64}")
_LIST_KIND = re.compile(r"list\[(.+)\]")
_CHUNK = 1 << 20


class CanonRefused(Refusal):
    """A value has no canonical form, or a file is not the one its hash names."""


def _check(value, where):
    """Refuse anything `json.dumps` would write in a form that is not one value's one form."""
    if value is None or isinstance(value, bool | int | str):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CanonRefused(f"{where}: {value!r} is not a finite number")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _check(item, f"{where}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonRefused(f"{where}: key {key!r} is not a string")
            _check(item, f"{where}.{key}")
        return
    raise CanonRefused(f"{where}: {value!r} ({type(value).__name__}) has no canonical form")


def canonical_text(value):
    _check(value, "value")
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def canonical(value):
    """The canonical bytes of a JSON value."""
    return canonical_text(value).encode("utf-8")


def content_hash(data):
    """The content hash of raw bytes."""
    return PREFIX + hashlib.sha256(data).hexdigest()


def hash_of(value):
    """The content hash of a JSON value's canonical bytes."""
    return content_hash(canonical(value))


def is_hash(text):
    return isinstance(text, str) and _HASH.fullmatch(text) is not None


def from_hex(digest):
    """A hash the earlier harness or a corpus manifest recorded (64 hex characters), in this
    harness's written form. The value is unchanged."""
    named = PREFIX + str(digest).lower()
    if not is_hash(named):
        raise CanonRefused(f"{digest!r} is not a SHA-256 digest of 64 hex characters")
    return named


def file_hash(path):
    """`(content hash, size in bytes)` of a file."""
    digest, size = hashlib.sha256(), 0
    with open(path, "rb") as handle:
        while block := handle.read(_CHUNK):
            digest.update(block)
            size += len(block)
    return PREFIX + digest.hexdigest(), size


def read_verified(path, expected):
    """The bytes of a file, refused unless their content hash is `expected`. Every read of a
    file that one step wrote and another reads goes through here (acceptance scenario 34)."""
    with open(path, "rb") as handle:
        data = handle.read()
    found = content_hash(data)
    if found != expected:
        raise CanonRefused(f"{path}: content is {found}, not the {expected} it is named by")
    return data


def folder_listing(folder):
    """`[[relative path, content hash, bytes], ...]` of every file under `folder`, sorted by
    path. Paths use `/`. A link, or anything that is not a regular file or a folder, is
    refused: a folder's hash covers what is in it, and a link is not."""
    folder = Path(folder)
    if not folder.is_dir() or folder.is_symlink():
        raise CanonRefused(f"{folder} is not a folder")
    listing = []
    for current, folders, files in os.walk(folder, followlinks=False):
        for name in sorted([*folders, *files]):
            path = Path(current) / name
            relative = path.relative_to(folder).as_posix()
            if path.is_symlink():
                raise CanonRefused(f"{folder}: {relative} is a link")
            if path.is_dir():
                continue
            if not path.is_file():
                raise CanonRefused(f"{folder}: {relative} is not a regular file")
            listing.append([relative, *file_hash(path)])
    return sorted(listing, key=lambda row: row[0])


def folder_hash(folder):
    return hash_of(folder_listing(folder))


def coerce(value, kind, where):
    """`value` as its declared type `kind`: `str`, `int`, `float`, `bool`, or `list[<kind>]`.

    The one conversion made is a whole number given for a `float`, which becomes that float
    (and -0.0 becomes 0.0), so that a setting has one written form. Anything else that is not
    already of the declared type is refused, naming it."""
    listed = _LIST_KIND.fullmatch(kind)
    if listed:
        if not isinstance(value, list):
            raise CanonRefused(f"{where}: {value!r} is not a list, declared {kind}")
        return [coerce(item, listed.group(1), f"{where}[{i}]") for i, item in enumerate(value)]
    if kind == "str" and isinstance(value, str):
        return value
    if kind == "bool" and isinstance(value, bool):
        return value
    if kind == "int" and isinstance(value, int) and not isinstance(value, bool):
        return value
    if kind == "float" and isinstance(value, int | float) and not isinstance(value, bool):
        number = float(value)
        if not math.isfinite(number) or (isinstance(value, int) and int(number) != value):
            raise CanonRefused(f"{where}: {value!r} is not a finite float")
        return number + 0.0  # -0.0 + 0.0 is 0.0
    if kind not in ("str", "bool", "int", "float"):
        raise CanonRefused(f"{where}: declared type {kind!r} is not known")
    raise CanonRefused(f"{where}: {value!r} is not of its declared type {kind}")
