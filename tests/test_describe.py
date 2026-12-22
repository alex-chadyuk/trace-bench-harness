"""A run's description (PRD, Interface; Non-Negotiable 5, the first refusal; acceptance
scenarios 10 and 33).

"Given a planned run that places a method step and a truth-reading step for the same corpus
on one host, in either order, when its description is requested, then it is refused, naming
the step." And: a description "states the exact commands with every setting explicit, the
environment, the inputs to fetch and both caps with their estimates, and it names no host,
account or storage location"."""

import copy
import json

import pytest
from fixture_chain import TOPOLOGY, checkout, plan_entry

from tbharness import canon, cli, describe
from tbharness import plan as plans


@pytest.fixture
def document(tmp_path):
    root, path = checkout(tmp_path / "checkout", plan_entry(), plan_entry(TOPOLOGY, seeds=[0, 1]))
    return describe.describe(root, plans.resolve(root, plans.load(root, path)))


def _step(document, host, kind):
    return next(s for s in describe.host_of(document, host)["steps"] if s["kind"] == kind)


def test_a_description_lists_numbered_hosts_and_which_steps_read_truth(document):
    assert [(host["host"], host["side"]) for host in document["hosts"]] == [
        (1, "method"),
        (2, "truth"),
    ]
    method, truth = document["hosts"]
    assert not any(step["reads_truth"] for step in method["steps"])
    assert {s["kind"] for s in truth["steps"] if s["reads_truth"]} == {
        "fetch-truth",
        "score-validation",
        "freeze",
        "score-test",
    }
    assert not any(step["kind"] == "predict" for step in truth["steps"])
    # truth is fetched once per corpus, after the first wait and before the first scoring
    fetches = [s["corpus"] for s in truth["steps"] if s["kind"] == "fetch-truth"]
    assert fetches == sorted(set(fetches)) and len(fetches) == 2
    kinds = [step["kind"] for step in truth["steps"]]
    assert kinds.index("wait") < kinds.index("fetch-truth") < kinds.index("score-validation")
    assert len(document["points"]) == 3 and document["not_run"] == []


def test_it_states_every_command_setting_cap_and_input_and_names_no_location(document):
    predict = _step(document, 1, "predict")
    assert predict["command"][1:] == [
        "/tbh/adapter/program.py",
        *("--stage", "predict"),
        *("--entry", "floor/bigram/none/frozen"),
        *("--grain", "request"),
        *("--split", "val"),
        *("--seed", "0"),
        *("--inputs", "/tbh/inputs"),
        *("--settings", "/tbh/settings.json"),
        *("--out", "/tbh/box/out"),
    ]
    assert predict["command"][0].startswith("/opt/tbharness/envs/floor-")
    assert predict["settings"] == {
        "max_len": 64,
        "num_sequences": 0,
        "ordering": "end",
        "sequence_sample": "head",
    }
    assert predict["caps"] == {"memory_gib": 2, "processes": 512, "seconds": 300, "threads": 1}
    assert predict["estimates"] == {"memory_gib": 0.5, "seconds": 20}
    test_read = [s for s in document["hosts"][0]["steps"] if s["name"] == "test-read"][0]
    assert test_read["settings"]["chosen_from"] == {} and "--split" in test_read["command"]

    method, truth = document["hosts"]
    assert ["tbh", "bench", "env", "build", "--root", ".", "--benchmark", "0.3.0"] in (
        method["environments"]
    )
    assert [
        *("tbh", "env", "build", "--root", ".", "--adapter", "floor"),
        *("--memory-gib", "6", "--processes", "4096", "--minutes", "30"),
    ] in method["environments"]
    assert method["inputs"] == [
        {
            "corpus": "someone/bench:instances/xs/latent/seed=0",
            "tier": "method",
            "reads": ["views/end-request", "views/end-request/model-vocab.json"],
        },
        {"corpus": "someone/bench:instances/xs/latent/seed=0", "tier": "prior"},
        {
            "corpus": "someone/bench:instances/xs/latent/seed=1",
            "tier": "method",
            "reads": ["views/end-request/model-vocab.json"],
        },
        {"corpus": "someone/bench:instances/xs/latent/seed=1", "tier": "prior"},
    ]
    assert {item["tier"] for item in truth["inputs"]} == {"truth"}
    # every point of this plan chooses only its cut: its method host waits for nothing
    assert not [s for s in method["steps"] if s["kind"] == "wait"]

    text = canon.canonical_text(document)
    assert "://" not in text and "replica" not in text and "/Users/" not in text
    assert describe.run_id(document) == describe.run_id(json.loads(text))
    assert describe.run_id(document).startswith("run-")


