"""`tbh score` and `tbh score-compare`: run a scoring program; compare its output with a
landed score."""

import json
from pathlib import Path

from ..bench import call, pins


def _run_score(args):
    pin = pins.pin(args.root, args.benchmark)
    result = call.score(
        args.root,
        pin,
        args.scenario,
        args.call,
        args.predictions,
        args.truth,
        args.args,
        args.out,
    )
    print(json.dumps({"out": str(args.out), "call": result["call"]["name"]}, sort_keys=True))
    return 0


def _run_compare(args):
    with open(args.scored, encoding="utf-8") as handle:
        scored = json.load(handle)
    with open(args.landed, encoding="utf-8") as handle:
        landed = json.load(handle)
    if not isinstance(scored, dict) or "output" not in scored:
        raise call.ScoringFailed(f"{args.scored} is not a scoring program's output")
    difference = call.first_difference(scored["output"], landed)
    print(f"differs: {difference}" if difference else "equal")
    return 1 if difference else 0


def register(commands):
    score = commands.add_parser(
        "score",
        help="score a prediction folder against a truth folder",
        description=(
            "Runs one call of a scenario's scoring program, as a separate process in the "
            "scoring environment of the named benchmark version. The output holds the "
            "benchmark's own result unchanged, with provenance fields added."
        ),
    )
    score.add_argument("--root", required=True, type=Path, help="the harness checkout")
    score.add_argument("--benchmark", required=True, help="the benchmark version, e.g. 0.3.0")
    score.add_argument("--scenario", required=True, help="the scenario, e.g. structure-population")
    score.add_argument("--call", required=True, help="the scoring program's call to run")
    score.add_argument("--predictions", required=True, type=Path, help="the prediction folder")
    score.add_argument("--truth", required=True, type=Path, help="the corpus folder with truth")
    score.add_argument("--args", required=True, type=Path, help="the call's arguments (JSON)")
    score.add_argument("--out", required=True, type=Path, help="where to write the result")
    score.set_defaults(handler=_run_score)

    compare = commands.add_parser(
        "score-compare",
        help="compare a scoring program's output with a landed score, exactly",
        description=(
            "Equal means equal types, keys and lengths, and the same bits in every number. "
            "Prints where the two first differ. Exit status 1 if they differ."
        ),
    )
    compare.add_argument("--scored", required=True, type=Path, help="a scoring program's output")
    compare.add_argument("--landed", required=True, type=Path, help="the landed score file")
    compare.set_defaults(handler=_run_compare)
