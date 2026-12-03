"""The two marks a host carries for a corpus: *holds truth* and *has run a method*.

A host is marked as holding truth for a corpus before any of that truth is fetched to it, and
as having run a method for a corpus when its first method process is about to start. Neither
mark is ever removed, and this module has no function that removes one. The launcher refuses a
method on a host that holds truth for its corpus; the truth door refuses truth to a host that
has run a method for it (`tbharness.launch`, `tbharness.corpus.fetch`).

The marks live in one machine-wide folder, outside every checkout and every cache, so that
deleting either leaves them, and outside every folder a method container is given. Its path is
fixed here, per operating system. No argument and no environment variable moves it; the tests
reach the marks through a `Marks` object they build on a scratch folder, and no sub-command
can. The folder is created once, by hand or at boot, and never by the harness: a folder that
came back empty by itself would be a host with no marks.

A mark is a small file, created exclusively and flushed to disk before the call returns. A
corpus is named by its dataset and path (`tbharness.corpus.Corpus.name`), so a mark covers
every revision of the dataset and both grains. Every check-then-set goes through `lock`, an
exclusive lock on the folder, so that a launch and a truth fetch on one host cannot both pass.

The marks are a check on procedure, not proof: the machine's administrator can delete the
folder, and truth copied to a host by hand leaves no mark (`tbh host declare-truth` is for
that case). What they add is that the harness itself cannot cross the barrier by mistake.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

from .. import canon
from ..errors import Refusal

HOLDS_TRUTH = "holds-truth"
RAN_METHOD = "ran-method"
KINDS = (HOLDS_TRUTH, RAN_METHOD)
LOCK_FILE = "lock"


class HostRefused(Refusal):
    """This host cannot do what was asked for this corpus, or cannot keep marks at all."""


def fixed_root():
    """The marks folder of this machine. Fixed in code, per operating system."""
    if sys.platform.startswith("linux"):
        return Path("/var", "lib", "tbharness", "marks")
    if sys.platform == "darwin":
        return Path("/Users", "Shared", "tbharness", "marks")
    raise HostRefused(f"no marks folder is defined for the operating system {sys.platform!r}")


class Marks:
    """The marks kept in one folder. `of_this_host()` is the only one a sub-command uses."""

    def __init__(self, root):
        self.root = Path(root)
        self._held = False

    def require_folder(self):
        """Refuse a host whose marks folder is missing, a link, or not writable by this user."""
        if self.root.is_symlink() or not self.root.is_dir():
            raise HostRefused(
                f"the marks folder {self.root} does not exist. It is created once per machine, "
                f"by an administrator, and owned by the user that runs the harness: "
                f"sudo install -d -o <user> -m 0755 {self.root}"
            )
        if not os.access(self.root, os.W_OK | os.X_OK):
            raise HostRefused(f"the marks folder {self.root} is not writable by this user")
        return self.root

    def _path(self, kind, corpus):
        if kind not in KINDS:
            raise ValueError(f"{kind!r} is not a kind of mark")
        digest = hashlib.sha256(corpus.encode("utf-8")).hexdigest()
        return self.root / f"{kind}-{digest}.json"

    def is_set(self, kind, corpus):
        """Whether the mark exists. A mark that cannot be read is still a mark."""
        self.require_folder()
        return os.path.lexists(self._path(kind, corpus))

    def holds_truth(self, corpus):
        return self.is_set(HOLDS_TRUTH, corpus)

    def ran_method(self, corpus):
        return self.is_set(RAN_METHOD, corpus)

    @contextmanager
    def lock(self):
        """Hold the folder's exclusive lock. A second process, or a second holder in this one,
        waits until it is released."""
        self.require_folder()
        handle = os.open(self.root / LOCK_FILE, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX)
            self._held = True
            try:
                yield self
            finally:
                self._held = False
                fcntl.flock(handle, fcntl.LOCK_UN)
        finally:
            os.close(handle)

    def set(self, kind, corpus, how, now):
        """Set a mark, under the lock. Returns True if this call created it, False if it was
        already there. The file and its folder are flushed to disk before the call returns."""
        if not self._held:
            raise RuntimeError("a mark is set under the folder's lock (Marks.lock)")
        path = self._path(kind, corpus)
        record = canon.canonical({"mark": kind, "corpus": corpus, "how": how, "set": now})
        try:
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
        except FileExistsError:
            return False
        try:
            os.write(handle, record)
            os.fsync(handle)
        finally:
            os.close(handle)
        folder = os.open(self.root, os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)
        return True

    def listing(self):
        """Every mark in the folder, as `{mark, corpus, how, set}` records sorted by corpus
        and kind. A mark whose file cannot be read is listed by its file name."""
        self.require_folder()
        found = []
        for path in sorted(self.root.iterdir()):
            kind = next((k for k in KINDS if path.name.startswith(f"{k}-")), None)
            if kind is None or path.suffix != ".json":
                continue
            try:
                found.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                found.append({"mark": kind, "corpus": f"unreadable: {path.name}"})
        return sorted(found, key=lambda record: (str(record.get("corpus")), record.get("mark")))


def of_this_host():
    """The marks of the machine this process runs on."""
    return Marks(fixed_root())
