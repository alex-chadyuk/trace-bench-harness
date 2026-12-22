"""Scoring program: root-cause ranking, on benchmark versions 0.3.x.

    <scoring environment's python> scoring/rootcause/program.py --call score_rca \
        --predictions DIR --truth DIR --args FILE --out FILE

Run by the interpreter of a scoring environment, which holds exactly one benchmark version.
It imports the standard library, numpy and the benchmark, never the harness. It writes one
JSON document: what ran (`program`, `benchmark`, `environment`, `call`) and, under `output`,
the result of the call, unchanged.

Calls, each with the arguments its `--args` file must hold, no more and no fewer:

    score_rca      prediction, keys, bootstrap_b, bootstrap_seed
                   The benchmark's `score_rca(truth, prediction, bootstrap_b, bootstrap_seed)`
                   on one ranking per case.
    run_averaged   prediction, keys, bootstrap_b, bootstrap_seed
                   Lab code on benchmark primitives (`run_averaged.py`), for a method that
                   ranks each case several times: the prediction holds a list of rankings per
                   case.
    score_rca_trace   prediction, bootstrap_b, bootstrap_seed
                   Lab code around the benchmark's per-trace scorer (`per_trace.py`): the
                   prediction is a per-trace ranking, and the result holds one row for each
                   reading the ranking holds, `{"rows": {"<arm>/<reading>": ...}}`, each the
                   benchmark's `score_rca_trace.score` of that reading. --truth is the corpus
                   with its labels and its request view.
    score_service_graphs   prediction, cuts
                   Lab code around the benchmark's service-graph scorer (`service_graph.py`):
                   the prediction holds a graph over services for each case, and the result
                   holds each case's numbers and their mean over the cases at every cut of
                   `cuts`, a list of numbers. --truth is the corpus with its labels and its
                   service view.
    reference_rows_trace   selection_of, rows, broadcast, bootstrap_b, bootstrap_seed
                   The rows of a per-trace score that are no reading of an arm
                   (`per_trace.py`), each the benchmark's `score_rca_trace.score` on the
                   selection of the per-trace ranking `selection_of`, of which nothing else
                   is read. `rows` is `{name: {"mode": topology | random | callees, "hop0":
                   true | false}}`: scored with no prediction. `broadcast` is `{name: a file
                   inside --predictions}`: a case-level ranking, applied to every failed
                   trace. The result is `{"rows": {name: ...}}`. --truth as for
                   score_rca_trace.
    score_topology   (no arguments)
                   The deployment topology of the corpus, scored as a service graph with no
                   prediction (`service_graph.py`): the scorer's directed precision, recall
                   and F1, and the area under the curve. --truth as for
                   score_service_graphs; --predictions is not read.
    pool_rca, pool_run_averaged, pool_rca_trace   groups, bootstrap_b, bootstrap_seed
                   One pooled table over the cases of several corpora, from their scores and
                   not from their predictions: the benchmark's `score_rca.pool` on outputs of
                   `score_rca`; the lab's counterpart of it on outputs of `run_averaged`
                   (`run_averaged.py`); and the benchmark's `score_rca_trace.pool` on rows of
                   a per-trace score. `groups` is `{name: [file, ...]}`: each file, inside
                   --predictions, holds one corpus's score (per trace: one row of it), and a
                   group's files are pooled in the order given. The result is `{name: the
                   pooled table}`. --truth is not read.
    pool_service_graphs   groups
                   The same for outputs of `score_service_graphs`, each at one cut and all
                   of a group at the same one: the mean of each number over every case
                   (`service_graph.py`). --truth is not read.
    method_readable_files   (no arguments)
                   The benchmark's `allowlist.method_readable_files(truth)`: the files of the
                   corpus folder given as --truth that a method may read. The harness builds a
                   method's inputs from this list, on a host that holds no truth; --predictions
                   is not read.

`prediction` is a file name inside --predictions, holding `{"cases": {key: ...}}`. `keys`
says what the cases are keyed by: `case_id` (the labelled identifier) or `position` (the case
folder a method saw, `case-00`, ...; mapped back here, on the truth side, by the benchmark's
positional rule).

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

FAMILY = "rootcause"
DISTRIBUTION = "trace-bench"
KEYS = ("case_id", "position")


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
        "family": FAMILY,
        "files": {f.name: "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
    }


def rankings_by_case_id(predictions, truth, arguments):
    """The prediction's cases, keyed by case identifier."""
    from run_averaged import restore_case_ids
    from tracebench.score_rca import load_cases

    given = prediction_file(predictions, arguments["prediction"])["cases"]
    keys = arguments["keys"]
    if keys not in KEYS:
        raise SystemExit(f"keys {keys!r} is not one of {KEYS}")
    return given if keys == "case_id" else restore_case_ids(load_cases(truth), given)


def bootstrap_arguments(arguments):
    for name in ("bootstrap_b", "bootstrap_seed"):
        if type(arguments[name]) is not int:
            raise SystemExit(f"argument {name!r} is not an integer: {arguments[name]!r}")
    return arguments["bootstrap_b"], arguments["bootstrap_seed"]


