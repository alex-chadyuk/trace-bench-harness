"""Summaries of per-seed values.

`five_seed_summary` is the summary a published table shows: the mean, the sample standard
deviation and three quantiles of the values the benchmark's scoring produced for the seeds of
one cell. It is computed here, not by the benchmark, so that a table regenerates from the
record alone (PRD Non-Negotiable 6). It makes exactly the calls the benchmark's `headline`
makes, on the same kind of array, and is checked against `headline` bit for bit when a
benchmark version's scoring environment is added (`tbh bench check-summary`); the values
compared are kept in `benchmarks/<version>/summary-check.json` and a test recomputes them.

Do not replace a call here with another that "computes the same thing": Python's
`statistics` module, for one, gives a mean that differs in the last digits.

`exploratory_summary` is the mean and range shown for fewer seeds. It has no counterpart in
the benchmark and never shares a column with the five-seed summary.
"""

from __future__ import annotations

import numpy as np

from .errors import Refusal

MIN_SEEDS = 5
QUANTILES = (("p10", 0.1), ("p50", 0.5), ("p90", 0.9))


class TooFewSeeds(Refusal):
    """A five-seed summary was asked of fewer than five values."""


def _array(values):
    array = np.asarray([float(value) for value in values], dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError("a summary is of finite values")
    return array


def five_seed_summary(values):
    """Mean, sample standard deviation and the 10th, 50th and 90th percentiles of per-seed
    values. Refused for fewer than five, as the benchmark's own summary is."""
    array = _array(values)
    if len(array) < MIN_SEEDS:
        raise TooFewSeeds(f"a summary needs at least {MIN_SEEDS} seeds, not {len(array)}")
    return {
        "n_seeds": int(len(array)),
        "mean": float(array.mean()),
        "std": float(array.std(ddof=1)),
        **{name: float(np.quantile(array, q)) for name, q in QUANTILES},
    }


def exploratory_summary(values):
    """Mean and range of one or more per-seed values: the exploratory view's summary."""
    array = _array(values)
    if len(array) == 0:
        raise ValueError("a summary needs at least one value")
    return {
        "n_seeds": int(len(array)),
        "mean": float(array.mean()),
        "low": float(array.min()),
        "high": float(array.max()),
    }
