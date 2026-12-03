"""Acceptance scenario 38, the half that needs no scoring environment: the harness's five-seed
summary reproduces every value kept from the check against the benchmark's own, bit for bit.

The kept values are in `benchmarks/<version>/summary-check.json`, as hexadecimal floats. They
were written by `tbh bench check-summary`, which ran the benchmark's `headline` in that
version's scoring environment. `tests/test_scoring_env.py` repeats that run where the
environment is built."""

import statistics
from pathlib import Path

import pytest

from tbharness import summary
from tbharness.bench import pins, summarycheck

ROOT = Path(__file__).resolve().parents[1]

PINS = pins.load(ROOT)


@pytest.mark.parametrize("version", sorted(PINS))
def test_every_kept_value_is_reproduced(version):
    document = summarycheck.read(summarycheck.kept_path(ROOT, PINS[version]))
    assert document["benchmark"] == {"version": version, "commit": PINS[version].commit}
    assert len(document["vectors"]) >= 100
    assert summarycheck.differing(document) == []


@pytest.mark.parametrize("version", sorted(PINS))
def test_the_kept_vectors_are_the_fixed_set(version):
    document = summarycheck.read(summarycheck.kept_path(ROOT, PINS[version]))
    kept = [row["values"] for row in document["vectors"]]
    assert kept == [[v.hex() for v in vector] for vector in summarycheck.check_vectors()]


def test_a_changed_kept_value_is_noticed():
    document = summarycheck.read(summarycheck.kept_path(ROOT, PINS[sorted(PINS)[0]]))
    row = next(r for r in document["vectors"] if r["std"] != (0.0).hex())
    row["std"] = (float.fromhex(row["std"]) * (1 + 2**-52)).hex()  # one unit in the last place
    found = summarycheck.differing(document)
    assert [field for _, field, _, _ in found] == ["std"]


def test_fewer_than_five_seeds_is_refused():
    with pytest.raises(summary.TooFewSeeds, match="at least 5 seeds, not 4"):
        summary.five_seed_summary([0.1, 0.2, 0.3, 0.4])


def test_five_seeds_by_hand():
    got = summary.five_seed_summary([1.0, 2.0, 3.0, 4.0, 5.0])
    assert got == {
        "n_seeds": 5,
        "mean": 3.0,
        "std": 2.5**0.5,
        "p10": 1.4,
        "p50": 3.0,
        "p90": 4.6,
    }


def test_a_value_that_is_not_finite_is_refused():
    with pytest.raises(ValueError, match="finite"):
        summary.five_seed_summary([0.1, 0.2, 0.3, 0.4, float("nan")])


def test_the_exploratory_summary_is_a_mean_and_a_range():
    assert summary.exploratory_summary([0.25, 0.75]) == {
        "n_seeds": 2,
        "mean": 0.5,
        "low": 0.25,
        "high": 0.75,
    }
    assert set(summary.exploratory_summary([0.5])) & {"std", "p10", "p50", "p90"} == set()
    with pytest.raises(ValueError):
        summary.exploratory_summary([])


def test_the_statistics_module_would_not_do():
    """Why the summary is numpy's arithmetic and nothing else: on some kept vector the standard
    library's mean differs from the benchmark's in the last digits."""
    document = summarycheck.read(summarycheck.kept_path(ROOT, PINS[sorted(PINS)[0]]))
    differing = sum(
        statistics.fmean(float.fromhex(v) for v in row["values"]).hex() != row["mean"]
        or statistics.mean(float.fromhex(v) for v in row["values"]).hex() != row["mean"]
        for row in document["vectors"]
    )
    assert differing > 0
