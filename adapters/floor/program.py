# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench (MIT) -- see NOTICE
# Adapted from alex-chadyuk/trace-cmi-bench@f54776a (MIT) -- see NOTICE
"""The two model-free floors, as an adapter program.

    <environment's python> program.py --stage predict --entry floor/bigram/none/frozen \
        --grain request --split test --seed 0 --inputs DIR --settings FILE --out DIR

`--seed` is the corpus's seed. The harness tells it to every method program, as it tells the
grain and the split; it is a coordinate of the result, not a setting. Here only the uniform
sequence sample draws random numbers, and it is seeded with it.

It reads its inputs folder and its settings file, and writes one file, `scores.json`: every
candidate edge with its score, uncut, in the shape the benchmark's scorer reads
(`{"directed": [{"src", "dst", "score"}], "bidirected": []}`). It imports the standard library,
numpy and pyarrow; it never imports the harness or the benchmark, and it is given no cut.

`floor/bigram` scores `a -> b` by the share of the sampled sequences containing `a` in which
`b` immediately follows `a`; pairs within one operation are dropped. It reads the sequences
of one view, `corpus/views/<ordering>-<grain>/sequences/split=<split>/`.

`floor/topology` scores every ordered token pair (callee token, caller token) of every direct
call edge of the deployment-topology prior by that edge's call probability; a repeated
operation pair keeps the larger value. It reads `prior/prior.json` and the vocabulary of one
view, `corpus/views/<ordering>-<grain>/model-vocab.json`, and no sequence.

Adapted from the earlier harness's `floors.py`, with portions of its `floorprior.py`,
`data.py`, `corpus.py` and `prediction.py`. What changed is in `DEVIATIONS.md`, beside this
file: the cut arguments are gone, and the topology floor takes its operations from the view's
vocabulary, which a method may read, where the earlier one read the benchmark's alphabet
record, which it may not.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

BIGRAM = "floor/bigram/none/frozen"
TOPOLOGY = "floor/topology/none/frozen"
ENTRIES = (BIGRAM, TOPOLOGY)
SETTINGS = ("max_len", "num_sequences", "ordering", "sequence_sample")
ORDERINGS = ("start", "end")
SEQUENCE_SAMPLES = ("head", "uniform")
SPLITS = ("train", "val", "test")
OUTPUT = "scores.json"

# The benchmark's outcome classes at versions 0.3.x, by identifier. A view's vocabulary
# repeats every one but the first, and `check_outcomes` compares.
OUTCOME_NAMES = {0: "ok", 1: "4xx", 2: "5xx", 3: "err", 4: "slow"}
OUTCOME_BASE = 8  # token key = operation * 8 + outcome class
P_CALL = re.compile(r"p_call=([0-9]*\.?[0-9]+)")


class Refused(SystemExit):
    """The program cannot do what it was asked with what it was given."""


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def read_settings(path):
    """The settings file: exactly this adapter's settings, the first missing one named."""
    given = read_json(path)
    if not isinstance(given, dict):
        raise Refused(f"{path}: the settings are not a JSON object")
    for name in SETTINGS:
        if name not in given:
            raise Refused(f"{path}: setting {name!r} is missing")
    unknown = sorted(set(given) - set(SETTINGS))
    if unknown:
        raise Refused(f"{path}: unknown setting(s) {unknown}")
    if given["ordering"] not in ORDERINGS:
        raise Refused(f"ordering {given['ordering']!r} is not one of {ORDERINGS}")
    if given["sequence_sample"] not in SEQUENCE_SAMPLES:
        raise Refused(
            f"sequence_sample {given['sequence_sample']!r} is not one of {SEQUENCE_SAMPLES}"
        )
    for name in ("max_len", "num_sequences"):
        if type(given[name]) is not int or given[name] < 0:
            raise Refused(f"{name} {given[name]!r} is not a non-negative integer")
    return given


def view_folder(inputs, settings, grain):
    return Path(inputs) / "corpus" / "views" / f"{settings['ordering']}-{grain}"


