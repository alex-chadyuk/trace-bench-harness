"""Acceptance scenario 3 rests on this comparison: a re-scored result equals a landed one only
if every type, key, length and bit agrees."""

import json

from tbharness import cli
from tbharness.bench.call import first_difference

LANDED = {"directed": {"f1": 0.25, "tp": 3}, "sweep": [{"floor": 0.01}], "reason": None}


def test_equal_values_have_no_difference():
    assert first_difference(json.loads(json.dumps(LANDED)), LANDED) is None


def test_the_first_difference_is_named():
    scored = json.loads(json.dumps(LANDED))
    scored["directed"]["f1"] = 0.25 + 2**-54
    assert first_difference(scored, LANDED).startswith("output.directed.f1: ")
    assert first_difference({**LANDED, "extra": 1}, LANDED) == (
        "output.extra: not in the landed score"
    )
    assert first_difference({"directed": LANDED["directed"]}, LANDED) == (
        "output.reason: only in the landed score"
    )
    assert first_difference({**LANDED, "sweep": []}, LANDED) == "output.sweep: 0 items against 1"


def test_a_number_of_another_type_or_sign_differs():
    assert first_difference(3.0, 3) is not None
    assert first_difference(True, 1) is not None
    assert first_difference(-0.0, 0.0) is not None
    assert first_difference(None, 0) is not None


def test_the_command_compares_the_output_field(tmp_path, capsys):
    scored, landed = tmp_path / "scored.json", tmp_path / "landed.json"
    landed.write_text(json.dumps(LANDED), encoding="utf-8")
    scored.write_text(json.dumps({"benchmark": {}, "output": LANDED}), encoding="utf-8")
    assert cli.main(["score-compare", "--scored", str(scored), "--landed", str(landed)]) == 0
    assert capsys.readouterr().out == "equal\n"
    scored.write_text(json.dumps({"output": {**LANDED, "reason": "x"}}), encoding="utf-8")
    assert cli.main(["score-compare", "--scored", str(scored), "--landed", str(landed)]) == 1
    assert capsys.readouterr().out.startswith("differs: output.reason: ")
    scored.write_text(json.dumps(LANDED), encoding="utf-8")  # a bare score, no provenance
    assert cli.main(["score-compare", "--scored", str(scored), "--landed", str(landed)]) == 1
    assert "not a scoring program's output" in capsys.readouterr().err
