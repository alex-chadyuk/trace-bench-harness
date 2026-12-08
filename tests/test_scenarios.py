"""Scenarios, the cut and the selection rule (PRD, rules about comparison: "the harness
chooses the threshold, the same way for every algorithm"; plan D5c and D6)."""

import pytest

from tbharness import scenarios, select
from tbharness.scenarios import base
from tbharness.scenarios import structure_population as structure

SCORES = {
    "directed": [
        {"src": "a", "dst": "b", "score": 0.5},
        {"src": "b", "dst": "c", "score": 0.07},
        {"src": "c", "dst": "a", "score": 0.0},
    ],
    "bidirected": [{"a": "a", "b": "c", "score": 0.2}],
}


def test_scenarios_are_found_by_scanning_and_an_unknown_one_is_refused():
    assert (
        scenarios.every()["structure-population"] is structure and "base" not in scenarios.every()
    )
    assert scenarios.of("structure-population") is structure
    with pytest.raises(scenarios.ScenarioRefused, match="'rootcause-case' is not a scenario"):
        scenarios.of("rootcause-case")
    for name in (
        "NAME BENCHMARKS GRAINS METRICS outputs objects derived check cut file_of call metric"
    ).split():
        assert hasattr(structure, name), name


def test_what_an_entry_writes_and_what_is_scored_follow_what_it_emits():
    assert structure.outputs("scores") == {"scores.json": "type-level-ranking"}
    assert structure.outputs("graph") == {"prediction.json": "type-level"}
    assert structure.objects("scores") == ("type-level", "type-level-ranking")
    assert structure.derived("scores") == {"type-level": "type-level-ranking"}
    assert structure.objects("graph") == ("type-level",) and structure.derived("graph") == {}
    assert structure.file_of("type-level") == "prediction.json"
    assert structure.call("type-level", "prediction.json", "session") == (
        "score_corpus",
        {"prediction": "prediction.json", "grain": "session"},
    )
    for refused in (
        lambda: structure.outputs("rankings"),
        lambda: structure.file_of("per-trace"),
        lambda: structure.call("type-level", "prediction.json", "trace"),
        lambda: structure.metric({"directed": {"f1": 0.5}}, "shd"),
        lambda: structure.metric({"directed": {}}, "directed.f1"),
        lambda: structure.metric({"directed": {"f1": True}}, "directed.f1"),
    ):
        with pytest.raises(scenarios.ScenarioRefused):
            refused()
    assert structure.metric({"directed": {"f1": 1}}, "directed.f1") == 1.0
    assert base.role("type-level-ranking", "test") == "prediction:type-level-ranking"
    assert base.role("type-level-ranking", "val") == "validation:type-level-ranking"


def test_the_cut_keeps_what_scores_strictly_above_it_with_its_score():
    """The earlier harness's rule: `score > tau`. An edge at the cut is left out."""
    assert structure.cut(SCORES, 0.07) == {
        "directed": [{"src": "a", "dst": "b", "score": 0.5}],
        "bidirected": [{"a": "a", "b": "c", "score": 0.2}],
    }
    assert [e["dst"] for e in structure.cut(SCORES, 0.0)["directed"]] == ["b", "c"]
    assert structure.cut(SCORES, 0.5) == {"directed": [], "bidirected": []}
    assert len(structure.cut(SCORES, -1.0)["directed"]) == 3
    kept = structure.cut(SCORES, 0.0)
    kept["directed"][0]["score"] = 9.0
    assert SCORES["directed"][0]["score"] == 0.5  # the scores are not changed by cutting them
    with pytest.raises(scenarios.ScenarioRefused, match="carries no score"):
        structure.cut({"directed": [{"src": "a", "dst": "b"}], "bidirected": []}, 0.0)