def score_rca(predictions, truth, arguments):
    from tracebench.score_rca import score_rca as benchmark_score_rca

    b, seed = bootstrap_arguments(arguments)
    prediction = {"cases": rankings_by_case_id(predictions, truth, arguments)}
    return benchmark_score_rca(truth, prediction, b, seed)


def run_averaged(predictions, truth, arguments):
    from run_averaged import score_ranking

    b, seed = bootstrap_arguments(arguments)
    return score_ranking(truth, rankings_by_case_id(predictions, truth, arguments), b, seed)


def score_rca_trace(predictions, truth, arguments):
    from per_trace import score_readings

    b, seed = bootstrap_arguments(arguments)
    ranking = prediction_file(predictions, arguments["prediction"])
    return score_readings(truth, ranking, b, seed)


def reference_rows_trace(predictions, truth, arguments):
    from per_trace import score_reference_rows

    b, seed = bootstrap_arguments(arguments)
    rows, broadcast = arguments["rows"], arguments["broadcast"]
    if not isinstance(rows, dict) or not isinstance(broadcast, dict):
        raise SystemExit("arguments 'rows' and 'broadcast' are tables, each keyed by a row's name")
    if not rows and not broadcast:
        raise SystemExit("no row is asked for")
    ranking = prediction_file(predictions, arguments["selection_of"])
    rankings = {name: prediction_file(predictions, file) for name, file in broadcast.items()}
    return score_reference_rows(truth, ranking, rows, rankings, b, seed)


def score_topology(predictions, truth, arguments):
    from service_graph import topology_row

    return topology_row(truth)


def score_service_graphs(predictions, truth, arguments):
    from service_graph import score_graphs

    cuts = arguments["cuts"]
    if not isinstance(cuts, list) or not cuts:
        raise SystemExit(f"argument 'cuts' is not a list of numbers: {cuts!r}")
    for cut in cuts:
        if type(cut) not in (int, float):
            raise SystemExit(f"argument 'cuts' holds {cut!r}, which is not a number")
    graphs = prediction_file(predictions, arguments["prediction"])["cases"]
    return score_graphs(truth, graphs, [float(cut) for cut in cuts])


def grouped_scores(predictions, arguments):
    """`{name: [the score each of a group's files holds]}`."""
    groups = arguments["groups"]
    if not isinstance(groups, dict) or not groups:
        raise SystemExit("argument 'groups' is not a table of lists of file names")
    found = {}
    for name, files in groups.items():
        if not isinstance(files, list) or not files:
            raise SystemExit(f"group {name!r} is not a list of file names")
        found[name] = [prediction_file(predictions, file) for file in files]
    return found


def pool_rca(predictions, truth, arguments):
    from tracebench.score_rca import pool

    b, seed = bootstrap_arguments(arguments)
    groups = grouped_scores(predictions, arguments)
    return {name: pool(scores, b, seed) for name, scores in groups.items()}


def pool_run_averaged(predictions, truth, arguments):
    from run_averaged import pool_scores

    b, seed = bootstrap_arguments(arguments)
    groups = grouped_scores(predictions, arguments)
    return {name: pool_scores(scores, b, seed) for name, scores in groups.items()}


def pool_rca_trace(predictions, truth, arguments):
    from tracebench.score_rca_trace import pool

    b, seed = bootstrap_arguments(arguments)
    groups = grouped_scores(predictions, arguments)
    return {name: pool(rows, b, seed) for name, rows in groups.items()}


def pool_service_graphs(predictions, truth, arguments):
    from service_graph import pool_scores

    groups = grouped_scores(predictions, arguments)
    return {name: pool_scores(scores) for name, scores in groups.items()}


# call name -> (function, the arguments its --args file holds)
def pool_topology(predictions, truth, arguments):
    from service_graph import pool_reference

    groups = grouped_scores(predictions, arguments)
    return {name: pool_reference(results) for name, results in groups.items()}


_RANKING_ARGUMENTS = ("prediction", "keys", "bootstrap_b", "bootstrap_seed")
_POOL_ARGUMENTS = ("groups", "bootstrap_b", "bootstrap_seed")


def method_readable_files(predictions, truth, arguments):
    from tracebench.allowlist import method_readable_files as benchmark_method_readable_files

    return {"files": benchmark_method_readable_files(truth)}


CALLS = {
    "score_rca": (score_rca, _RANKING_ARGUMENTS),
    "run_averaged": (run_averaged, _RANKING_ARGUMENTS),
    "score_rca_trace": (score_rca_trace, ("prediction", "bootstrap_b", "bootstrap_seed")),
    "score_service_graphs": (score_service_graphs, ("prediction", "cuts")),
    "reference_rows_trace": (
        reference_rows_trace,
        ("selection_of", "rows", "broadcast", "bootstrap_b", "bootstrap_seed"),
    ),
    "score_topology": (score_topology, ()),
    "pool_rca": (pool_rca, _POOL_ARGUMENTS),
    "pool_run_averaged": (pool_run_averaged, _POOL_ARGUMENTS),
    "pool_rca_trace": (pool_rca_trace, _POOL_ARGUMENTS),
    "pool_service_graphs": (pool_service_graphs, ("groups",)),
    "pool_topology": (pool_topology, ("groups",)),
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
