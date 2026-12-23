"""Tests that run a scoring program for real, in a built scoring environment.

Skipped on a machine that has not built one (`tbh bench env build`); required in the test
workflow's scoring job. They use a hand-written root-cause corpus of four labelled cases, so
they need no dataset. Covered: acceptance scenario 37 (the environment holds exactly the pinned
benchmark; the output carries the benchmark's own result unchanged, with provenance) and
scenario 38 (the summary check, run against the benchmark's own function)."""

import json
import subprocess
from pathlib import Path

import pytest

from tbharness.bench import call, envs, summarycheck

ROOT = Path(__file__).resolve().parents[1]

SERVICES = ["svc-a", "svc-b", "svc-c", "svc-d", "svc-e", "svc-f"]
CASES = [  # written out of time order: case folders are numbered by injection time
    ("late", "svc-d", "delay", 400.0),
    ("early", "svc-a", "delay", 100.0),
    ("third", "svc-c", "loss", 300.0),
    ("second", "svc-b", "loss", 200.0),
]
BY_POSITION = {"case-00": "early", "case-01": "second", "case-02": "third", "case-03": "late"}
RANKINGS = {  # early: first; second: third; third: not ranked at all; late: absent from its ranking
    "early": ["svc-a", "svc-b", "svc-c"],
    "second": ["svc-a", "svc-c", "svc-b"],
    "late": ["svc-a", "svc-b", "svc-c"],
}
ARGUMENTS = {
    "prediction": "ranking.json",
    "keys": "case_id",
    "bootstrap_b": 200,
    "bootstrap_seed": 0,
}


@pytest.fixture
def corpus(tmp_path):
    """A corpus folder holding only what the root-cause scorer reads."""
    folder = tmp_path / "seed=0"
    (folder / "labels").mkdir(parents=True)
    cases = [
        {
            "case_id": case_id,
            "root_cause_component": root,
            "fault_kind": kind,
            "inject_time_s": inject,
            "end_time_s": inject + 60.0,
        }
        for case_id, root, kind, inject in CASES
    ]
    (folder / "labels" / "cases.json").write_text(json.dumps({"cases": cases}), encoding="utf-8")
    services = [{"index": i, "name": name, "kind": 1} for i, name in enumerate(SERVICES)]
    services.append({"index": len(SERVICES), "name": "client", "kind": 2})  # not a candidate
    (folder / "instantiation.json").write_text(
        json.dumps({"topology": {"services": services}}), encoding="utf-8"
    )
    return folder


def _score(pin, tmp_path, corpus, name, cases, call_name, **changed):
    predictions = tmp_path / f"predictions-{name}"
    predictions.mkdir()
    (predictions / "ranking.json").write_text(json.dumps({"cases": cases}), encoding="utf-8")
    arguments = tmp_path / f"args-{name}.json"
    arguments.write_text(json.dumps({**ARGUMENTS, **changed}), encoding="utf-8")
    out = tmp_path / f"out-{name}.json"
    return call.score(ROOT, pin, "rootcause-case", call_name, predictions, corpus, arguments, out)


def test_every_environment_holds_exactly_the_pinned_benchmark(scoring_pin):
    for environment in scoring_pin.environments():
        facts = envs.check(environment)
        assert facts["benchmark"] == {"version": scoring_pin.version, "commit": scoring_pin.commit}
        assert facts["python"].startswith(f"{environment.python}.")
        assert (
            envs.problems(envs.inspect(envs.interpreter(environment), environment), environment)
            == []
        )


def test_a_scenario_is_scored_by_the_interpreter_of_its_own_environment(
    scoring_pin, tmp_path, corpus
):
    """The output of a scoring program says which interpreter ran it: for each scenario it
    is the one the pin table states for the environment the scenario is scored in."""
    for scenario in sorted(scoring_pin.programs):
        (tmp_path / scenario).mkdir()
        arguments = tmp_path / scenario / "args.json"
        arguments.write_text("{}", encoding="utf-8")
        result = call.score(
            ROOT,
            scoring_pin,
            scenario,
            "method_readable_files",
            tmp_path / scenario,
            corpus,
            arguments,
            tmp_path / scenario / "out.json",
        )
        expected = scoring_pin.scored_in(scenario).python
        assert result["environment"]["python"].startswith(f"{expected}."), scenario