def check_outcomes(vocabulary):
    """Refuse a view whose outcome classes are not the ones this program names."""
    for variant in vocabulary["variants"]:
        if OUTCOME_NAMES.get(int(variant["outcome_id"])) != variant["outcome"]:
            raise Refused(
                f"the view names outcome {variant['outcome_id']} {variant['outcome']!r}; this "
                f"program knows {OUTCOME_NAMES}"
            )


def sequences(view, split, batch_rows):
    """Yield `(ops, outcomes)` per sequence of one split, in file order."""
    parts = sorted((view / "sequences" / f"split={split}").rglob("part-*.parquet"))
    if not parts:
        raise Refused(f"the inputs hold no sequences of split {split!r} under {view.name}")
    for part in parts:
        for batch in pq.ParquetFile(part).iter_batches(
            batch_size=batch_rows, columns=["ops", "outcomes"]
        ):
            yield from zip(
                batch.column("ops").to_pylist(), batch.column("outcomes").to_pylist(), strict=True
            )


def select_sequences(found, n, mode, rng):
    """`head`: the first `n` in file order; `uniform`: a reservoir sample of size `n`
    (Algorithm R, seeded); `n = 0`: everything. Returns a list."""
    if n == 0:
        return list(found)
    if mode == "head":
        kept = []
        for item in found:
            kept.append(item)
            if len(kept) >= n:
                break
        return kept
    kept = []
    for index, item in enumerate(found):
        if index < n:
            kept.append(item)
        else:
            j = int(rng.integers(0, index + 1))
            if j < n:
                kept[j] = item
    return kept


