"""The inputs folder of a method process, built by explicit file list.

    <inputs>/corpus/<each file the entry declares it reads, at its path in the corpus>
    <inputs>/prior/prior.json, <inputs>/prior/callgraph.json     where the entry is given it

Nothing reaches the folder by pattern or by copying a folder whole. Each corpus file is named
twice before it is copied: by the corpus manifest, which flags it method-readable
(`corpus.fetch.method_files`), and by the benchmark's own rule, asked of the scoring
environment (`bench.call.method_readable_files`). The two must agree. The folder is then
mounted read-only, and its hash is taken before the process starts and again after it exits.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import canon
from . import CorpusRefused
from .fetch import PRIOR_FILES, TruthRefused

CORPUS = "corpus"
PRIOR = "prior"


def build(corpus_folder, files, benchmark_readable, prior, destination, corpus_name):
    """Build the inputs folder at `destination`, which must not exist yet. `files` are the
    corpus files to give (from the manifest's flags); `benchmark_readable` is the benchmark's
    own list for the same corpus folder. Returns the folder's listing."""
    corpus_folder, destination = Path(corpus_folder), Path(destination)
    if destination.exists():
        raise CorpusRefused(f"{destination} already exists; an inputs folder is built once")
    allowed = set(benchmark_readable)
    for relative in files:
        if relative not in allowed:
            raise TruthRefused(
                f"{corpus_name}: the corpus manifest calls {relative} method-readable and the "
                "benchmark's own rule does not; it is not given to a method"
            )
    copies = [(corpus_folder / relative, Path(CORPUS) / relative) for relative in sorted(files)]
    if prior:
        copies += [(corpus_folder / name, Path(PRIOR) / Path(name).name) for name in PRIOR_FILES]
    for source, _ in copies:
        if source.is_symlink() or not source.is_file():
            raise CorpusRefused(f"{corpus_name}: {source.name} is not a fetched file")
    destination.mkdir(parents=True)
    for source, relative in copies:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return canon.folder_listing(destination)


def unchanged(folder, listing, corpus_name):
    """Refuse unless the inputs folder is exactly what was built: same files, same content."""
    if canon.folder_listing(folder) != listing:
        raise CorpusRefused(
            f"{corpus_name}: the inputs folder changed while the method process ran"
        )