def test_score_rca_output_is_the_benchmarks_with_provenance(scoring_pin, tmp_path, corpus):
    result = _score(scoring_pin, tmp_path, corpus, "a", RANKINGS, "score_rca")
    assert result["benchmark"] == {"version": scoring_pin.version, "commit": scoring_pin.commit}
    assert result["call"] == {"name": "score_rca", "args": ARGUMENTS}
    assert sorted(result["program"]["files"]) == [
        "per_trace.py",
        "program.py",
        "run_averaged.py",
        "service_graph.py",
    ]
    assert all(h.startswith("sha256:") for h in result["program"]["files"].values())
    assert set(result["environment"]) == {"python", "numpy"}
    output = result["output"]
    assert output["corpus_dir_name"] == "seed=0"
    assert output["metrics"] == {"ac@1": 0.25, "ac@3": 0.5, "ac@5": 0.5, "avg@5": 0.4, "n_cases": 4}
    assert output["n_missing"] == 1
    assert output["random"]["n_candidates"] == len(SERVICES)
    assert [row["rank"] for row in output["cases"]] == [None, 1, None, 3]  # in label order


def test_run_averaged_equals_score_rca_when_every_case_has_one_run(scoring_pin, tmp_path, corpus):
    """The property the lab's aggregation is built to have: with one run per case it gives the
    benchmark's own metrics and the benchmark's own bootstrap intervals, to the last bit."""
    single = _score(scoring_pin, tmp_path, corpus, "single", RANKINGS, "score_rca")["output"]
    runs = {case: [ranking] for case, ranking in RANKINGS.items()}
    averaged = _score(scoring_pin, tmp_path, corpus, "runs", runs, "run_averaged")["output"]
    assert call.first_difference(averaged["metrics"], single["metrics"]) is None
    assert call.first_difference(averaged["bootstrap"], single["bootstrap"]) is None
    assert averaged["random"] == single["random"]


def test_run_averaged_by_hand(scoring_pin, tmp_path, corpus):
    runs = {
        "early": [["svc-a"], ["svc-b", "svc-a"], None, ["svc-a"]],  # ranks 1, 2, failed, 1
        "second": [["svc-c"], ["svc-c"], ["svc-c"], ["svc-c"]],  # never ranked
    }
    output = _score(scoring_pin, tmp_path, corpus, "hand", runs, "run_averaged")["output"]
    by_case = {row["case_id"]: row for row in output["cases"]}
    assert by_case["early"]["ranks_per_run"] == [1, 2, None, 1]
    assert by_case["early"]["n_failed_runs"] == 1
    assert by_case["early"]["hit_rate"]["ac@1"] == 0.5
    assert by_case["early"]["hit_rate"]["ac@3"] == 0.75
    assert by_case["second"]["hit_rate"]["ac@5"] == 0.0
    assert output["metrics"]["ac@1"] == 0.125  # the mean over the four labelled cases
    assert output["n_missing"] == 2


def _pool(pin, tmp_path, name, call_name, groups, **arguments):
    """Run a pooling call over scores given as documents: `{group: [score, ...]}`."""
    folder = tmp_path / f"scores-{name}"
    folder.mkdir()
    files = {}
    for group, scores in groups.items():
        files[group] = []
        for index, score in enumerate(scores):
            (folder / f"{group}-{index}.json").write_text(json.dumps(score), encoding="utf-8")
            files[group].append(f"{group}-{index}.json")
    given = tmp_path / f"pool-args-{name}.json"
    given.write_text(json.dumps({"groups": files, **arguments}), encoding="utf-8")
    (tmp_path / "no-truth").mkdir(exist_ok=True)
    out = tmp_path / f"pooled-{name}.json"
    return call.score(
        ROOT, pin, "rootcause-case", call_name, folder, tmp_path / "no-truth", given, out
    )["output"]


