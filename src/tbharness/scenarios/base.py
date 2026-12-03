"""What a scenario supplies.

A scenario module has these names, and the rest of the harness asks a scenario for nothing
else:

    NAME                       the scenario's name, as an adapter's entry and a plan state it
    BENCHMARKS                 the benchmark versions it can be scored on
    GRAINS                     the grains a plan may name for it
    METRICS                    the selection metrics a plan's rule may name
    outputs(emits)             {file a method process writes: the scored object it is}
    objects(emits)             the scored objects of a result, in the order they are reported
    derived(emits)             {scored object the harness derives by the cut: the object it is
                               cut from}; empty for an entry that emits no scores
    check(document, what)      refuse a prediction file that is not in the scenario's format
    cut(document, value)       the prediction that keeps what scores strictly above `value`
    file_of(scored_object)     the file name a scored object is kept under
    call(scored_object, file, grain)   (the scoring program's call, its arguments)
    metric(output, name)       a selection metric's value in a scoring call's output

`role` and `objects_written` below are the same for every scenario: how a step's manifest
names a file by the scored object it holds.
"""

from __future__ import annotations

PREDICTION_ROLE = "prediction:{object}"
VALIDATION_ROLE = "validation:{object}"
SCORE_ROLE = "score:{object}"
TEST = "test"


def role(scored_object, split):
    """How a manifest names the file of a scored object: `prediction:<object>` for a test
    read, which is what an entry's `predictions` name; `validation:<object>` for a read of
    any other split, which no entry names as its prediction."""
    template = PREDICTION_ROLE if split == TEST else VALIDATION_ROLE
    return template.format(object=scored_object)


def number_at(output, name, what):
    """The number at a dotted path of a scoring call's output (`directed.f1`)."""
    value = output
    for part in name.split("."):
        if not isinstance(value, dict) or part not in value:
            raise KeyError(f"{what} holds no {name!r}")
        value = value[part]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise KeyError(f"{what}: {name!r} is {value!r}, not a number")
    return float(value)
