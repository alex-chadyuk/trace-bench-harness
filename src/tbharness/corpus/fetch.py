"""Fetching a corpus, in tiers, and the one door to its truth.

A corpus is fetched from the dataset host in one of three tiers:

- **method**: the files an adapter's entry declares it reads, each of which the corpus's own
  manifest flags as method-readable, with the manifest and the completion marker. The
  manifest is not truth (owner, 2026-12-03): it is how every other file is checked, and it
  never enters an inputs folder. It is fetched first and alone, and a declared path that is not method-readable is
  refused before anything else is asked for, so no truth file reaches the host on the way to
  being refused.
- **prior**: the two deployment-topology files, for entries whose information class is given
  the prior (plan reading R4). Fetching them does not mark a host.
- **truth**: everything else. `fetch_truth` is the only function in the harness that fetches
  a truth file. Under the marks folder's lock it refuses a host that has run a method for the
  corpus; otherwise it marks the host as holding truth, flushes the mark to disk, and only
  then asks for the first file (PRD Non-Negotiable 5, the third refusal).

Every fetched file is checked against the corpus manifest: its size and its SHA-256. A file
on a method host that is outside the method tier is refused, naming it.

A corpus keeps the dataset's own folder layout under the cache folder,
`<cache>/instances/<rung>/<variant>/seed=<k>/`: the benchmark's root-cause scorer writes the
truth folder's name into its output.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..errors import Refusal
from ..host import marks as host_marks
from . import CorpusRefused

MANIFEST = "manifest.json"
COMPLETE = "COMPLETE"
UNFLAGGED = (MANIFEST, COMPLETE)
PRIOR_FILES = ("topology/prior.json", "topology/callgraph.json")
HOW_FETCHED = "fetched by the harness"
HOW_DECLARED = "declared by hand"


class TruthRefused(Refusal):
    """Truth for a corpus may not be fetched to this host."""


def from_dataset_host(repo_id, revision, allow_patterns, local_dir):
    """Download the named files of a dataset revision. The dataset-host client is the one
    core dependency that reaches the network, and this is its one use."""
    from huggingface_hub import snapshot_download

    snapshot_download(
        repo_id=repo_id,
        repo_type="dataset",
        revision=revision,
        allow_patterns=list(allow_patterns),
        local_dir=str(local_dir),
    )


class Fetcher:
    """Fetches corpora into one cache folder. `download` is `from_dataset_host`, or a test's
    stand-in with the same arguments."""

    def __init__(self, cache, download):
        self.cache = Path(cache)
        self.download = download

    def folder(self, corpus):
        return self.cache / corpus.path

    def _get(self, corpus, revision, relative_paths):
        patterns = [f"{corpus.path}/{relative}" for relative in relative_paths]
        self.download(corpus.dataset, revision, patterns, self.cache)

    def manifest(self, corpus, revision, version):
        """Fetch the corpus manifest and its completion marker; return the manifest. Refused
        unless the corpus was written by the benchmark version being scored."""
        self._get(corpus, revision, UNFLAGGED)
        folder = self.folder(corpus)
        for name in UNFLAGGED:
            if not (folder / name).is_file() or (folder / name).is_symlink():
                raise CorpusRefused(f"{corpus.name}: {name} was not fetched")
        with open(folder / MANIFEST, encoding="utf-8") as handle:
            manifest = json.load(handle)
        if manifest.get("tool_version") != version:
            raise CorpusRefused(
                f"{corpus.name}: written by benchmark version {manifest.get('tool_version')!r}, "
                f"not the {version!r} that was asked for"
            )
        return manifest

    def fetch_method(self, corpus, revision, version, reads):
        """Fetch the method tier: the files under each declared path. Returns `(folder, the
        files fetched)`. Nothing but the manifest is fetched until every declared path has
        been found method-readable."""
        manifest = self.manifest(corpus, revision, version)
        wanted = method_files(manifest, reads, corpus.name)
        self._get(corpus, revision, wanted)
        folder = self.folder(corpus)
        verify(folder, manifest, wanted, corpus.name)
        only_method_tier(folder, manifest, corpus.name)
        return folder, wanted

    def fetch_prior(self, corpus, revision, version):
        """Fetch the two prior files. Does not mark the host."""
        manifest = self.manifest(corpus, revision, version)
        self._get(corpus, revision, PRIOR_FILES)
        verify(self.folder(corpus), manifest, PRIOR_FILES, corpus.name)
        return self.folder(corpus)

    def fetch_truth(self, corpus, revision, version, marks, now):
        """The door. Marks the host as holding truth for the corpus, then fetches all of it.
        Refused on a host that has run a method for the corpus."""
        open_door(marks, corpus.name, HOW_FETCHED, now)
        manifest = self.manifest(corpus, revision, version)
        self.download(corpus.dataset, revision, [f"{corpus.path}/**"], self.cache)
        folder = self.folder(corpus)
        verify(folder, manifest, [item["path"] for item in manifest["files"]], corpus.name)
        return folder


def open_door(marks, corpus_name, how, now):
    """Under the lock: refuse a host that has run a method for the corpus; otherwise set the
    *holds truth* mark, flushed to disk before this returns. Nothing is fetched here: the
    caller fetches after, so the first truth file arrives on a host already marked."""
    with marks.lock():
        if marks.ran_method(corpus_name):
            raise TruthRefused(
                f"this host has run a method for {corpus_name}; truth for that corpus is never "
                "fetched to it"
            )
        marks.set(host_marks.HOLDS_TRUTH, corpus_name, how, now)


def declare_truth(marks, corpus_name, now):
    """Record that this host holds truth for a corpus that the harness did not fetch. The
    mark is set whatever else the host is marked with: it states a fact. Returns whether the
    host had already run a method for the corpus, in which case it can now do neither."""
    with marks.lock():
        ran_method = marks.ran_method(corpus_name)
        marks.set(host_marks.HOLDS_TRUTH, corpus_name, HOW_DECLARED, now)
    return ran_method


def method_files(manifest, reads, corpus_name):
    """The manifest's files under each declared path, every one of which must be flagged
    method-readable. Refused, naming the path, otherwise."""
    listed = {item["path"]: item for item in manifest["files"]}
    wanted = []
    for read in reads:
        under = sorted(path for path in listed if path == read or path.startswith(f"{read}/"))
        if not under:
            raise CorpusRefused(f"{corpus_name}: its manifest lists no file under {read!r}")
        for path in under:
            if listed[path].get("method_readable") is not True:
                raise TruthRefused(
                    f"{corpus_name}: {path} is not method-readable; a method tier never holds it"
                )
        wanted += under
    return sorted(set(wanted))


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def verify(folder, manifest, relative_paths, corpus_name):
    """Refuse unless each named file is there, is a real file, and has the size and the
    SHA-256 the corpus manifest gives it."""
    listed = {item["path"]: item for item in manifest["files"]}
    for relative in relative_paths:
        path = Path(folder) / relative
        if relative not in listed:
            raise CorpusRefused(f"{corpus_name}: {relative} is not a file of its manifest")
        if path.is_symlink() or not path.is_file():
            raise CorpusRefused(f"{corpus_name}: {relative} was not fetched as a file")
        expected = listed[relative]
        if path.stat().st_size != expected["bytes"] or _sha256(path) != expected["sha256"]:
            raise CorpusRefused(f"{corpus_name}: {relative} is not the file its manifest names")


def files_present(folder):
    """Every file under a corpus folder, as sorted relative paths. Fetch bookkeeping of the
    dataset-host client (a `.cache` folder) is not a corpus file."""
    folder = Path(folder)
    return sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if (path.is_file() or path.is_symlink()) and ".cache" not in path.relative_to(folder).parts
    )


def only_method_tier(folder, manifest, corpus_name):
    """Refuse a method host's corpus folder that holds anything beyond the method tier."""
    readable = {item["path"] for item in manifest["files"] if item.get("method_readable") is True}
    allowed = readable | set(UNFLAGGED) | set(PRIOR_FILES)
    for relative in files_present(folder):
        if relative not in allowed:
            raise TruthRefused(
                f"{corpus_name}: {relative} is on this host and is outside the method tier"
            )