def test_an_entry_that_chooses_only_its_cut_reads_test_without_waiting(document, tmp_path):
    """Owner's ruling of 2026-12-09, built on the owner's word of 2026-12-17: where the plan
    sweeps no setting and states a rule for the cut, nothing chosen reaches the method
    process, so the freeze is ordered against test scoring. The method host writes the
    chosen settings itself and reads test; the truth host publishes nothing to it."""
    method, truth = document["hosts"]
    assert {point["freeze_before"] for point in document["points"].values()} == {"test-scoring"}
    kinds = [step["kind"] for step in method["steps"]]
    assert kinds.count("write-chosen-settings") == 3 and "wait" not in kinds
    for point in document["points"]:
        own = [s["name"] for s in method["steps"] if s["point"] == point]
        assert own == [
            "val-predict",
            "send-validation",
            "chosen-settings",
            "test-read",
            "send-test",
        ]
        sent = next(s for s in method["steps"] if s["step"] == f"{point}/send-test")
        assert sent["of"] == ["chosen-settings", "test-read"]
    frozen = [s for s in truth["steps"] if s["kind"] == "freeze"]
    assert len(frozen) == 3 and {s["publishes"] for s in frozen} == {None}
    # on the truth host the freeze of every point still precedes the scoring of its test
    names = [s["step"] for s in truth["steps"]]
    for point in document["points"]:
        assert names.index(f"{point}/freeze") < names.index(f"{point}/test-score")

    # an entry that sweeps a setting waits for the truth host, as before
    root, path = checkout(tmp_path / "swept", plan_entry(sweep={"max_len": [2, 64]}))
    swept = describe.describe(root, plans.resolve(root, plans.load(root, path)))
    (point,) = swept["points"].values()
    assert point["freeze_before"] == "test-read"
    wait = _step(swept, 1, "wait")
    assert (wait["area"], wait["longest_minutes"], wait["poll_seconds"]) == ("to-method", 1, 1)
    assert not [s for s in swept["hosts"][0]["steps"] if s["kind"] == "write-chosen-settings"]
    (frozen,) = [s for s in swept["hosts"][1]["steps"] if s["kind"] == "freeze"]
    assert frozen["publishes"] == f"{frozen['point']}/chosen-settings"

    # and so does every entry of a plan that requires committed freezes, this kind included
    root, path = checkout(tmp_path / "committed", plan_entry(), committed="true")
    committed = describe.describe(root, plans.resolve(root, plans.load(root, path)))
    (point,) = committed["points"].values()
    assert point["freeze_before"] == "test-read" and point["sweep"] == {}
    assert [s["kind"] for s in committed["hosts"][2]["steps"]][0] == "wait"


def test_every_method_command_states_the_seed_of_the_corpus_it_reads(document):
    """The seed a program is told is its corpus's, a coordinate, never a setting."""
    stated = set()
    for host in document["hosts"]:
        for step in host["steps"]:
            if "command" in step:
                told = step["command"][step["command"].index("--seed") + 1]
                assert step["corpus"].endswith(f"/seed={told}")
                assert "seed" not in step["settings"]
                stated.add(told)
    assert stated == {"0", "1"}