def bigram_scores(view, split, seed, settings):
    """The order-count floor's table over the sampled sequences of one split: the number of
    sequences with `b` immediately after `a`, over the number of sequences with `a`. `seed`
    is the corpus's seed, which the uniform sample draws from; the head sample draws nothing."""
    rng = np.random.default_rng(seed)
    sampled = select_sequences(
        sequences(view, split, 8192), settings["num_sequences"], settings["sequence_sample"], rng
    )
    max_len = settings["max_len"]
    token_chunks, pair_chunks = [], []
    for ops, outcomes in sampled:
        keys = np.asarray(ops[:max_len], dtype=np.int64) * OUTCOME_BASE + np.asarray(
            outcomes[:max_len], dtype=np.int64
        )
        token_chunks.append(np.unique(keys))
        if len(keys) < 2:
            continue
        pair_chunks.append(np.unique(np.stack([keys[:-1], keys[1:]], axis=1), axis=0))
    empty = np.zeros(0, dtype=np.int64)
    if token_chunks:
        keys, n_with = np.unique(np.concatenate(token_chunks), return_counts=True)
    else:
        keys, n_with = empty, empty
    if pair_chunks:
        pairs, n_pair = np.unique(np.concatenate(pair_chunks, axis=0), axis=0, return_counts=True)
    else:
        pairs, n_pair = np.zeros((0, 2), dtype=np.int64), empty
    a, b = pairs[:, 0], pairs[:, 1]
    keep = (a // OUTCOME_BASE) != (b // OUTCOME_BASE)  # pairs within one operation are dropped
    a, b, n_pair = a[keep], b[keep], n_pair[keep]
    src, dst = np.searchsorted(keys, a), np.searchsorted(keys, b)
    score = n_pair / n_with[src] if len(src) else np.zeros(0)
    order = np.lexsort((dst, src))
    tokens = [f"{int(k) // OUTCOME_BASE}:{OUTCOME_NAMES[int(k) % OUTCOME_BASE]}" for k in keys]
    return tokens, src[order], dst[order], np.asarray(score, dtype=np.float64)[order]


def endpoint_column(path):
    """`/v1/noun/verb` -> `_v1_noun_verb`: how the prior's columns name an endpoint."""
    return "".join("_" if character in "/{}." else character for character in path)


def p_call_of(edge):
    found = P_CALL.search(str(edge.get("evidence", "")))
    if found is None:
        raise Refused(
            f"prior edge {edge.get('from')!r} -> {edge.get('to')!r} carries no p_call in its evidence"
        )
    return float(found.group(1))


def topology_scores(prior, vocabulary):
    """The topology floor's table. The prior's `from` is the callee and `to` the caller:
    outcomes propagate callee -> caller. Its tokens are every operation the view's vocabulary
    names, each with every outcome class. A pair the scorer does not score is the scorer's to
    drop and count."""
    column_to_op = {}
    for op in vocabulary["base_ops"]:
        key = f"{op['service']}:{endpoint_column(op['name'])}"
        if column_to_op.setdefault(key, int(op["id"])) != int(op["id"]):
            raise Refused(f"prior column {key!r} would name two operations")
    token_keys = sorted(
        (int(op["id"]), outcome) for op in vocabulary["base_ops"] for outcome in OUTCOME_NAMES
    )
    tokens = [f"{op}:{OUTCOME_NAMES[outcome]}" for op, outcome in token_keys]
    op_ids = np.array([op for op, _ in token_keys], dtype=np.int64)

    pairs = {}
    for edge in prior["edges"]:
        try:
            a, b = column_to_op[edge["from"]], column_to_op[edge["to"]]
        except KeyError as missing:
            raise Refused(f"prior column {missing} is not an operation of the view") from None
        if a == b:
            raise Refused(f"prior edge {edge['from']!r} calls itself")
        pairs[a, b] = max(pairs.get((a, b), 0.0), p_call_of(edge))

    by_op = {int(op): np.flatnonzero(op_ids == op) for op in np.unique(op_ids)}
    empty = np.zeros(0, dtype=np.int64)
    src, dst, score = [empty], [empty], [np.zeros(0)]
    for (a, b), p in sorted(pairs.items()):
        ia, ib = by_op.get(a, empty), by_op.get(b, empty)
        src.append(np.repeat(ia, len(ib)))
        dst.append(np.tile(ib, len(ia)))
        score.append(np.full(len(ia) * len(ib), float(p)))
    src, dst, score = np.concatenate(src), np.concatenate(dst), np.concatenate(score)
    order = np.lexsort((dst, src))
    return tokens, src[order], dst[order], score[order].astype(np.float64)


def scores_document(tokens, src, dst, score):
    """Every scored pair, in the scorer's input shape. No arm here can emit a bidirected
    edge, so that list is empty."""
    return {
        "directed": [
            {"src": tokens[int(u)], "dst": tokens[int(v)], "score": float(s)}
            for u, v, s in zip(src, dst, score, strict=True)
        ],
        "bidirected": [],
    }


def predict(entry, grain, split, seed, inputs, settings):
    view = view_folder(inputs, settings, grain)
    vocabulary = read_json(view / "model-vocab.json")
    check_outcomes(vocabulary)
    if entry == BIGRAM:
        return scores_document(*bigram_scores(view, split, seed, settings))
    prior = read_json(Path(inputs) / "prior" / "prior.json")
    return scores_document(*topology_scores(prior, vocabulary))


def build_parser():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument("--stage", required=True, help="predict; the floors train nothing")
    parser.add_argument("--entry", required=True, help="the roster entry to run")
    parser.add_argument("--grain", required=True, help="request | session")
    parser.add_argument("--split", required=True, help="the split that is read: val | test")
    parser.add_argument("--seed", required=True, help="the corpus's seed: a whole number")
    parser.add_argument("--inputs", required=True, type=Path, help="the inputs folder")
    parser.add_argument("--settings", required=True, type=Path, help="the settings file (JSON)")
    parser.add_argument("--out", required=True, type=Path, help="the output folder")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.stage != "predict":
        raise Refused(f"stage {args.stage!r}: the floors have one stage, predict")
    if args.entry not in ENTRIES:
        raise Refused(f"entry {args.entry!r} is not one of {ENTRIES}")
    if args.split not in SPLITS:
        raise Refused(f"split {args.split!r} is not one of {SPLITS}")
    if not args.seed.isascii() or not args.seed.isdigit():
        raise Refused(f"seed {args.seed!r} is not a non-negative whole number")
    settings = read_settings(args.settings)
    document = predict(args.entry, args.grain, args.split, int(args.seed), args.inputs, settings)
    text = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)
    (args.out / OUTPUT).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