BOOTSTRAP = {"bootstrap_b": 200, "bootstrap_seed": 0}


def test_pooling_one_corpus_gives_its_own_table_and_two_give_both_their_cases(
    scoring_pin, tmp_path, corpus
):
    """`pool_rca` is the benchmark's own pooling of scores, with no truth read: the cases of
    the corpora concatenated, and the same bootstrap."""
    single = _score(scoring_pin, tmp_path, corpus, "single", RANKINGS, "score_rca")["output"]
    pooled = _pool(
        scoring_pin, tmp_path, "a", "pool_rca", {"one": [single], "two": [single] * 2}, **BOOTSTRAP
    )
    assert sorted(pooled) == ["one", "two"]
    assert call.first_difference(pooled["one"]["metrics"], single["metrics"]) is None
    assert call.first_difference(pooled["one"]["bootstrap"], single["bootstrap"]) is None
    assert pooled["two"]["metrics"]["n_cases"] == 2 * single["metrics"]["n_cases"]
    assert pooled["two"]["metrics"]["ac@1"] == single["metrics"]["ac@1"]
    assert pooled["two"]["pooled_from"] == ["seed=0", "seed=0"]


def test_pooled_run_averaged_equals_pooled_score_rca_when_every_case_has_one_run(
    scoring_pin, tmp_path, corpus
):
    single = _score(scoring_pin, tmp_path, corpus, "single", RANKINGS, "score_rca")["output"]
    runs = {case: [ranking] for case, ranking in RANKINGS.items()}
    averaged = _score(scoring_pin, tmp_path, corpus, "runs", runs, "run_averaged")["output"]
    plain = _pool(scoring_pin, tmp_path, "p", "pool_rca", {"g": [single] * 2}, **BOOTSTRAP)
    lab = _pool(scoring_pin, tmp_path, "l", "pool_run_averaged", {"g": [averaged] * 2}, **BOOTSTRAP)
    assert call.first_difference(lab["g"]["metrics"], plain["g"]["metrics"]) is None
    assert call.first_difference(lab["g"]["bootstrap"], plain["g"]["bootstrap"]) is None
    assert lab["g"]["n_missing"] == plain["g"]["n_missing"] == 2
    assert lab["g"]["n_failed_runs"] == 0


def test_pooled_service_graphs_are_the_mean_over_every_case(scoring_pin, tmp_path):
    def score(values):
        cases = [
            {"auroc": 0.5, "by_tau": {"0.1": {"precision": v, "recall": v, "f1": v}}}
            for v in values
        ]
        return {"taus": [0.1], "cases": cases}

    pooled = _pool(
        scoring_pin, tmp_path, "g", "pool_service_graphs", {"g": [score([0.0, 1.0]), score([0.5])]}
    )
    assert pooled["g"] == {
        "tau": 0.1,
        "n_cases": 3,
        "mean": {"precision": 0.5, "recall": 0.5, "f1": 0.5, "auroc": 0.5},
    }
    # scores at different cuts are no one row
    other = score([0.5]) | {"taus": [0.5]}
    with pytest.raises(call.ScoringFailed, match="not each of one cut, the same in all"):
        _pool(scoring_pin, tmp_path, "h", "pool_service_graphs", {"g": [score([0.5]), other]})


