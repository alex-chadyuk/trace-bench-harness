"""The pinned base image and build tool: `isolation/base-image.toml`."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ..errors import Refusal

IMAGE_FILE = Path("isolation") / "base-image.toml"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_HEX64 = re.compile(r"[0-9a-f]{64}")
_IMAGE_FIELDS = ("name", "release", "digest", "shell")
_TOOL_FIELDS = ("version", "url", "sha256")


class ImageRefused(Refusal):
    """The base-image file is faulty."""


@dataclass(frozen=True)
class Image:
    name: str
    release: str
    digest: str
    shell: str

    @property
    def reference(self):
        """The image by digest, as the runtime is asked for it: never by a tag."""
        return f"{self.name}@{self.digest}"


@dataclass(frozen=True)
class Tool:
    version: str
    url: str
    sha256: str


def _table(document, name, fields, where):
    table = document.get(name)
    if not isinstance(table, dict):
        raise ImageRefused(f"{where}: no [{name}] table")
    for field in fields:
        if field not in table:
            raise ImageRefused(f"{where}: {name}.{field} is missing")
        if not isinstance(table[field], str) or not table[field]:
            raise ImageRefused(f"{where}: {name}.{field} is not a non-empty string")
    unknown = sorted(set(table) - set(fields))
    if unknown:
        raise ImageRefused(f"{where}: {name} has unknown field(s) {unknown}")
    return table


def load(root):
    """`(the base image, the build tool)` of the harness checkout at `root`."""
    where = Path(root) / IMAGE_FILE
    with open(where, "rb") as handle:
        document = tomllib.load(handle)
    image = _table(document, "image", _IMAGE_FIELDS, where)
    if not _DIGEST.fullmatch(image["digest"]):
        raise ImageRefused(f"{where}: image.digest is not written sha256:<64 hex characters>")
    if not image["shell"].startswith("/"):
        raise ImageRefused(f"{where}: image.shell is not an absolute path")
    tool = _table(document, "micromamba", _TOOL_FIELDS, where)
    if not _HEX64.fullmatch(tool["sha256"]):
        raise ImageRefused(f"{where}: micromamba.sha256 is not 64 hex characters")
    if not tool["url"].startswith("https://"):
        raise ImageRefused(f"{where}: micromamba.url is not an https address")
    return Image(**image), Tool(**tool)