def test_a_prediction_file_that_is_not_in_the_scorers_shape_is_refused_naming_the_fault():
    structure.check({"directed": [{"src": "a", "dst": "b"}], "bidirected": []}, "p")
    for document, fault in (
        ([], "p is not a JSON object"),
        ({"directed": []}, "p.bidirected is not a list of edges"),
        ({"directed": ["a->b"], "bidirected": []}, r"p.directed\[0\] is not an object"),
        ({"directed": [{"src": "a"}], "bidirected": []}, r"p.directed\[0\].dst is not a name"),
        (
            {"directed": [{"src": "a", "dst": "b", "score": "high"}], "bidirected": []},
            r"p.directed\[0\].score is 'high', not a number",
        ),
        (
            {"directed": [{"src": "a", "dst": "b", "score": float("nan")}], "bidirected": []},
            "not a finite number",
        ),
        ({"directed": [], "bidirected": [{"a": "a", "score": 1.0}]}, r"p.bidirected\[0\].b"),
    ):
        with pytest.raises(scenarios.ScenarioRefused, match=fault):
            structure.check(document, "p")


def _row(value, cut, **settings):
    return {"settings": settings, "cut": cut, "value": value}


def test_the_rule_picks_the_largest_metric_and_breaks_ties_in_the_plans_order():
    """The earlier harness's choice: the larger F1, then the smaller N, then the larger cut."""
    listed = {"n": [8, 2, 4], "cut": [0.0, 0.07, 0.5]}
    ties = [{"by": "n", "prefer": "smaller"}, {"by": "cut", "prefer": "larger"}]
    select.check_ties(ties, listed, "select")
    rows = [
        _row(0.8, 0.0, n=8),
        _row(0.8, 0.07, n=8),
        _row(0.8, 0.0, n=4),
        _row(0.8, 0.07, n=4),
        _row(0.7, 0.5, n=2),
    ]
    assert select.choose("arg-max", rows, ties, listed) == _row(0.8, 0.07, n=4)
    assert select.choose("arg-max", list(reversed(rows)), ties, listed) == _row(0.8, 0.07, n=4)
    assert select.choose("arg-max", [*rows, _row(0.9, 0.0, n=8)], ties, listed)["value"] == 0.9
    by_order = [{"by": "n", "prefer": "first"}, {"by": "cut", "prefer": "smaller"}]
    assert select.choose("arg-max", rows, by_order, listed) == _row(0.8, 0.0, n=8)
    by_order[0]["prefer"] = "last"
    assert select.choose("arg-max", rows, by_order, listed) == _row(0.8, 0.0, n=4)


def test_a_rule_that_leaves_a_choice_open_is_refused():
    listed = {"ordering": ["start", "end"], "cut": [0.0, 0.5]}
    for ties, fault in (
        ([], "does not say how a tie over 'cut' is broken"),
        ([{"by": "cut", "prefer": "larger"}], "a tie over 'ordering'"),
        ([{"by": "tau", "prefer": "larger"}], "'tau' is neither a swept setting nor 'cut'"),
        ([{"by": "cut", "prefer": "bigger"}], "prefer is not one of"),
        ([{"by": "cut"}], "does not hold exactly 'by' and 'prefer'"),
        (
            [{"by": "cut", "prefer": "larger"}, {"by": "cut", "prefer": "smaller"}],
            "'cut' is named twice",
        ),
        (
            [{"by": "ordering", "prefer": "smaller"}, {"by": "cut", "prefer": "larger"}],
            "has values that are not numbers",
        ),
    ):
        with pytest.raises(select.SelectionRefused, match=fault):
            select.check_ties(ties, listed, "select")
    select.check_ties([], {"ordering": ["end"]}, "select")  # one value: nothing to break
    with pytest.raises(select.SelectionRefused, match="nothing can be chosen"):
        select.choose("arg-max", [], [], {})
    with pytest.raises(select.SelectionRefused, match="'median' is not one of"):
        select.choose("median", [_row(0.5, 0.0)], [], {})
    with pytest.raises(select.SelectionRefused, match="not a number"):
        select.choose("arg-max", [_row(float("nan"), 0.0)], [], {})