def test_a_pooled_topology_row_is_each_corpuss_row_once_for_each_of_its_cases(
    scoring_pin, tmp_path
):
    """Beside a service graph's pooled row the earlier report put the deployment topology's:
    the mean, over every case, of the row of the case's corpus."""

    def held(n_cases, value):
        row = {"precision": value, "recall": value, "f1": value, "auroc": 1.0, "more": "kept out"}
        return {"n_cases": n_cases, "row": row}

    pooled = _pool(scoring_pin, tmp_path, "t", "pool_topology", {"g": [held(3, 1.0), held(1, 0.0)]})
    assert pooled["g"] == {"precision": 0.75, "recall": 0.75, "f1": 0.75, "auroc": 1.0}
    with pytest.raises(call.ScoringFailed, match="hold no case to take a mean over"):
        _pool(scoring_pin, tmp_path, "u", "pool_topology", {"g": [held(0, 1.0)]})


@pytest.mark.parametrize(
    "rows, broadcast, fault",
    [
        ({"a": {"mode": "arm", "hop0": True}}, {}, "mode 'arm' is not one the scorer takes"),
        ({"a": {"mode": "random", "hop0": 0}}, {}, "hop0 is 0, not true or false"),
        ({"a": {"mode": "random"}}, {}, "does not hold exactly 'mode' and 'hop0'"),
        (
            {"a": {"mode": "random", "hop0": False}},
            {"a": "ranking.json"},
            "'a' is asked both as a row and as a broadcast row",
        ),
        ({}, {}, "no row is asked for"),
        ({"a": {"mode": "random", "hop0": False}}, {"b": "../x.json"}, "is not a file name inside"),
    ],
)
def test_a_reference_row_asked_for_wrongly_is_refused_before_truth_is_read(
    scoring_pin, tmp_path, corpus, rows, broadcast, fault
):
    """The corpus of this test holds no trace labels and no view: a call that reached the
    scorer would fail on that, and not with the refusal that names what was asked."""
    predictions = tmp_path / "predictions"
    predictions.mkdir()
    (predictions / "ranking.json").write_text(json.dumps({"cases": {}}), encoding="utf-8")
    arguments = tmp_path / "args.json"
    asked = {"selection_of": "ranking.json", "rows": rows, "broadcast": broadcast, **BOOTSTRAP}
    arguments.write_text(json.dumps(asked), encoding="utf-8")
    with pytest.raises(call.ScoringFailed, match=fault):
        call.score(
            ROOT,
            scoring_pin,
            "rootcause-trace",
            "reference_rows_trace",
            predictions,
            corpus,
            arguments,
            tmp_path / "out.json",
        )


def test_a_pooling_call_refuses_a_group_that_is_no_list_of_files(scoring_pin, tmp_path):
    with pytest.raises(call.ScoringFailed, match="group 'g' is not a list of file names"):
        _pool(scoring_pin, tmp_path, "e", "pool_rca", {"g": []}, **BOOTSTRAP)


def test_rankings_keyed_by_position_are_mapped_back_on_the_truth_side(
    scoring_pin, tmp_path, corpus
):
    positional = {
        position: RANKINGS[case] for position, case in BY_POSITION.items() if case in RANKINGS
    }
    by_id = _score(scoring_pin, tmp_path, corpus, "id", RANKINGS, "score_rca")["output"]
    by_position = _score(
        scoring_pin, tmp_path, corpus, "position", positional, "score_rca", keys="position"
    )["output"]
    assert call.first_difference(by_position, by_id) is None


def test_a_ranking_for_an_unknown_case_folder_is_refused(scoring_pin, tmp_path, corpus):
    with pytest.raises(call.ScoringFailed, match="case-09"):
        _score(
            scoring_pin, tmp_path, corpus, "x", {"case-09": ["svc-a"]}, "score_rca", keys="position"
        )


@pytest.mark.parametrize("missing", sorted(ARGUMENTS))
def test_a_call_argument_left_out_is_refused_naming_it(scoring_pin, tmp_path, corpus, missing):
    predictions = tmp_path / "predictions"
    predictions.mkdir()
    (predictions / "ranking.json").write_text(json.dumps({"cases": RANKINGS}), encoding="utf-8")
    arguments = tmp_path / "args.json"
    arguments.write_text(
        json.dumps({k: v for k, v in ARGUMENTS.items() if k != missing}), encoding="utf-8"
    )
    with pytest.raises(call.ScoringFailed, match=f"argument '{missing}' is missing"):
        call.score(
            ROOT,
            scoring_pin,
            "rootcause-case",
            "score_rca",
            predictions,
            corpus,
            arguments,
            tmp_path / "o",
        )


