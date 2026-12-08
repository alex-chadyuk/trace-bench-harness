"""Scenario: structure discovery at the type level (`structure-population`).

One truth and one scorer: the corpus's scoring target for a grain, a graph over event types,
and the benchmark's corpus scorer. A prediction is a set of edges over event types, in the shape the benchmark's scorer reads:

    {"directed": [{"src", "dst", "score"}], "bidirected": [{"a", "b", "score"}]}

An entry that emits scores writes `scores.json`: every candidate edge with its score, uncut.
That file is itself a scored object, the *type-level ranking*, read by the threshold-free
axes. The harness derives the second, the *type-level* prediction, in the score step: the
edges that score strictly above the frozen cut, each still carrying its score
(`prediction.json`). An entry that emits a graph writes `prediction.json` itself, its edges
without a cut, and has no ranking.

Structure discovery per sequence is another scenario, `structure-sequence`, with a truth and
a scorer of its own (owner's ruling, 2026-12-06). No adapter writes its predictions yet, and
its module is written with the first one that does.
"""

from __future__ import annotations

from . import ScenarioRefused, base

NAME = "structure-population"
BENCHMARKS = ("0.3.0",)
GRAINS = ("request", "session")
TYPE_LEVEL = "type-level"
RANKING = "type-level-ranking"
SCORES_FILE = "scores.json"
PREDICTION_FILE = "prediction.json"
METRICS = (
    "directed.f1",
    "directed.precision",
    "directed.recall",
    "skeleton.f1",
    "auroc.directed",
    "average_precision.directed",
)
_FILES = {RANKING: SCORES_FILE, TYPE_LEVEL: PREDICTION_FILE}
_OUTPUTS = {"scores": {SCORES_FILE: RANKING}, "graph": {PREDICTION_FILE: TYPE_LEVEL}}
_OBJECTS = {"scores": (TYPE_LEVEL, RANKING), "graph": (TYPE_LEVEL,)}
_DERIVED = {"scores": {TYPE_LEVEL: RANKING}, "graph": {}}
_EDGE_LISTS = {"directed": ("src", "dst"), "bidirected": ("a", "b")}


def _emits(emits):
    if emits not in _OUTPUTS:
        raise ScenarioRefused(
            f"scenario {NAME} declares no output for an entry that emits {emits!r}; it "
            f"declares {sorted(_OUTPUTS)}"
        )
    return emits


def outputs(emits):
    return dict(_OUTPUTS[_emits(emits)])


def objects(emits):
    return _OBJECTS[_emits(emits)]


def derived(emits):
    return dict(_DERIVED[_emits(emits)])


def file_of(scored_object):
    if scored_object not in _FILES:
        raise ScenarioRefused(f"scenario {NAME} has no scored object {scored_object!r}")
    return _FILES[scored_object]


def check(document, what):
    """Refuse a prediction file that is not in the scorer's input shape, naming the fault.
    Whether an edge names something of the corpus is the scorer's to say: it drops and counts
    what lies outside its universe."""
    if not isinstance(document, dict):
        raise ScenarioRefused(f"{what} is not a JSON object")
    for name, ends in _EDGE_LISTS.items():
        edges = document.get(name)
        if not isinstance(edges, list):
            raise ScenarioRefused(f"{what}.{name} is not a list of edges")
        for index, edge in enumerate(edges):
            where = f"{what}.{name}[{index}]"
            if not isinstance(edge, dict):
                raise ScenarioRefused(f"{where} is not an object")
            for end in ends:
                if not isinstance(edge.get(end), str) or not edge[end]:
                    raise ScenarioRefused(f"{where}.{end} is not a name")
            if "score" in edge:
                score = edge["score"]
                if isinstance(score, bool) or not isinstance(score, int | float):
                    raise ScenarioRefused(f"{where}.score is {score!r}, not a number")
                if score != score or score in (float("inf"), float("-inf")):
                    raise ScenarioRefused(f"{where}.score is {score!r}, not a finite number")
    return document


def cut(document, value):
    """The edges that score strictly above `value`, in their order, each with its score. An
    edge at the cut is left out: the earlier harness's rule, `score > tau`."""
    check(document, "the scores")
    kept = {}
    for name in _EDGE_LISTS:
        for index, edge in enumerate(document[name]):
            if "score" not in edge:
                raise ScenarioRefused(
                    f"the scores.{name}[{index}] carries no score; a cut needs one on every edge"
                )
        kept[name] = [dict(edge) for edge in document[name] if edge["score"] > value]
    return kept


def call(scored_object, file_name, grain):
    """The scoring program's call for one scored object: `score_corpus`, for the cut file and
    for the ranking alike."""
    file_of(scored_object)
    if grain not in GRAINS:
        raise ScenarioRefused(f"grain {grain!r} is not one of {GRAINS}")
    return "score_corpus", {"prediction": file_name, "grain": grain}


def metric(output, name):
    if name not in METRICS:
        raise ScenarioRefused(
            f"{name!r} is not a selection metric of scenario {NAME}; it has {list(METRICS)}"
        )
    try:
        return base.number_at(output, name, "the scoring output")
    except KeyError as fault:
        raise ScenarioRefused(str(fault.args[0])) from None
