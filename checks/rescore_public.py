"""Re-score landed results of the predecessor harness from public files, and compare exactly.

    python checks/rescore_public.py --root . --benchmark 0.3.0 --work DIR

Run in the harness's own environment, with the benchmark version's scoring environment built.
Everything it reads is public, and it writes only under --work:

- the predecessor's tracked root-cause rankings and their landed scores, at its tagged commit;
- the truth those scores need, from the benchmark's dataset at the pinned revision.

Root cause, smallest rung, five seeds, four methods: each landed score is recomputed from its
ranking through `tbh score` and must equal the landed file exactly (acceptance scenario 3).
Three methods are scored by the benchmark's `score_rca`, one (ten rankings per case) by the
run-averaged call.

Structure: the predecessor's prediction files are not public yet, so its landed scores cannot
be recomputed here. What a landed score holds that does not depend on the prediction (the
universe, and the distance of the empty graph from the truth) is recomputed by scoring an empty
prediction, and must equal the landed values.

Exit status 1 if anything differs.
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

from huggingface_hub import hf_hub_download

from tbharness import cli
from tbharness.bench import call, pins

PREDECESSOR = "Mathugo/seq2cause"
PREDECESSOR_COMMIT = "9d1f66767bc634b14df2e94002ad78afe1cc5af0"  # tag paper-submission-2026-11-14
RAW = "https://raw.githubusercontent.com/{repository}/{commit}/{path}"
ROOTCAUSE_RESULTS = "benchmarks/trace-bench-rca/results/{corpus}/{method}/{name}"
STRUCTURE_RESULTS = (
    "benchmarks/trace-bench/results/{corpus}/floor/bigram/none/frozen/{grain}/score.json"
)
CORPUS = "{rung}/{variant}/seed={seed}"
RUNG, VARIANT, SEEDS = "xs", "latent", (0, 1, 2, 3, 4)
# method folder -> the scoring program's call that produced its landed score
ROOTCAUSE_METHODS = {
    "rca-baro": "score_rca",
    "rca-circa": "score_rca",
    "rca-pc-pagerank": "score_rca",
    "rca-rcd": "run_averaged",
}
ROOTCAUSE_TRUTH = ("labels/cases.json", "instantiation.json")
STRUCTURE_TRUTH = (
    "graphs/alphabet.json",
    "graphs/floor-sensitivity.json",
    "graphs/scoring-target.json",
    "graphs/scoring-target-session.json",
)
GRAINS = ("request", "session")
# empty-graph baseline in a landed score -> where an empty prediction's own score shows it
EMPTY_BASELINES = {
    "shd_empty_directed": "directed",
    "shd_empty_skeleton": "skeleton",
    "shd_empty_bidirected": "bidirected",
}
UNIVERSE = ("ordered_pairs", "unordered_pairs", "truth_directed", "truth_bidirected")


def fetch_predecessor(path, to):
    to.parent.mkdir(parents=True, exist_ok=True)
    url = RAW.format(repository=PREDECESSOR, commit=PREDECESSOR_COMMIT, path=path)
    request = urllib.request.Request(url, headers={"User-Agent": "trace-bench-harness-check"})
    with urllib.request.urlopen(request, timeout=60) as response:
        to.write_bytes(response.read())
    return to


def fetch_truth(pin, corpus, names, to):
    """The named truth files of one corpus, under `to` in the dataset's own layout."""
    for name in names:
        hf_hub_download(
            repo_id=pin.dataset,
            repo_type="dataset",
            revision=pin.dataset_revision,
            filename=f"instances/{corpus}/{name}",
            local_dir=to,
            token=False,
        )
    return to / "instances" / corpus


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def score(args, scenario, name, predictions, truth, arguments, out):
    status = cli.main(
        [
            "score",
            *("--root", str(args.root)),
            *("--benchmark", args.benchmark),
            *("--scenario", scenario),
            *("--call", name),
            *("--predictions", str(predictions)),
            *("--truth", str(truth)),
            *("--args", str(arguments)),
            *("--out", str(out)),
        ]
    )
    if status != 0:
        raise SystemExit(f"tbh score failed for {out}")
    return read_json(out)


