# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench-rca (MIT) -- see NOTICE
"""Lab-written score-side code for per-trace rankings, around the benchmark's per-trace scorer.

A per-trace ranking holds, for every failed trace a rank run read, the services and the
window positions it reached under each of its readings, with the selection it was made on:
the context before the window, the length a trace was cut to, which traces of a case were
read and how many, and per case the traces it read and the ones it skipped.

The benchmark's scorer (`tracebench.score_rca_trace.score`) scores one reading at a time
against the per-trace labels, given that selection, and checks the selection against its own.
`score_readings` is what stands between the two: the selection header, one prediction per
reading the ranking holds, and the scorer's result for each, without its rows per trace,
under the row name `<arm>/<reading>`.

The rows a per-trace score file of the earlier harness holds beside those are no reading
of the arm's ranking: the scorer computed them with no prediction (the call-tree floor and
the two expectations) or from another roster entry's case-level ranking, applied to every
failed trace (a *broadcast* row). Each is computed for a selection all the same, since the
scorer scores the traces an arm read. `score_reference_rows` gives them: it takes a
per-trace ranking for its selection and for nothing else.

No metric is defined in this file: every number is the benchmark's.
"""

from __future__ import annotations

from tracebench.score_rca_trace import load_inputs, score

ARM = "arm"  # the scorer's mode for a prediction a method made
NO_PREDICTION = ("topology", "random", "callees")  # the scorer's modes that take none
BROADCAST = "broadcast"  # its mode for a case-level ranking applied to every failed trace
UPSTREAM_ONLY = "hop1"  # the one reading scored without the failed position's own service
# A reading, and the keys of a trace's entry that hold its services and its positions.
READING_KEYS = {
    "hop1": ("s", "p"),
    "hop0": ("s0", "p0"),
    "source": ("ss", "ps"),
    "earliest": ("s", "p"),
}
# What a ranking holds that was written before a ranking listed its readings.
FIRST_READINGS = ("hop1", "hop0")


def readings_of(ranking):
    """The readings a ranking holds, in its own order."""
    listed = ranking["readings"] if "readings" in ranking else FIRST_READINGS
    unknown = [reading for reading in listed if reading not in READING_KEYS]
    if unknown or not listed:
        raise ValueError(
            f"the ranking lists the readings {list(listed)}; known: {sorted(READING_KEYS)}"
        )
    return tuple(listed)


def selection(ranking):
    """The selection a ranking was made on, as the scorer checks it against its own."""
    return {
        "c": int(ranking["c"]),
        "max_len": int(ranking["max_len"]),
        "select": ranking["select"],
        "cap": int(ranking["cap"]),
        "selected": {name: list(case["selected"]) for name, case in ranking["cases"].items()},
        "skipped": {name: list(case["skipped"]) for name, case in ranking["cases"].items()},
    }


def prediction_of(ranking, reading):
    """One reading of a ranking, in the form the scorer takes."""
    services, positions = READING_KEYS[reading]
    return {
        "services": list(ranking["services"]),
        "cases": {
            name: {
                trace: {"s": list(reached[services]), "p": list(reached[positions])}
                for trace, reached in case["traces"].items()
            }
            for name, case in ranking["cases"].items()
        },
    }


def score_readings(truth, ranking, bootstrap_b, bootstrap_seed):
    """`{"rows": {"<arm>/<reading>": the scorer's result}}` for every reading of a ranking.
    The corpus's view and labels are read once for all of them."""
    chosen = selection(ranking)
    inputs = load_inputs(truth, chosen)
    rows = {}
    for reading in readings_of(ranking):
        result = score(
            truth,
            chosen,
            prediction_of(ranking, reading),
            ARM,
            reading != UPSTREAM_ONLY,
            bootstrap_b,
            bootstrap_seed,
            inputs=inputs,
        )
        del result["traces"]  # one row per trace: the earlier score file holds none either
        rows[f"{ranking['arm']}/{reading}"] = result
    return {"rows": rows}


def score_reference_rows(truth, ranking, rows, case_rankings, bootstrap_b, bootstrap_seed):
    """`{"rows": {name: the scorer's result}}` for rows that are no reading of an arm, on the
    selection of `ranking`: nothing else of that ranking is read. `rows` is `{name: {"mode":
    one of NO_PREDICTION, "hop0": whether the failed position's own service counts}}`, each
    scored with no prediction. `case_rankings` is `{name: a case-level ranking}`, each
    scored as a broadcast row, which the scorer is asked without that flag, as the earlier
    harness asked it. The corpus's view and labels are read once for all of them."""
    for name, asked in rows.items():
        if not isinstance(asked, dict) or sorted(asked) != ["hop0", "mode"]:
            raise SystemExit(f"row {name!r} does not hold exactly 'mode' and 'hop0'")
        if asked["mode"] not in NO_PREDICTION:
            raise SystemExit(
                f"row {name!r}: mode {asked['mode']!r} is not one the scorer takes with no "
                f"prediction {NO_PREDICTION}"
            )
        if type(asked["hop0"]) is not bool:
            raise SystemExit(f"row {name!r}: hop0 is {asked['hop0']!r}, not true or false")
    twice = sorted(set(rows) & set(case_rankings))
    if twice:
        raise SystemExit(f"{twice[0]!r} is asked both as a row and as a broadcast row")
    chosen = selection(ranking)
    inputs = load_inputs(truth, chosen)
    asked = [(name, None, found["mode"], found["hop0"]) for name, found in rows.items()]
    asked += [(name, given, BROADCAST, False) for name, given in case_rankings.items()]
    found = {}
    for name, prediction, mode, hop0 in asked:
        result = score(
            truth, chosen, prediction, mode, hop0, bootstrap_b, bootstrap_seed, inputs=inputs
        )
        del result["traces"]  # one row per trace: the earlier score file holds none either
        found[name] = result
    return {"rows": found}