def test_an_unknown_call_argument_or_call_is_refused(scoring_pin, tmp_path, corpus):
    with pytest.raises(call.ScoringFailed, match="unknown argument"):
        _score(scoring_pin, tmp_path, corpus, "a", RANKINGS, "score_rca", floor=0.05)
    with pytest.raises(call.ScoringFailed, match="'score_corpus' is not one of"):
        _score(scoring_pin, tmp_path, corpus, "b", RANKINGS, "score_corpus")


def test_a_benchmark_on_the_callers_path_does_not_stand_in(
    scoring_pin, tmp_path, corpus, monkeypatch
):
    """A second copy of the benchmark on the caller's path is not the one that scores: the
    launcher starts the interpreter without PYTHONPATH. And a program started some other way,
    with the path honoured, refuses a benchmark loaded from outside its environment."""
    impostor = tmp_path / "impostor" / scoring_pin.module
    impostor.mkdir(parents=True)
    (impostor / "__init__.py").write_text(f'__version__ = "{scoring_pin.version}"\n')
    monkeypatch.setenv("PYTHONPATH", str(impostor.parent))
    result = _score(scoring_pin, tmp_path, corpus, "a", RANKINGS, "score_rca")
    assert result["benchmark"]["commit"] == scoring_pin.commit
    assert result["output"]["metrics"]["n_cases"] == 4
    command = [
        str(envs.interpreter(scoring_pin.scored_in("rootcause-case"))),
        "-B",  # but not -E: PYTHONPATH is honoured
        str(ROOT / scoring_pin.program("rootcause-case")),
        *("--call", "score_rca"),
        *("--predictions", str(tmp_path / "predictions-a")),
        *("--truth", str(corpus)),
        *("--args", str(tmp_path / "args-a.json")),
        *("--out", str(tmp_path / "refused.json")),
    ]
    done = subprocess.run(command, capture_output=True, text=True)
    assert done.returncode != 0
    assert "outside this environment" in done.stderr
    assert not (tmp_path / "refused.json").exists()


@pytest.mark.parametrize(
    "scenario",
    [
        "structure-population",
        "structure-sequence",
        "rootcause-case",
        "rootcause-trace",
        "rootcause-servicegraph",
    ],
)
def test_the_benchmark_lists_what_a_method_may_read(scoring_pin, tmp_path, corpus, scenario):
    """The list the harness builds a method's inputs from is the benchmark's own
    (`allowlist.method_readable_files`): the files under its readable prefixes, and none of
    the labels beside them."""
    for name in ("views/end-request/model-vocab.json", "raw/shard-0.json", "topology/prior.json"):
        (corpus / name).parent.mkdir(parents=True, exist_ok=True)
        (corpus / name).write_text("{}", encoding="utf-8")
    files = call.method_readable_files(ROOT, scoring_pin, scenario, corpus, tmp_path / "work")
    assert files == ["raw/shard-0.json", "views/end-request/model-vocab.json"]


def test_the_scoring_environments_lock_names_the_benchmark(scoring_pin):
    for environment in scoring_pin.environments():
        lock = envs.lock(environment)
        lines = lock.splitlines()
        assert f"{scoring_pin.distribution}=={scoring_pin.version}" in lines
        assert any(line.startswith("numpy==") for line in lines) and "/" not in lock


def test_the_summary_check_reproduces_the_kept_file(scoring_pin):
    """Scenario 38, first half: run against the benchmark's own function, the check finds no
    differing value, and what it would keep is exactly what the repository keeps."""
    document, differing = summarycheck.run(ROOT, scoring_pin)
    assert differing == []
    assert document == summarycheck.read(summarycheck.kept_path(ROOT, scoring_pin))
