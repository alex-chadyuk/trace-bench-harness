"""Scoring program: structure discovery, on benchmark versions 0.3.x.

    <scoring environment's python> scoring/structure/program.py --call score_corpus \
        --predictions DIR --truth DIR --args FILE --out FILE

Run by the interpreter of a scoring environment, which holds exactly one benchmark version.
It imports the standard library and the benchmark, never the harness. It writes one JSON
document: what ran (`program`, `benchmark`, `environment`, `call`) and, under `output`, the
benchmark's own result, unchanged.

Calls, each with the arguments its `--args` file must hold, no more and no fewer:

    score_corpus   prediction (a file name inside --predictions), grain (request | session)
                   The benchmark's `score_corpus(truth, prediction, grain=grain,
                   context=load_context(truth, grain))`, for a cut prediction file or an uncut
                   ranking file alike.
    method_readable_files   (no arguments)
                   The benchmark's `allowlist.method_readable_files(truth)`: the files of the
                   corpus folder given as --truth that a method may read. The harness builds a
                   method's inputs from this list, on a host that holds no truth; --predictions
                   is not read.

This file stands alone on purpose, repeating a few helpers the other scoring programs also
have: a program that has scored landed results is not edited, and a benchmark version whose
interface differs gets a program of its own.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from importlib import metadata
from pathlib import Path

SCENARIO = "structure"
DISTRIBUTION = "trace-bench"
GRAINS = ("request", "session")


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def call_arguments(path, names):
    """The call's arguments: exactly `names`, the first missing one named."""
    given = read_json(path)
    if not isinstance(given, dict):
        raise SystemExit(f"{path}: the arguments are not a JSON object")
    for name in names:
        if name not in given:
            raise SystemExit(f"{path}: argument {name!r} is missing")
    unknown = sorted(set(given) - set(names))
    if unknown:
        raise SystemExit(f"{path}: unknown argument(s) {unknown}")
    return given


def prediction_file(folder, name):
    if not isinstance(name, str) or Path(name).name != name:
        raise SystemExit(f"prediction {name!r} is not a file name inside --predictions")
    return read_json(Path(folder) / name)


def benchmark():
    """The benchmark this environment holds: its version, and the commit it was installed
    from. Refused if the module is loaded from anywhere but this environment."""
    import tracebench

    loaded_from = Path(tracebench.__file__).resolve()
    if Path(sys.prefix).resolve() not in loaded_from.parents:
        raise SystemExit(f"tracebench is loaded from {loaded_from}, outside this environment")
    direct = json.loads(metadata.distribution(DISTRIBUTION).read_text("direct_url.json"))
    return {"version": tracebench.__version__, "commit": direct["vcs_info"]["commit_id"]}


def environment():
    import numpy

    return {"python": platform.python_version(), "numpy": numpy.__version__}


def program():
    """This program, by the content hash of every Python file in its folder."""
    files = sorted(Path(__file__).resolve().parent.glob("*.py"))
    return {
        "scenario": SCENARIO,
        "files": {f.name: "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
    }


def score_corpus(predictions, truth, arguments):
    from tracebench.score import load_context
    from tracebench.score import score_corpus as benchmark_score_corpus

    grain = arguments["grain"]
    if grain not in GRAINS:
        raise SystemExit(f"grain {grain!r} is not one of {GRAINS}")
    prediction = prediction_file(predictions, arguments["prediction"])
    return benchmark_score_corpus(
        truth, prediction, grain=grain, context=load_context(truth, grain)
    )


def method_readable_files(predictions, truth, arguments):
    from tracebench.allowlist import method_readable_files as benchmark_method_readable_files

    return {"files": benchmark_method_readable_files(truth)}


# call name -> (function, the arguments its --args file holds)
CALLS = {
    "score_corpus": (score_corpus, ("prediction", "grain")),
    "method_readable_files": (method_readable_files, ()),
}


def build_parser():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument("--call", required=True, help="what to compute; see above")
    parser.add_argument("--predictions", required=True, type=Path, help="the prediction folder")
    parser.add_argument("--truth", required=True, type=Path, help="the corpus folder with truth")
    parser.add_argument("--args", required=True, type=Path, help="the call's arguments (JSON)")
    parser.add_argument("--out", required=True, type=Path, help="where to write the result")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.call not in CALLS:
        raise SystemExit(f"call {args.call!r} is not one of {sorted(CALLS)}")
    function, names = CALLS[args.call]
    arguments = call_arguments(args.args, names)
    result = {
        "program": program(),
        "benchmark": benchmark(),
        "environment": environment(),
        "call": {"name": args.call, "args": arguments},
        "output": function(args.predictions, args.truth, arguments),
    }
    text = json.dumps(result, sort_keys=True, indent=1, ensure_ascii=False, allow_nan=False)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