def rootcause(args, pin):
    differing = 0
    for seed in SEEDS:
        corpus = CORPUS.format(rung=RUNG, variant=VARIANT, seed=seed)
        truth = fetch_truth(pin, corpus, ROOTCAUSE_TRUTH, args.work / "truth-rootcause")
        for method, call_name in ROOTCAUSE_METHODS.items():
            folder = args.work / "landed" / corpus / method
            for name in ("ranking.json", "score-rca.json", "run/arguments.json"):
                path = ROOTCAUSE_RESULTS.format(corpus=corpus, method=method, name=name)
                fetch_predecessor(path, folder / name)
            landed_arguments = read_json(folder / "run" / "arguments.json")["arguments"]
            arguments = write_json(
                folder / "call-arguments.json",
                {
                    "prediction": "ranking.json",
                    "keys": "case_id",
                    "bootstrap_b": landed_arguments["bootstrap_b"],
                    "bootstrap_seed": landed_arguments["bootstrap_seed"],
                },
            )
            scored = score(
                args,
                "rootcause-case",
                call_name,
                folder,
                truth,
                arguments,
                folder / "rescored.json",
            )
            difference = call.first_difference(
                scored["output"], read_json(folder / "score-rca.json")
            )
            differing += bool(difference)
            print(f"{'DIFFERS' if difference else 'equal  '} rootcause {corpus} {method}", end="")
            print(f" ({call_name}){': ' + difference if difference else ''}")
    return differing


def structure(args, pin):
    differing = 0
    corpus = CORPUS.format(rung=RUNG, variant=VARIANT, seed=0)
    truth = fetch_truth(pin, corpus, STRUCTURE_TRUTH, args.work / "truth-structure")
    predictions = args.work / "empty-prediction"
    write_json(predictions / "empty.json", {"directed": [], "bidirected": []})
    for grain in GRAINS:
        landed = read_json(
            fetch_predecessor(
                STRUCTURE_RESULTS.format(corpus=corpus, grain=grain),
                args.work / "landed" / corpus / f"floor-bigram-{grain}-score.json",
            )
        )
        arguments = write_json(
            predictions / f"arguments-{grain}.json", {"prediction": "empty.json", "grain": grain}
        )
        scored = score(
            args,
            "structure-population",
            "score_corpus",
            predictions,
            truth,
            arguments,
            predictions / f"scored-{grain}.json",
        )["output"]
        pairs = [
            (f"baselines.{name}", scored[axis]["shd"], landed["baselines"][name])
            for name, axis in EMPTY_BASELINES.items()
        ]
        pairs += [
            (f"universe.{name}", scored["universe"][name], landed["universe"][name])
            for name in UNIVERSE
        ]
        pairs.append(("floor", scored["floor"], landed["floor"]))
        for what, ours, theirs in pairs:
            difference = call.first_difference(ours, theirs, what)
            differing += bool(difference)
            print(f"{'DIFFERS' if difference else 'equal  '} structure {corpus} {grain}", end="")
            print(f" empty prediction, {difference or what}")
    return differing


def build_parser():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.add_argument("--benchmark", required=True, help="the benchmark version, e.g. 0.3.0")
    parser.add_argument("--work", required=True, type=Path, help="an empty folder to work in")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.work.exists() and any(args.work.iterdir()):
        raise SystemExit(f"{args.work} is not empty")
    pin = pins.pin(args.root, args.benchmark)
    differing = rootcause(args, pin) + structure(args, pin)
    print(f"{differing} differing")
    return 1 if differing else 0


if __name__ == "__main__":
    raise SystemExit(main())
