# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench (MIT) -- see NOTICE
# Adapted from alex-chadyuk/trace-cmi-bench@f54776a (MIT) -- see NOTICE
"""The object-store backend of the transfer store.

    <location>/<area>/sha256/<first two hex characters>/<64 hex characters>
    <location>/<area>/pointers/<key>.json

It shells out to the object store's command-line client, as the earlier harness's
`artifacts.py` did, so the core gains no dependency. The location is given on the command
line of the step that needs it and is written nowhere: not in a description, a manifest, a
pointer or an entry. Whose credentials the client uses, and which of the three areas they
open, is the host's set-up and the store owner's; nothing here names a profile or a key.

A file is copied down into a scratch folder and handed on as a local path. The caller hashes
it again (`transfer.rendezvous.Rendezvous.fetch`), so the store is trusted for nothing.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .. import canon
from .store import StagingRefused

SCHEME = "s3://"
EXECUTABLE = "aws"
_SECONDS = 3600


def is_location(location):
    return str(location).startswith(SCHEME)


class ObjectArea:
    """One area of a rendezvous store, under one prefix of an object store."""

    executable = EXECUTABLE

    def __init__(self, prefix, scratch):
        self.prefix = str(prefix).rstrip("/")
        self.scratch = Path(scratch)

    def _client(self, *arguments):
        try:
            return subprocess.run(
                [self.executable, "s3", *arguments],
                check=False,
                capture_output=True,
                text=True,
                timeout=_SECONDS,
            )
        except FileNotFoundError:
            raise StagingRefused(
                f"the object store's client, {self.executable!r}, was not found on the path"
            ) from None

    def _checked(self, *arguments):
        done = self._client(*arguments)
        if done.returncode != 0:
            # the location is not repeated: this message may reach a public log
            raise StagingRefused(
                f"the object store's client failed ({arguments[0]}, exit status "
                f"{done.returncode}): {done.stderr.strip()[-300:]}"
            )

    def _exists(self, remote):
        """Whether an object is there. The client's listing ends with status 1 and no
        message when nothing matches; anything else that is not success is a failure."""
        done = self._client("ls", remote)
        if done.returncode == 0:
            return any(
                line.split()[-1:] == [remote.rsplit("/", 1)[-1]]
                for line in done.stdout.splitlines()
            )
        if done.returncode == 1 and not done.stderr.strip():
            return False
        raise StagingRefused(
            f"the object store's client failed (ls, exit status {done.returncode}): "
            f"{done.stderr.strip()[-300:]}"
        )

    def _object(self, content_hash):
        if not canon.is_hash(content_hash):
            raise StagingRefused(f"{content_hash!r} is not a content hash")
        digest = content_hash.removeprefix(canon.PREFIX)
        return f"sha256/{digest[:2]}/{digest}"

    def _down(self, relative):
        local = self.scratch / relative
        local.parent.mkdir(parents=True, exist_ok=True)
        self._checked("cp", f"{self.prefix}/{relative}", str(local), "--no-progress")
        return local

    def put(self, path):
        content_hash, size = canon.file_hash(path)
        self._checked(
            "cp", str(path), f"{self.prefix}/{self._object(content_hash)}", "--no-progress"
        )
        return content_hash, size

    def fetch(self, content_hash):
        relative = self._object(content_hash)
        return self._down(relative) if self._exists(f"{self.prefix}/{relative}") else None

    def pointer(self, key):
        relative = f"pointers/{key}.json"
        if not self._exists(f"{self.prefix}/{relative}"):
            return None
        return self._down(relative).read_bytes()

    def announce(self, key, data):
        local = self.scratch / "announcing" / f"{key}.json"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(data)
        self._checked("cp", str(local), f"{self.prefix}/pointers/{key}.json", "--no-progress")


def areas(location, names, scratch):
    """The named areas of the rendezvous store at an object-store location."""
    prefix = str(location).rstrip("/")
    return {name: ObjectArea(f"{prefix}/{name}", Path(scratch) / name) for name in names}
