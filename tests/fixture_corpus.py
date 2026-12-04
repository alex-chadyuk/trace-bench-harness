"""A hand-built corpus for the barrier's tests, and a stand-in for the dataset host.

The corpus has the shape of a benchmark corpus and nothing of its size: one view with four
sequences, the two prior files, and a handful of files a method may not read. Its manifest
flags each file as the benchmark's does. Nothing here is a real corpus."""

import hashlib
import json
import shutil
from fnmatch import fnmatchcase
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from tbharness.corpus import Corpus

DATASET = "someone/bench"
CORPUS = Corpus(DATASET, "xs", "latent", 0)
REVISION = "v0.3.0"
VERSION = "0.3.0"
VIEW = "views/end-request"
SETTINGS = {
    "ordering": "end",
    "num_sequences": 0,
    "sequence_sample": "head",
    "max_len": 64,
    "seed": 0,
}
# (ops, outcomes) per sequence of the test split. Tokens are op:outcome.
SEQUENCES = [
    ([0, 1, 2], [0, 0, 0]),  # 0:ok 1:ok 2:ok
    ([0, 1], [0, 1]),  # 0:ok 1:4xx
    ([0, 2, 1], [0, 0, 0]),  # 0:ok 2:ok 1:ok
    ([1, 1, 2], [0, 0, 0]),  # 1:ok 1:ok 2:ok   (the pair within one operation is dropped)
]
# What the bigram floor scores: the share of sequences holding `src` in which `dst` follows it.
BIGRAM = {
    ("0:ok", "1:4xx"): 1 / 3,
    ("0:ok", "1:ok"): 1 / 3,
    ("0:ok", "2:ok"): 1 / 3,
    ("1:ok", "2:ok"): 2 / 3,
    ("2:ok", "1:ok"): 1 / 3,
}
VOCABULARY = {
    "base_ops": [
        {"id": 0, "kind": 0, "name": "/v1/a/one", "service": "svc-a"},
        {"id": 1, "kind": 1, "name": "/v1/b/two", "service": "svc-b"},
        {"id": 2, "kind": 1, "name": "/v1/c/three", "service": "svc-c"},
    ],
    "variants": [{"op_id": 1, "outcome": "4xx", "outcome_id": 1}],
    "specials": {"PAD": 0, "BOS": 1, "EOS": 2, "UNK": 3},
    "n_specials": 4,
    "version": 1,
    "vocab_size": 8,
}
PRIOR = {
    "columns": ["svc-a:_v1_a_one", "svc-b:_v1_b_two", "svc-c:_v1_c_three"],
    "edges": [
        {"from": "svc-b:_v1_b_two", "to": "svc-a:_v1_a_one", "evidence": "edge 0; p_call=0.7500"},
    ],
}
TRUTH_MARKER = "the-scoring-target-of-the-fixture-corpus"
# The directed edges of the fixture's scoring target. A stand-in scorer reads them from the
# truth folder, so a host that was not given truth cannot score.
TRUTH_EDGES = [["0:ok", "1:ok"], ["1:ok", "2:ok"], ["0:ok", "2:ok"]]


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(json.dumps(data), encoding="utf-8")


def publish(dataset_root):
    """Write the corpus as its dataset would hold it; return the corpus's folder there."""
    folder = Path(dataset_root) / CORPUS.path
    for split, rows in (("test", SEQUENCES), ("val", SEQUENCES[:2])):
        table = pa.table(
            {
                "trace_id": [f"t{i}" for i in range(len(rows))],
                "ops": pa.array([ops for ops, _ in rows], type=pa.list_(pa.int32())),
                "outcomes": pa.array([outs for _, outs in rows], type=pa.list_(pa.int8())),
                "n_spans": [len(ops) for ops, _ in rows],
            }
        )
        part = folder / VIEW / "sequences" / f"split={split}" / "part-00000.parquet"
        part.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, part)
    _write(folder / VIEW / "model-vocab.json", VOCABULARY)
    _write(folder / "raw" / "shard-0.json", {"records": []})
    _write(folder / "topology" / "prior.json", PRIOR)
    _write(folder / "topology" / "callgraph.json", {"edges": []})
    _write(
        folder / "graphs" / "scoring-target.json", {"marker": TRUTH_MARKER, "directed": TRUTH_EDGES}
    )
    _write(folder / "graphs" / "alphabet.json", {"tokens": [], "marker": TRUTH_MARKER})
    _write(folder / "labels" / "cases.json", {"cases": [], "marker": TRUTH_MARKER})
    _write(folder / "instantiation.json", {"marker": TRUTH_MARKER})
    files = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        relative = path.relative_to(folder).as_posix()
        data = path.read_bytes()
        files.append(
            {
                "path": relative,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "method_readable": relative.startswith(("views/", "raw/")),
            }
        )
    _write(folder / "manifest.json", {"tool": "bench", "tool_version": VERSION, "files": files})
    (folder / "COMPLETE").write_text("", encoding="utf-8")
    return folder


def readable_files(folder):
    """What the benchmark's own rule lists for a corpus folder: its files under the
    method-readable prefixes."""
    folder = Path(folder)
    return sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if path.is_file() and path.relative_to(folder).as_posix().startswith(("views/", "raw/"))
    )


class DatasetHost:
    """Stands in for the dataset host: copies the files a pattern list names out of a local
    folder. It records every file it hands over, and what `watch()` said at that moment."""

    def __init__(self, dataset_root, watch):
        self.root = Path(dataset_root)
        self.watch = watch
        self.served = []  # (relative path in the dataset, watch() when it was served)

    def __call__(self, repo_id, revision, allow_patterns, local_dir):
        assert repo_id == DATASET and revision == REVISION
        for path in sorted(p for p in self.root.rglob("*") if p.is_file()):
            relative = path.relative_to(self.root).as_posix()
            if any(
                fnmatchcase(relative, pattern) or relative == pattern for pattern in allow_patterns
            ):
                self.served.append((relative, self.watch()))
                target = Path(local_dir) / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)

    def served_files(self):
        return [relative.removeprefix(f"{CORPUS.path}/") for relative, _ in self.served]
