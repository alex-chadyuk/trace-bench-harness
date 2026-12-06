"""The check of the five-seed summary against the benchmark's own (acceptance scenario 38).

When a benchmark version's scoring environment is added, `run` gives one fixed set of vectors
to the benchmark's `headline`, in that environment, and to `summary.five_seed_summary`, here,
and compares the two bit for bit. The vectors and the benchmark's answers are kept, as
hexadecimal floats, in `benchmarks/<version>/summary-check.json`. From then on a test
recomputes every kept value with no scoring environment built.

A version with more than one scoring environment (a scenario scored in one of its own) is
asked in each, and every one must give the same answers: there is one kept file a version.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np

from .. import summary
from . import call

KEPT_FILE = "summary-check.json"
FUNCTION = "tracebench.score.headline"
FIELDS = ("mean", "std", "p10", "p50", "p90")
_STREAM = 38  # the generator's seed: part of the definition of the vector set, not a setting


def check_vectors():
    """The fixed set of vectors: edge cases written out, then a seeded stream of the kinds of
    value a table summarises (scores in [0, 1], rounded scores with ties, counts, ratios of
    counts, large magnitudes, signed differences), at every length from five to nine."""
    third = 1.0 / 3.0
    vectors = [
        [0.0] * 5,
        [1.0] * 5,
        [0.5] * 7,
        [0.1] * 9,
        [third] * 5,
        [0.0, 0.0, 0.0, 0.0, 1.0],
        [1.0, 1.0, 1.0, 1.0, 0.0],
        [third, third, 2 * third, 2 * third, 1.0],
        [0.1, 0.2, 0.3, 0.4, 0.5],
        [0.5, 0.4, 0.3, 0.2, 0.1],
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [3.0, 3.0, 3.0, 7.0, 7.0, 7.0],
        [10.0, 0.0, 0.0, 0.0, 0.0],
        [1e-12, 2e-12, 3e-12, 4e-12, 5e-12],
        [1e12, 1e12 + 1.0, 1e12 + 2.0, 1e12 + 3.0, 1e12 + 4.0],
        [-0.25, 0.25, -0.5, 0.5, 0.0],
    ]
    rng = np.random.default_rng(_STREAM)
    for n in range(5, 10):
        for _ in range(10):
            vectors.append(rng.random(n).tolist())
        for _ in range(5):
            vectors.append(np.round(rng.random(n), 2).tolist())
        for _ in range(5):
            vectors.append(rng.integers(0, 50, size=n).astype(np.float64).tolist())
        for _ in range(5):
            denominators = rng.integers(3, 200, size=n)
            numerators = rng.integers(0, denominators + 1)
            vectors.append((numerators / denominators).tolist())
        for _ in range(3):
            vectors.append((rng.random(n) * 1e6).tolist())
        for _ in range(2):
            vectors.append(rng.normal(size=n).tolist())
    return [[float(value) for value in vector] for vector in vectors]


def kept_path(root, pin):
    return Path(root) / pin.folder / KEPT_FILE


def _row(values, answer):
    return {
        "values": [float(v).hex() for v in values],
        "n_seeds": answer["n_seeds"],
        **{field: float(answer[field]).hex() for field in FIELDS},
    }


def differing(document):
    """`(vector index, field, kept value, this harness's value)` for every kept value that
    `summary.five_seed_summary` does not reproduce bit for bit."""
    found = []
    for index, row in enumerate(document["vectors"]):
        ours = _row(
            [float.fromhex(v) for v in row["values"]],
            summary.five_seed_summary([float.fromhex(v) for v in row["values"]]),
        )
        for field in ("n_seeds", *FIELDS):
            if ours[field] != row[field]:
                found.append((index, field, row[field], ours[field]))
    return found


def read(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write(path, document):
    """One vector per line, so that a change to the kept values reads as a change of lines."""
    rows = document["vectors"]
    lines = ["{"]
    for key in sorted(k for k in document if k != "vectors"):
        lines.append(f" {json.dumps(key)}: {json.dumps(document[key], sort_keys=True)},")
    lines.append(' "vectors": [')
    for index, row in enumerate(rows):
        comma = "," if index < len(rows) - 1 else ""
        lines.append(f"  {json.dumps(row, sort_keys=True)}{comma}")
    lines += [" ]", "}"]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(root, pin):
    """Run the check for one benchmark version. Returns the document to keep (the vectors and
    the benchmark's answers) and the list of values the harness's summary does not reproduce
    (empty when the two agree)."""
    vectors = check_vectors()
    documents = {}
    with tempfile.TemporaryDirectory() as work:
        given = Path(work) / "vectors.json"
        given.write_text(
            json.dumps({"vectors": [[v.hex() for v in vector] for vector in vectors]}),
            encoding="utf-8",
        )
        for environment in pin.environments():
            result = call.headline(root, environment, given, Path(work) / "headline.json")
            answers = result["output"]
            if len(answers) != len(vectors):
                raise call.ScoringFailed(
                    f"{environment.name}: {len(answers)} answers for {len(vectors)} vectors"
                )
            documents[environment.name] = {
                "benchmark": result["benchmark"],
                "function": FUNCTION,
                "numpy": result["environment"]["numpy"],
                "vectors": [
                    _row(vector, answer) for vector, answer in zip(vectors, answers, strict=True)
                ],
            }
    first, document = next(iter(documents.items()))
    for name, other in documents.items():
        if other != document:
            raise call.ScoringFailed(
                f"the benchmark's five-seed summary in {name} is not the one in {first}: the "
                f"scoring environments of benchmark {pin.version} do not agree"
            )
    return document, differing(document)
