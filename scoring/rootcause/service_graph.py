# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench-rca (MIT) -- see NOTICE
"""Lab-written score-side code for a method's service graphs, around the benchmark's scorer.

A graph prediction holds, for every case of a corpus, the graph over services a method
learned for it: a listing of directed pairs, each with a score, or nothing where every run
of the case failed. The benchmark's scorer (`tracebench.score_service.score_service`) scores
one graph against the corpus's service view. `score_graphs` is what stands between the two:
for each case the area under the curve of the whole listing, and at each cut the scorer's
directed precision, recall and F1 of the pairs whose score is above the cut; then the mean
of each over the cases, which is the corpus's number.

The deployment topology, which a score file of the earlier harness holds beside those, is
scored with no prediction: `topology_row` is the scorer's numbers for the benchmark's own
reading of it (`topology_reference`). `pool_reference` is how the earlier report put
several corpora's rows of it beside a pooled row: the mean over every case.

No metric is defined in this file: every number is the benchmark's, or a mean of them.
"""

from __future__ import annotations

import numpy as np
from tracebench.score_rca import load_cases
from tracebench.score_service import score_service, topology_reference

METRICS = ("precision", "recall", "f1")
NO_GRAPH = {"directed": [], "bidirected": []}  # a case with no learned graph: nothing listed


def at_cut(prediction, cut):
    """The pairs of a listing whose score is strictly above the cut."""
    kept = [edge for edge in prediction["directed"] if edge["score"] > cut]
    return {"directed": kept, "bidirected": []}


def score_case(truth, prediction, cuts):
    """One case: how many pairs its graph lists, the area under the curve of the whole
    listing, and the scorer's directed numbers at each cut."""
    if prediction is None:
        prediction = NO_GRAPH
    whole = score_service(truth, prediction)
    by_cut = {}
    for cut in cuts:
        found = score_service(truth, at_cut(prediction, cut))["directed"]
        by_cut[repr(cut)] = {metric: found[metric] for metric in METRICS}
    return {
        "n_pairs_listed": len(prediction["directed"]),
        "auroc": whole["auroc"]["directed"],
        "by_tau": by_cut,
    }


def mean_over(rows, key):
    """The mean of one number over the cases, or nothing where a case has none."""
    values = [row[key] for row in rows]
    return None if any(value is None for value in values) else float(np.mean(values))


def score_graphs(truth, graphs, cuts):
    """Every case's graph at every cut, in the order of the labelled cases, and the mean
    over the cases at each cut. The graphs must be those of the labelled cases, no more and
    no fewer."""
    case_ids = [case["case_id"] for case in load_cases(truth)]
    if set(graphs) != set(case_ids):
        raise SystemExit("the prediction's cases are not the labelled cases of the corpus")
    cases = [{"case_id": name, **score_case(truth, graphs[name], cuts)} for name in case_ids]
    mean_over_cases = {}
    for cut in cuts:
        rows = [{**case["by_tau"][repr(cut)], "auroc": case["auroc"]} for case in cases]
        mean_over_cases[repr(cut)] = {key: mean_over(rows, key) for key in (*METRICS, "auroc")}
    return {
        "cases": cases,
        "mean_over_cases": mean_over_cases,
        "n_cases": len(cases),
        "n_cases_without_graph": sum(case["n_pairs_listed"] == 0 for case in cases),
    }


def topology_row(truth):
    """The deployment topology of a corpus, scored as a graph over its services: the
    scorer's directed precision, recall and F1, and the area under the curve."""
    scored = score_service(truth, topology_reference(truth))
    return {
        **{metric: scored["directed"][metric] for metric in METRICS},
        "auroc": scored["auroc"]["directed"],
    }


def pool_scores(results):
    """One row over the cases of several corpora's service-graph scores, each scored at one
    cut, which must be the same in all of them: the mean of each number over every case."""
    cuts = {repr(float(cut)) for result in results for cut in result["taus"]}
    if len(cuts) != 1 or any(len(result["taus"]) != 1 for result in results):
        raise SystemExit(f"the scores are not each of one cut, the same in all: {sorted(cuts)}")
    (cut,) = cuts
    cases = [
        {**case["by_tau"][cut], "auroc": case["auroc"]}
        for result in results
        for case in result["cases"]
    ]
    return {
        "tau": float(cut),
        "n_cases": len(cases),
        "mean": {key: sum(case[key] for case in cases) / len(cases) for key in (*METRICS, "auroc")},
    }


def pool_reference(results):
    """One row, over the cases of several corpora, of a number the scorer computed once a
    corpus with no prediction: each corpus's row counted once for each of its cases, and
    the mean of each number over them, as the earlier report took it. A result is
    `{"n_cases": the corpus's cases, "row": its row}`."""
    rows = [result["row"] for result in results for _ in range(result["n_cases"])]
    if not rows:
        raise SystemExit("the corpora hold no case to take a mean over")
    return {key: sum(row[key] for row in rows) / len(rows) for key in (*METRICS, "auroc")}
