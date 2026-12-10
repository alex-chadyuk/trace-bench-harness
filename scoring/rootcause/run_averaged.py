# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench-rca (MIT) -- see NOTICE
"""Lab-written score-side code for root-cause rankings, on benchmark primitives.

Two things the benchmark has no function for:

- `restore_case_ids`: a ranking written by a method is keyed by case folder (`case-00`, ...),
  because no case identifier reaches a method. The map back is the benchmark's one positional
  rule (`tracebench.export_rca.case_dirs` over the labelled cases), applied here, on the truth
  side.
- `score_ranking`: the run-averaged aggregation for a method that ranks each case several
  times (RCD, CausalRCA). Each run's ranking is placed against the labelled root cause by the
  benchmark's own `case_ranks`; per case, AC@k is the share of the case's runs that place it
  in the first k (a failed run is a run without a hit); the reported AC@1 / 3 / 5 and Avg@5
  are the means over cases; and the interval resamples the cases with the benchmark's draws
  (the same generator, draws and percentiles as `tracebench.score_rca.bootstrap`, to which it
  is equal when the runs of every case agree).

Neither is a metric the benchmark defines and this file reimplements: a score produced here
names the call that produced it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from tracebench.export_rca import case_dirs
from tracebench.score_rca import AVG_K, KS, LEVEL, case_ranks, load_cases, random_expectation
from tracebench.score_service import deployed_services

AGGREGATION = "per-run metrics averaged over the case's runs (the authors' Res-Plot.ipynb), bootstrap over cases"


def restore_case_ids(cases, positional):
    """`{case_id: positional entry}` by the one positional rule both sides use (`case_dirs`);
    refuses an entry for a case folder that is not a labelled case's positional name. A case
    with no entry stays absent, and is scored as unranked."""
    pairs = case_dirs(cases)
    names = {name for name, _ in pairs}
    unknown = sorted(set(positional) - names)
    if unknown:
        raise ValueError(
            f"rankings for {unknown}, which are not the labelled cases' {sorted(names)}"
        )
    return {c["case_id"]: positional[name] for name, c in pairs if name in positional}


def run_hits(cases, run_rankings):
    """Per labelled case: the 1-based rank of the root cause in each run's ranking (None =
    missed or a failed run)."""
    n_runs = max([0] + [len(v) for v in run_rankings.values()])
    ranks = {c["case_id"]: [] for c in cases}
    for r in range(n_runs):
        pred = {cid: runs[r] for cid, runs in run_rankings.items() if runs[r] is not None}
        for row in case_ranks(cases, {"cases": pred}):
            ranks[row["case_id"]].append(row["rank"])
    return ranks


def hit_matrix(per_case_ranks, k_max):
    """cases x k: the share of the case's runs with the root cause in the first k (k = 1 ... k_max)."""
    out = np.zeros((len(per_case_ranks), k_max))
    for i, ranks in enumerate(per_case_ranks):
        for k in range(1, k_max + 1):
            out[i, k - 1] = (
                sum(1 for r in ranks if r is not None and r <= k) / len(ranks) if ranks else 0.0
            )
    return out


def run_averaged_metrics(hits):
    if len(hits) == 0:
        return {**{f"ac@{k}": None for k in KS}, f"avg@{AVG_K}": None, "n_cases": 0}
    mean = hits.mean(axis=0)
    return {
        **{f"ac@{k}": float(mean[k - 1]) for k in KS},
        f"avg@{AVG_K}": float(mean[:AVG_K].mean()),
        "n_cases": len(hits),
    }


def run_averaged_bootstrap(hits, b, seed):
    """`tracebench.score_rca.bootstrap`'s resampling (the same generator, draws and
    percentiles) applied to run-averaged per-case hit rates; identical to it when every run of
    every case agrees."""
    n = len(hits)
    if n == 0 or b <= 0:
        return {"b": int(b), "seed": int(seed), "level": LEVEL, "intervals": {}}
    samp = np.random.default_rng(seed).integers(0, n, size=(int(b), n))
    by_k = {k: hits[:, k - 1][samp].mean(axis=1) for k in range(1, AVG_K + 1)}
    lo, hi = (1 - LEVEL) / 2, 1 - (1 - LEVEL) / 2

    def ci(v):
        return {"low": float(np.quantile(v, lo)), "high": float(np.quantile(v, hi))}

    intervals = {f"ac@{k}": ci(by_k[k]) for k in KS}
    intervals[f"avg@{AVG_K}"] = ci(np.mean([by_k[k] for k in range(1, AVG_K + 1)], axis=0))
    return {"b": int(b), "seed": int(seed), "level": LEVEL, "intervals": intervals}


def by_fault_kind(case_rows, hits):
    kinds = sorted({r["fault_kind"] for r in case_rows if r["fault_kind"] is not None})
    return {
        kind: run_averaged_metrics(
            hits[[i for i, r in enumerate(case_rows) if r["fault_kind"] == kind]]
        )
        for kind in kinds
    }


def score_ranking(corpus_dir, run_rankings, b, seed):
    cases = load_cases(corpus_dir)
    per_case = run_hits(cases, run_rankings)
    rows = [
        {
            "case_id": c["case_id"],
            "root_cause_component": c["root_cause_component"],
            "fault_kind": c.get("fault_kind"),
            "ranks_per_run": per_case[c["case_id"]],
            "n_runs": len(per_case[c["case_id"]]),
            "n_failed_runs": sum(1 for r in (run_rankings.get(c["case_id"]) or []) if r is None),
            "missing": c["case_id"] not in run_rankings,
        }
        for c in cases
    ]
    hits = hit_matrix([r["ranks_per_run"] for r in rows], AVG_K)
    for r, h in zip(rows, hits, strict=True):
        r["hit_rate"] = {f"ac@{k}": float(h[k - 1]) for k in range(1, AVG_K + 1)}
    return {
        "axis": "ranking",
        "aggregation": AGGREGATION,
        "corpus_dir_name": Path(corpus_dir).name,
        "metrics": run_averaged_metrics(hits),
        "bootstrap": run_averaged_bootstrap(hits, b, seed),
        "random": random_expectation(len(deployed_services(corpus_dir))),
        "n_missing": sum(1 for r in rows if r["missing"]),
        "by_fault_kind": by_fault_kind(rows, hits),
        "cases": rows,
    }


def pool_scores(results, b, seed):
    """One table over the cases of several corpora's run-averaged scores: their per-case hit
    rates concatenated, the same metrics and the same bootstrap. The counterpart, for a
    method that ranks each case several times, of the benchmark's `score_rca.pool`."""
    rows = [row for result in results for row in result["cases"]]
    hits = np.array(
        [[row["hit_rate"][f"ac@{k}"] for k in range(1, AVG_K + 1)] for row in rows]
    ).reshape(len(rows), AVG_K)
    candidates = {(result.get("random") or {}).get("n_candidates") for result in results}
    return {
        "axis": "ranking",
        "aggregation": AGGREGATION,
        "pooled_from": [result.get("corpus_dir_name") for result in results],
        "n_cases_per_result": [len(result["cases"]) for result in results],
        "metrics": run_averaged_metrics(hits),
        "bootstrap": run_averaged_bootstrap(hits, b, seed),
        "random": random_expectation(candidates.pop()) if len(candidates) == 1 else None,
        "random_per_result": [result.get("random") for result in results],
        "n_missing": sum(1 for row in rows if row["missing"]),
        "n_failed_runs": sum(row["n_failed_runs"] for row in rows),
        "by_fault_kind": by_fault_kind(rows, hits),
    }