def test_a_method_step_on_a_host_that_reads_truth_is_refused_naming_it(document):
    """The first refusal, one order: truth first, then a method."""
    moved = copy.deepcopy(document)
    predict = _step(moved, 1, "predict")
    moved["hosts"][1]["steps"].append(predict)
    moved["hosts"][0]["steps"].remove(predict)
    with pytest.raises(describe.DescriptionRefused) as refusal:
        describe.check(moved)
    assert f"host 2: step {predict['step']} runs a method for {predict['corpus']}" in str(
        refusal.value
    )
    assert "never both" in str(refusal.value)


def test_a_truth_step_on_a_host_that_runs_a_method_is_refused_naming_it(document):
    """The other order: a method first, then truth."""
    moved = copy.deepcopy(document)
    score = _step(moved, 2, "score-test")
    moved["hosts"][0]["steps"].append(score)
    with pytest.raises(describe.DescriptionRefused) as refusal:
        describe.check(moved)
    assert f"host 1: step {score['step']} reads truth" in str(refusal.value)
    assert "reads truth for someone/bench:instances/xs/latent/seed=0 on a host where step" in str(
        refusal.value
    )
    assert "host 1" in str(refusal.value)

    fetched = copy.deepcopy(document)
    fetch = copy.deepcopy(_step(fetched, 2, "fetch-truth"))
    fetch["step"] = "an-early-fetch"
    fetched["hosts"][0]["steps"].insert(0, fetch)
    with pytest.raises(
        describe.DescriptionRefused,
        match="runs a method for .* on a host where step an-early-fetch reads its truth",
    ):
        describe.check(fetched)


def test_a_host_of_a_description_is_on_one_side_for_every_corpus(document):
    """The rule is per corpus, and the marks keep it per corpus. A description is stricter: a
    host it numbers is a method host or a truth host, whatever the corpus."""
    mixed = copy.deepcopy(document)
    fetch = copy.deepcopy(_step(mixed, 2, "fetch-truth"))
    fetch["step"] = "another-corpus/fetch-truth"
    fetch["corpus"] = "someone/bench:instances/s/latent/seed=9"
    mixed["hosts"][0]["steps"].append(fetch)
    with pytest.raises(
        describe.DescriptionRefused, match="host 1: a method host, with a step that reads truth"
    ):
        describe.check(mixed)


def test_a_description_that_names_a_location_or_is_malformed_is_refused(document):
    for change, fault in (
        (lambda d: d["hosts"][0].update(store="s3://" + "bucket/prefix"), "private identifier"),
        (lambda d: d["waits"].update(where="https://example.org/store"), "names a location"),
        (lambda d: d["hosts"][0].update(host=3), "not numbered from 1"),
        (lambda d: d["hosts"][0].update(side="both"), "side is neither"),
        (lambda d: d.pop("waits"), "not a run's description"),
        (lambda d: d.update(format=2), "states format 2"),
        (
            lambda d: next(iter(d["points"].values())).update(supersedes=None),
            "supersedes does not name, for each split",
        ),
        (
            lambda d: d["hosts"][1]["steps"].append(d["hosts"][1]["steps"][0]),
            "a second step is called",
        ),
    ):
        changed = copy.deepcopy(document)
        change(changed)
        with pytest.raises(describe.DescriptionRefused, match=fault):
            describe.check(changed)
    with pytest.raises(describe.DescriptionRefused, match="has no host 5"):
        describe.host_of(document, 5)


def test_tbh_describe_writes_the_description_once(tmp_path, capsys):
    root, path = checkout(tmp_path / "checkout")
    out = tmp_path / "run.json"
    arguments = ["describe", "--root", str(root), "--plan", str(path), "--out", str(out)]
    assert cli.main(arguments) == 0
    assert "1 points to run on host 1 (method), host 2 (truth)" in capsys.readouterr().out
    written = json.loads(out.read_bytes())
    assert out.read_bytes() == canon.canonical(written) and describe.check(written)
    assert cli.main(arguments) == 1
    assert "is written once" in capsys.readouterr().err
