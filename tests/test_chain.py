"""The chain, end to end, across hosts that are simulated by separate marks folders (PRD,
Behavior, "The life of a result"; Non-Negotiables 5 and 8; acceptance scenarios 10, 11, 24,
33 and 34).

A method host reads validation and sends its scores on. A truth host fetches truth, cuts and
scores each candidate, applies the plan's rule, writes the freeze and publishes the chosen
settings. The method host reads test with them. The truth host cuts at the frozen value,
scores, and writes the entry, which then lands. Nothing here needs a container runtime or a
scoring environment (`fixture_chain`); `tests/test_containers.py` runs the method steps in
real containers."""

import json
import subprocess

import pytest
from fixture_chain import (
    BIGRAM,
    CUTS,
    GRAPH_ENTRY,
    Clock,
    add_graph_adapter,
    checkout,
    dataset,
    graph_entry,
    host,
    plan_entry,
)
from fixture_corpus import CORPUS

from tbharness import canon, cli, coords, describe, freeze, job, launch, manifest, scenarios
from tbharness import plan as plans
from tbharness.bench import call as bench_call
from tbharness.commands import job as commands_job
from tbharness.corpus.fetch import TruthRefused
from tbharness.isolate import build
from tbharness.isolate.docker import Exit, MemoryFlag
from tbharness.record import chosen, store
from tbharness.record.formats import f1
from tbharness.transfer import rendezvous
from tbharness.transfer.local import FolderStore

NOW = "2026-12-03T12:00:00Z"
METHOD_PLACE, TRUTH_PLACE = "replica:method-1", manifest.OFF_CLOUD


class Lab:
    """A scratch checkout, a published corpus, a transfer store, and hosts made on demand."""

    def __init__(self, tmp_path, *entries, **plan):
        self.tmp = tmp_path
        self.root, self.plan_path = checkout(tmp_path / "checkout", *entries, **plan)
        self.dataset = dataset(tmp_path / "dataset")
        self.location = tmp_path / "store"
        self.location.mkdir()
        self.hosts = {}

    def describe(self):
        self.resolution = plans.resolve(self.root, plans.load(self.root, self.plan_path))
        self.document = describe.describe(self.root, self.resolution)
        return self.document

    def host(self, name):
        if name not in self.hosts:
            self.hosts[name] = host(self.tmp / name, self.root, self.dataset)
        return self.hosts[name]

    def run(self, name, number, place):
        made, work, cache = self.host(name)
        return job.run(self.document, number, self.location, place, work, cache, made)

    def run_both(self):
        """Host 1 on machine `m`, host 2 on machine `s`: the method host runs first and
        ends at its wait; the truth host scores validation and ends at its own; the method
        host reads test; the truth host scores it."""
        reports = [self.run("m", 1, METHOD_PLACE), self.run("s", 2, TRUTH_PLACE)]
        reports += [self.run("m", 1, METHOD_PLACE), self.run("s", 2, TRUTH_PLACE)]
        return reports

    def collect(self):
        staging = self.tmp / "staging"
        staging.mkdir(exist_ok=True)
        found, self.freezes = job.collect(
            self.document, self.location, FolderStore(staging), self.tmp / "collecting"
        )
        return found, FolderStore(staging)

    def entry(self):
        found, staging = self.collect()
        (entry,) = [e for e in found.values() if e is not None]
        return entry, staging

    def again(self, name, *entries):
        """A later plan in the same checkout, run on machines of its own."""
        self.tmp = self.tmp / name
        self.tmp.mkdir()
        self.hosts = {}
        _, self.plan_path = checkout(self.root, *entries, name=name)
        return self.describe()


@pytest.fixture
def lab(tmp_path, monkeypatch):
    (tmp_path / "home").mkdir()
    monkeypatch.setattr(build, "home", lambda: tmp_path / "home")

    def make(*entries, **plan):
        return Lab(tmp_path, *entries, **plan)

    return make


def _outcomes(report):
    return {step["step"].rsplit("/", 1)[-1]: step["outcome"] for step in report["steps"]}


SWEPT = {"max_len": [2, 64]}  # a setting swept on validation: the chosen settings cross


def test_a_swept_setting_makes_the_method_host_wait_for_its_chosen_settings(lab):
    """Route A where a setting is chosen: the method host reads validation and waits; the
    truth host scores, freezes and publishes the chosen settings; the method host reads
    test with them. The freeze is ordered against the test read."""
    one = lab(plan_entry(sweep=SWEPT))
    one.describe()
    first, second, third, fourth = one.run_both()
    assert first["ended"] == job.WAITING and "wait-chosen-settings" in _outcomes(first)
    assert second["ended"] == job.WAITING and _outcomes(second)["freeze"] == (
        "frozen, and the chosen settings published"
    )
    assert third["ended"] == job.COMPLETE
    assert _outcomes(third)["val-predict-0"].startswith("skipped")
    assert fourth["ended"] == job.COMPLETE
    entry, staging = one.entry()
    steps = entry["steps"]
    assert [(step["step"], step["side"]) for step in steps] == [
        ("val-predict-0", "method"),
        ("val-predict-1", "method"),
        ("val-score", "truth"),
        ("freeze", "truth"),
        ("test-read", "method"),
        ("test-score", "truth"),
    ]
    frozen = entry["freeze"]
    assert sorted(frozen["chosen_settings"]["chosen"]) == ["max_len"]
    given = [item for item in steps[4]["read"] if item["role"] == "chosen-settings"]
    assert [(i["from_step"], i["hash"]) for i in given] == [
        ("freeze", frozen["chosen_settings_hash"])
    ]
    assert store.land(one.root, entry, staging, NOW)[1]


def test_an_entry_that_chooses_only_its_cut_runs_straight_through_and_lands(lab):
    """The floors of the first day sweep nothing: the one thing chosen on validation is
    the cut, which the score step applies. The method host reads validation and test
    without waiting, and the truth host writes the freeze before it scores test (owner's
    ruling of 2026-12-09, built on the owner's word of 2026-12-17)."""
    one = lab()
    one.describe()
    first, second, third, fourth = one.run_both()
    assert first["ended"] == job.COMPLETE and "wait-chosen-settings" not in _outcomes(first)
    assert _outcomes(first)["chosen-settings"] == "done"
    assert second["ended"] == job.COMPLETE and _outcomes(second)["freeze"] == "frozen"
    # nothing crossed to the method host
    assert _objects(one, rendezvous.TO_METHOD) == []
    assert third["ended"] == job.COMPLETE and _outcomes(third)["val-predict"].startswith("skipped")
    assert fourth["ended"] == job.COMPLETE

    entry, staging = one.entry()
    steps = entry["steps"]
    assert [step["step"] for step in steps] == [
        "val-predict",
        "chosen-settings",
        "val-score",
        "freeze",
        "test-read",
        "test-score",
    ]
    sides = [step["side"] for step in steps]
    assert sides == ["method", "method", "truth", "truth", "method", "truth"]
    manifest.check_steps(steps, "steps")
    method = {s["host"]["id"] for s in steps if s["side"] == "method"}
    truth = {s["host"]["id"] for s in steps if s["side"] == "truth"}
    assert len(method) == 1 and len(truth) == 1 and method != truth
    assert steps[0]["host"]["place"] == METHOD_PLACE and steps[2]["host"]["place"] == TRUTH_PLACE
    assert steps[1]["isolation"] is None
    assert steps[1]["program"]["name"] == "tbharness:write-chosen-settings"
    assert not any(step["host"]["holds_truth"] for step in steps if step["side"] == "method")
    assert not any(step["host"]["ran_method"] for step in steps if step["side"] == "truth")

    # The cut was chosen on validation by the plan's rule: F1 is 2/3 at 0.0, 0.2 and 0.4 and
    # 1/2 above, and a tie goes to the larger cut.
    frozen = entry["freeze"]
    assert frozen["cut"] == {"rule": "strictly-above", "value": 0.4}
    assert frozen["chosen_settings"]["chosen"] == {}
    # the first link: the test read names the chosen settings the method host wrote, and
    # the freeze, written later on the truth host, names the same settings by their hash
    given = [item for item in steps[4]["read"] if item["role"] == "chosen-settings"]
    assert [(i["from_step"], i["hash"]) for i in given] == [
        ("chosen-settings", frozen["chosen_settings_hash"])
    ]
    # the second link: the step that scored test names the freeze by its content hash, and
    # the freeze was chosen on the validation read alone
    named = [item for item in steps[5]["read"] if item["role"] == "freeze"]
    assert [(i["from_step"], i["hash"]) for i in named] == [("freeze", canon.hash_of(frozen))]
    assert frozen["chosen_on"]["predictions"] == [
        w["hash"] for w in steps[0]["wrote"] if w["role"].startswith("validation:")
    ]
    assert entry["test_read_started"] == steps[4]["started"]
    assert entry["scores"]["type-level"]["output"]["directed"]["f1"] == 0.5
    assert sorted(entry["predictions"]) == ["type-level", "type-level-ranking"]

    path, landed = store.land(one.root, entry, staging, NOW)
    assert landed and store.problems(one.root) == []
    locks = sorted((one.root / "record" / "_env").glob("*.txt"))
    assert len(locks) == len({step["environment"] for step in steps}) == 3
    # the truth barrier, as the two machines saw it
    (m, _, m_cache), (s, _, s_cache) = one.host("m"), one.host("s")
    assert m.marks.ran_method(CORPUS.name) and not m.marks.holds_truth(CORPUS.name)
    assert s.marks.holds_truth(CORPUS.name) and not s.marks.ran_method(CORPUS.name)
    assert m.bench.calls == [] and not (m_cache / CORPUS.path / "graphs").exists()
    assert {truth for _, truth, _ in s.bench.calls} == {s_cache / CORPUS.path}
    assert s.runtime.ran == [] and len(m.runtime.ran) == 2

    # Running the hosts again changes nothing, and the plan now has nothing left to run.
    again = one.run_both()
    assert all(report["ended"] == job.COMPLETE for report in again)
    assert len(m.runtime.ran) == 2
    assert one.entry()[0] == entry
    resolved = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [point.label for point in resolved.points] == [plans.REUSE]
    assert resolved.points[0].reason.endswith("has landed and is reused")
    with pytest.raises(describe.DescriptionRefused, match="nothing to describe"):
        describe.describe(one.root, resolved)
    assert store.land(one.root, entry, staging, NOW) == (path, False)


def _work(one, name, step):
    """The folder a step left on a machine."""
    _, work, _ = one.host(name)
    (point,) = one.document["points"]
    return work / describe.run_id(one.document) / point / step


def test_what_a_test_read_is_given_holds_no_cut_and_only_values_the_plan_listed(lab):
    """Acceptance scenario 10: "it holds no cut and no reference to what the choice was made
    on, and every chosen value in it is one the plan listed for the sweep"."""
    one = lab(plan_entry(sweep={"max_len": [2, 64]}))
    one.describe()
    one.run_both()
    entry, _ = one.entry()
    assert [step["step"] for step in entry["steps"]][:3] == [
        "val-predict-0",
        "val-predict-1",
        "val-score",
    ]
    assert entry["freeze"]["chosen_settings"]["chosen"] == {"max_len": 64}
    assert sorted(entry["conditions"]["settings"]) == [
        "num_sequences",
        "ordering",
        "sequence_sample",
    ]

    launched = _work(one, "m", "test-read") / "launch"
    settings = json.loads((launched / "settings.json").read_bytes())
    assert settings == {
        "max_len": 64,
        "num_sequences": 0,
        "ordering": "end",
        "sequence_sample": "head",
    }
    inputs = _work(one, "m", "test-read") / "inputs"
    given = sorted(p.relative_to(inputs).as_posix() for p in inputs.rglob("*") if p.is_file())
    assert given and all(path.startswith("corpus/views/end-request/") for path in given)
    # What the method host was handed across the barrier is the chosen settings and nothing
    # more: no cut, no score, no hash of what the choice was made on.
    crossed = json.loads((_work(one, "m", "given") / "chosen-settings.json").read_bytes())
    assert sorted(crossed) == [
        "adapter",
        "chosen",
        "conditions_digest",
        "coordinates",
        "plan_hash",
    ]
    everything = b"".join(
        path.read_bytes() for path in _work(one, "m", "").rglob("*.json") if path.is_file()
    ).decode("utf-8")
    assert "sweep_table" not in everything and "chosen_on" not in everything
    assert "strictly-above" not in everything and '"f1"' not in everything
    m, _, _ = one.host("m")
    with pytest.raises(rendezvous.RendezvousRefused, match="does not read the 'results' area"):
        rendezvous.open_store(one.location, rendezvous.METHOD, one.tmp / "x").pointer(
            rendezvous.RESULTS, "anything"
        )
    assert m.bench.calls == []


def test_chosen_settings_with_a_value_the_plan_did_not_list_are_refused():
    expected = freeze.chosen_settings(
        {"scenario": "structure-population"},
        "0" * 16,
        "sha256:" + "1" * 64,
        {"name": "floor", "version": 1},
        {},
    )
    listed = {"max_len": [2, 64]}
    assert freeze.check_chosen({**expected, "chosen": {"max_len": 64}}, expected, listed) == {
        "max_len": 64
    }
    for picked, fault in (
        ({"max_len": 32}, "which the plan did not list"),
        ({"max_len": 64.0}, "which the plan did not list"),  # written forms are compared
        ({}, "the chosen settings hold no value"),
        ({"max_len": 64, "tau": 0.4}, "'tau' is not one the plan sweeps"),
    ):
        with pytest.raises(freeze.FreezeRefused, match=fault):
            freeze.check_chosen({**expected, "chosen": picked}, expected, listed)
    with pytest.raises(freeze.FreezeRefused, match="another plan hash"):
        freeze.check_chosen(
            {**expected, "plan_hash": "sha256:" + "2" * 64, "chosen": {"max_len": 2}},
            expected,
            listed,
        )
    with pytest.raises(freeze.FreezeRefused, match="exactly the fields"):
        freeze.check_chosen({**expected, "cut": 0.4}, expected, listed)


def _objects(one, area):
    return sorted(p for p in (one.location / area / "sha256").rglob("*") if p.is_file())


def test_a_tampered_chosen_settings_file_is_refused_by_its_hash(lab):
    one = lab(plan_entry(sweep=SWEPT))
    one.describe()
    one.run("m", 1, METHOD_PLACE)
    one.run("s", 2, TRUTH_PLACE)
    (kept,) = _objects(one, rendezvous.TO_METHOD)
    document = json.loads(kept.read_bytes())
    document["chosen"] = {"max_len": 1}
    kept.write_bytes(canon.canonical(document))
    with pytest.raises(rendezvous.RendezvousRefused, match="chosen-settings.json: the file"):
        one.run("m", 1, METHOD_PLACE)
    m, _, _ = one.host("m")
    assert len(m.runtime.ran) == 2  # the two validation reads: no test read was started


def test_a_file_that_does_not_match_its_manifests_hash_refuses_the_step_that_reads_it(lab):
    """Acceptance scenario 34: "a file whose content does not match the hash a manifest
    names ... the step refuses, naming the file"."""
    one = lab()
    one.describe()
    one.run("m", 1, METHOD_PLACE)
    for kept in _objects(one, rendezvous.FROM_METHOD):
        if b'"directed"' in kept.read_bytes():
            kept.write_bytes(b'{"directed": [], "bidirected": []}')
    with pytest.raises(rendezvous.RendezvousRefused, match="val-predict/scores.json: the file"):
        one.run("s", 2, TRUTH_PLACE)
    s, _, _ = one.host("s")
    assert s.bench.calls == [] and not s.marks.holds_truth(CORPUS.name)


def test_a_wait_that_passes_its_cap_ends_cleanly_and_the_run_resumes_on_another_host(lab):
    """A method host that is alone waits out its cap and ends without a fault. A second
    method host, with marks of its own and nothing of the first's on its disk, is given the
    same number and reads test: the split form, from the store alone."""
    one = lab(plan_entry(sweep=SWEPT))
    one.describe()
    waited = one.run("m", 1, METHOD_PLACE)
    assert waited["ended"] == job.WAITING
    assert _outcomes(waited)["wait-chosen-settings"].startswith("ended: nothing was announced")
    m, _, _ = one.host("m")
    assert m.clock() >= 60 and len(m.runtime.ran) == 2
    one.run("s", 2, TRUTH_PLACE)

    resumed = one.run("m2", 1, "replica:method-2")
    assert resumed["ended"] == job.COMPLETE
    assert _outcomes(resumed)["val-predict-0"] == "skipped: its outputs were sent on before"
    assert _outcomes(resumed)["send-validation"] == "sent before"
    m2, _, _ = one.host("m2")
    assert len(m2.runtime.ran) == 1 and "test" in m2.runtime.ran[0]
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    entry, _ = one.entry()
    places = [step["host"]["place"] for step in entry["steps"] if step["side"] == "method"]
    assert places == [METHOD_PLACE, METHOD_PLACE, "replica:method-2"]
    f1.check(_receipted(entry), "the entry")


def _receipted(entry):
    staged = json.loads(canon.canonical(entry))
    for prediction in staged["predictions"].values():
        if "hash" in prediction:
            prediction["receipt"] = {"checked": NOW}
    return staged


def test_a_plan_that_splits_its_method_work_describes_three_hosts(lab):
    one = lab(plan_entry(sweep=SWEPT), method_hosts="split")
    document = one.describe()
    assert [host["side"] for host in document["hosts"]] == ["method", "truth", "method"]
    kinds = [[step["kind"] for step in host["steps"]] for host in document["hosts"]]
    assert kinds[0] == ["predict", "predict", "send"] and kinds[2] == ["wait", "predict", "send"]
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE  # it waits for nobody
    one.run("s", 2, TRUTH_PLACE)
    assert one.run("m3", 3, "replica:method-3")["ended"] == job.COMPLETE
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    assert one.entry()[0]["scores"]["type-level"]["output"]["directed"]["f1"] == 0.5


def test_a_split_plan_of_an_entry_that_chooses_only_its_cut_makes_no_host_wait_for_truth(lab):
    """The third host writes the chosen settings itself and reads test, before the truth
    host has done anything."""
    one = lab(method_hosts="split")
    document = one.describe()
    kinds = [[step["kind"] for step in host["steps"]] for host in document["hosts"]]
    assert kinds[0] == ["predict", "send"]
    assert kinds[2] == ["write-chosen-settings", "predict", "send"]
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE
    assert one.run("m3", 3, "replica:method-3")["ended"] == job.COMPLETE
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    assert one.entry()[0]["scores"]["type-level"]["output"]["directed"]["f1"] == 0.5


def _stopped_on(split):
    def fail(command):
        if command[command.index("--split") + 1] == split:
            return Exit(None, "time", None, None, None)
        return None

    return fail


def test_a_test_read_stopped_at_a_cap_is_recorded_as_not_run_with_its_reason(lab):
    one = lab()
    one.describe()
    m, _, _ = one.host("m")
    m.runtime.fail = _stopped_on("test")
    reports = one.run_both()
    assert _outcomes(reports[0])["test-read"] == "not run: test-read was stopped at its time cap"
    # the truth host still scores validation and writes the freeze
    assert _outcomes(reports[1])["freeze"] == "frozen"
    assert _outcomes(reports[1])["test-score"].startswith("recorded as not run")
    entry, staging = one.entry()
    assert entry["coordinates"]["split"] == "test"
    assert entry["scores"] == {
        name: {"not_run": "test-read was stopped at its time cap"}
        for name in ("type-level", "type-level-ranking")
    }
    assert all(
        p == {"held": False, "reason": "not run: test-read was stopped at its time cap"}
        for p in entry["predictions"].values()
    )
    assert [step["step"] for step in entry["steps"]] == [
        "val-predict",
        "val-score",
        "freeze",
        "not-run",
    ]
    assert entry["freeze"]["cut"]["value"] == 0.4 and entry["test_read_started"]
    _, landed = store.land(one.root, entry, staging, NOW)
    assert landed and store.problems(one.root) == []
    # it has a freeze, so what the freeze names is kept with it
    assert (one.root / chosen.path_of(entry["freeze"]["chosen_on"]["sweep_table"])).is_file()
    # A point recorded as not run is not run again by the same plan; a later one declares it.
    resolved = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [point.label for point in resolved.points] == [plans.REUSE]
    name = store.current(one.root, resolved.points[0].coordinates, resolved.points[0].digest)
    assert resolved.points[0].reason == (
        f"{name.file_name} (adapter version 1) records that the point was not run; it is not "
        "run again unless a plan declares the re-run by the entry's hash (rerun.entries)"
    )
    assert all(r["ended"] == job.COMPLETE for r in one.run_both())


def test_a_validation_read_that_fails_is_recorded_as_not_run_and_no_test_is_read(lab):
    one = lab()
    one.describe()
    m, _, _ = one.host("m")
    m.runtime.fail = lambda command: Exit(3, None, None, None, None)
    first = one.run("m", 1, METHOD_PLACE)
    assert first["ended"] == job.COMPLETE
    assert _outcomes(first)["val-predict"] == "not run: val-predict ended with exit status 3"
    assert _outcomes(first)["test-read"] == "skipped: the point is recorded as not run"
    assert _outcomes(first)["send-test"] == "skipped: the point is recorded as not run"
    second = one.run("s", 2, TRUTH_PLACE)
    assert second["ended"] == job.COMPLETE
    entry, staging = one.entry()
    assert entry["coordinates"]["split"] == "val" and entry["freeze"] is None
    assert [step["step"] for step in entry["steps"]] == ["not-run"]
    assert store.land(one.root, entry, staging, NOW)[1]
    # it has no freeze, and keeps nothing
    assert not (one.root / chosen.FOLDER).exists() and store.problems(one.root) == []
    resolved = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [(point.label, point.supersedes) for point in resolved.points] == [
        (plans.REUSE, {"test": None, "val": None})
    ]
    assert resolved.points[0].reason.endswith(plans.NOT_RUN_AND_NOT_RUN_AGAIN)
    assert len(m.runtime.ran) == 1


def _failing_at_validation(one):
    """Run a plan's one point with a validation read that fails, and land its entry."""
    m, _, _ = one.host("m")
    m.runtime.fail = lambda command: Exit(3, None, None, None, None)
    one.run("m", 1, METHOD_PLACE), one.run("s", 2, TRUTH_PLACE)
    entry, staging = one.entry()
    path, landed = store.land(one.root, entry, staging, NOW)
    assert landed and entry["coordinates"]["split"] == "val"
    return entry, _current(one, "val")


def _current(one, split):
    (point,) = one.resolution.points
    coordinates = coords.Coordinates(**{**point.coordinates.as_document(), "split": split})
    return store.current(one.root, coordinates, point.digest)


def test_a_declared_rerun_that_fails_at_validation_again_supersedes_in_its_own_split_folder(lab):
    """Owner's ruling, 2026-12-18. An entry supersedes the current entry of its own split
    folder, at `val` as at `test`. (Before it, the plan named nothing to supersede at `val`
    and landing refused the second not-run entry as a second current entry.)"""
    one = lab()
    one.describe()
    first, held = _failing_at_validation(one)
    assert first["supersedes"] is None

    document = one.again("2026-12-04-again", plan_entry(rerun_entries=[held.hash]))
    (point,) = one.resolution.points
    assert (point.label, point.supersedes) == (plans.RERUN, {"test": None, "val": held.hash})
    assert next(iter(document["points"].values()))["supersedes"] == point.supersedes
    second, now_held = _failing_at_validation(one)
    assert second["supersedes"] == held.hash and now_held.supersedes == held.hash
    assert store.problems(one.root) == [] and _current(one, "test") is None


def test_a_rerun_the_plan_does_not_declare_is_refused_at_val_as_at_test(lab):
    """A record of a point not run is current at `val`. A second one there is refused
    unless the plan it names declares the re-run: landing asks that plan, and nobody
    states it."""
    one = lab()
    one.describe()
    first, held = _failing_at_validation(one)
    _, staging = one.collect()
    # a second record under the same plan, which declares nothing
    second = json.loads(canon.canonical(first))
    second["supersedes"] = held.hash
    second["budget"]["planned"] = {"amount": 1.0, "unit": "hours"}
    wanted = "declares no re-run of what has landed at its point"
    with pytest.raises(store.LandingRefused, match=wanted) as refusal:
        store.land(one.root, second, staging, NOW)
    assert "(plans/2026-12-03-floors.toml)" in str(refusal.value)
    # under a plan that declares it, the record lands
    one.again("2026-12-04-again", plan_entry(rerun_entries=[held.hash]))
    again, now_held = _failing_at_validation(one)
    assert again["supersedes"] == held.hash and now_held.supersedes == held.hash


def test_a_points_state_is_its_test_entry_where_there_is_one_and_no_link_crosses_folders(lab):
    """A declared re-run of a point not run at `val` that now ends well lands a test entry
    that supersedes nothing: the `test` folder was empty, and the not-run entry stays the
    current one of the `val` folder. From then on the point's state is the test entry. A
    later re-run names it; an entry it writes at `val` would supersede the entry there."""
    one = lab()
    one.describe()
    _, held = _failing_at_validation(one)

    one.again("2026-12-04-again", plan_entry(rerun_entries=[held.hash]))
    assert all(r["ended"] == job.COMPLETE for r in one.run_both())
    entry, staging = one.entry()
    assert entry["coordinates"]["split"] == "test" and entry["supersedes"] is None
    assert store.land(one.root, entry, staging, NOW)[1]
    scored = _current(one, "test")
    assert _current(one, "val").hash == held.hash and store.problems(one.root) == []

    # the plan that declared the re-run of the not-run entry now finds the test entry: reused
    one.resolution = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [(p.label, p.supersedes) for p in one.resolution.points] == [
        (plans.REUSE, {"test": None, "val": None})
    ]
    # a plan that declares the re-run of the test entry supersedes in each folder its own
    one.again("2026-12-05-third", plan_entry(rerun_entries=[scored.hash]))
    assert [(p.label, p.supersedes) for p in one.resolution.points] == [
        (plans.RERUN, {"test": scored.hash, "val": held.hash})
    ]
    # the record at `val` is older than the scored entry: no attempt at this re-run left it
    assert one.resolution.points[0].reason.endswith("has landed and the plan declares the re-run")
    third, now_held = _failing_at_validation(one)
    assert third["supersedes"] == held.hash and now_held.hash != held.hash
    # the re-run failed at validation: the point's state is still its scored test entry
    assert _current(one, "test").hash == scored.hash and store.problems(one.root) == []
    resolved = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [p.label for p in resolved.points] == [plans.RERUN]
    # one attempt at the re-run failed, and the older record is not counted as another
    assert "; the re-run was tried once before and failed at validation (1 under this plan)" in (
        resolved.points[0].reason
    )


def _failing_and_saying(runtime, said, status):
    """Make every method process of a runtime write `said` to its standard error and end
    with exit status `status`."""
    run = runtime.run

    def failing(identifier, seconds, stdout, stderr):
        command = list(runtime.described[identifier].command)
        if len(command) > 3 and command[3] == "tbh-canary":
            return run(identifier, seconds, stdout, stderr)
        runtime.ran.append(command)
        stderr.write(said.encode("utf-8"))
        stderr.flush()
        return Exit(status, None, None, None, None)

    runtime.run = failing


def _exec(one, monkeypatch, name, number, place):
    """`tbh job exec` for one host of a lab's run, on the machine `name`: its exit status."""
    made, work, cache = one.host(name)
    monkeypatch.setattr(job, "this_host", lambda root: made)
    description = one.tmp / "run.json"
    description.write_bytes(canon.canonical(one.document))
    arguments = ["job", "exec", "--root", str(one.root), "--description", str(description)]
    arguments += ["--host", str(number), "--store", str(one.location), "--place", place]
    arguments += ["--work", str(work), "--cache", str(cache)]
    return cli.main(arguments)


SAID = "Traceback (most recent call last):\nValueError: no column named parent\n"


def test_a_failed_rerun_of_a_scored_point_shows_on_both_hosts_and_in_the_plan(
    lab, monkeypatch, capsys
):
    """Owner's ruling, 2026-12-23. A declared re-run of a scored point that fails at
    validation is tried again each time its plan is run, and the failure is made visible:
    `tbh job exec` names the point last and ends with a status of its own, on both hosts;
    the host that saw the process fail prints what it last said; and `tbh plan resolve`,
    asked again, says that the re-run was tried before and failed. (Until then both hosts
    ended `complete` with exit status 0, the report dropped the method's last output, and
    the plan gave the ordinary reason of a re-run.)"""
    one = lab()
    one.describe()
    assert _exec(one, monkeypatch, "m", 1, METHOD_PLACE) == 0
    assert _exec(one, monkeypatch, "s", 2, TRUTH_PLACE) == 0
    # a run with nothing not run ends as it did
    assert (
        capsys.readouterr()
        .out.rstrip()
        .endswith(f"host 2 of {describe.run_id(one.document)}: complete")
    )
    entry, staging = one.entry()
    assert store.land(one.root, entry, staging, NOW)[1]
    scored = _current(one, "test")

    one.again("2026-12-04-again", plan_entry(rerun_entries=[scored.hash]))
    (point,) = one.resolution.points
    declared = f"{scored.file_name} (adapter version 1) has landed and the plan declares the re-run"
    assert (point.label, point.reason) == (plans.RERUN, declared)
    run, name = describe.run_id(one.document), point.name
    m, _, _ = one.host("m")
    _failing_and_saying(m.runtime, SAID, 3)
    stays = (
        f"    this was a declared re-run of {scored.hash}, which stays the point's state; the "
        "same plan, run again, tries the re-run again"
    )
    for _ in range(2):  # a host that is started again says the same
        assert _exec(one, monkeypatch, "m", 1, METHOD_PLACE) == commands_job.NOT_RUN_STATUS
        assert capsys.readouterr().out.splitlines()[-6:] == [
            f"not run: {name}, at split val: val-predict ended with exit status 3",
            "    not run: val-predict ended with exit status 3 (floor/bigram/none/frozen):",
            "    Traceback (most recent call last):",
            "    ValueError: no column named parent",
            stays,
            f"host 1 of {run}: complete, with 1 point not run",
        ]
    assert len(m.runtime.ran) == 1
    # the truth host records the point, and says so too; it was not sent the process's output
    for _ in range(2):
        assert _exec(one, monkeypatch, "s", 2, TRUTH_PLACE) == commands_job.NOT_RUN_STATUS
        assert capsys.readouterr().out.splitlines()[-3:] == [
            f"not run: {name}, at split val: val-predict ended with exit status 3",
            stays,
            f"host 2 of {run}: complete, with 1 point not run",
        ]
    report = one.run("s", 2, TRUTH_PLACE)
    assert report["not_run"] == [
        {
            "point": name,
            "split": "val",
            "reason": "val-predict ended with exit status 3",
            "scored_entry_stays": scored.hash,
        }
    ]

    failed, staging = one.entry()
    assert failed["coordinates"]["split"] == "val" and failed["supersedes"] is None
    assert store.land(one.root, failed, staging, NOW)[1]
    first = _current(one, "val")
    assert _current(one, "test").hash == scored.hash
    # the same plan, resolved again: the re-run is tried again, and the plan says why
    one.describe()
    (point,) = one.resolution.points
    assert (point.label, point.supersedes) == (
        plans.RERUN,
        {"test": scored.hash, "val": first.hash},
    )
    assert point.reason == (
        f"{declared}; the re-run was tried once before and failed at validation (1 under "
        f"this plan), last recorded in {first.file_name}: val-predict ended with exit status "
        "3. The scored entry is still the point's state, so the re-run is tried again"
    )
    # it fails again, and a later plan that declares the same re-run is told of both
    again, second = _failing_at_validation(one)
    assert again["supersedes"] == first.hash
    one.again("2026-12-05-third", plan_entry(rerun_entries=[scored.hash]))
    (point,) = one.resolution.points
    assert point.reason.startswith(
        f"{declared}; the re-run was tried 2 times before and failed at validation (0 under "
        f"this plan), last recorded in {second.file_name}: "
    )


def test_a_first_run_that_fails_is_named_last_too_and_is_no_rerun(lab, monkeypatch, capsys):
    """Any point not run ends its host with the status of its own, not a re-run alone. A
    test read that fails lands at split `test`."""
    one = lab()
    one.describe()
    m, _, _ = one.host("m")
    m.runtime.fail = _stopped_on("test")
    assert _exec(one, monkeypatch, "m", 1, METHOD_PLACE) == commands_job.NOT_RUN_STATUS
    (point,) = one.resolution.points
    assert capsys.readouterr().out.splitlines()[-3:] == [
        f"not run: {point.name}, at split test: test-read was stopped at its time cap",
        "    not run: test-read was stopped at its time cap (floor/bigram/none/frozen)",
        f"host 1 of {describe.run_id(one.document)}: complete, with 1 point not run",
    ]
    assert _exec(one, monkeypatch, "s", 2, TRUTH_PLACE) == commands_job.NOT_RUN_STATUS
    assert capsys.readouterr().out.splitlines()[-2:] == [
        f"not run: {point.name}, at split test: test-read was stopped at its time cap",
        f"host 2 of {describe.run_id(one.document)}: complete, with 1 point not run",
    ]


@pytest.mark.parametrize(
    ("ended", "reason", "said"),
    [
        (
            Exit(137, None, None, None, MemoryFlag(15, False)),
            "test-read ended with exit status 137",
            "; the runtime's memory flag was not set after asking again 15 times, 0.2 s apart:",
        ),
        (
            Exit(None, "memory", None, None, MemoryFlag(3, True)),
            "test-read was stopped at its memory cap",
            "; the runtime's memory flag was set after asking again 3 times, 0.2 s apart",
        ),
    ],
    ids=["never", "late"],
)
def test_what_the_memory_flag_did_stays_on_the_host_that_ran_the_process(
    lab, monkeypatch, capsys, ended, reason, said
):
    """Owner's ruling, 2026-12-30. Where a process ended by a kill, the host that ran it
    says how many times the runtime was asked again for its memory flag, or that the flag
    never came. That is a diagnostic: the reason, in fixed words, is as it was, and it is
    all the truth host is sent and all the entry holds."""
    one = lab()
    one.describe()
    m, _, _ = one.host("m")
    m.runtime.fail = lambda command: ended if "test" in command else None
    assert _exec(one, monkeypatch, "m", 1, METHOD_PLACE) == commands_job.NOT_RUN_STATUS
    (point,) = one.resolution.points
    assert capsys.readouterr().out.splitlines()[-3:] == [
        f"not run: {point.name}, at split test: {reason}",
        f"    not run: {reason} (floor/bigram/none/frozen){said}",
        f"host 1 of {describe.run_id(one.document)}: complete, with 1 point not run",
    ]
    assert _exec(one, monkeypatch, "s", 2, TRUTH_PLACE) == commands_job.NOT_RUN_STATUS
    assert capsys.readouterr().out.splitlines()[-2:] == [
        f"not run: {point.name}, at split test: {reason}",
        f"host 2 of {describe.run_id(one.document)}: complete, with 1 point not run",
    ]
    entry, _ = one.entry()
    assert "memory flag" not in canon.canonical(entry).decode("utf-8")
    assert {score["not_run"] for score in entry["scores"].values()} == {reason}


def test_a_rerun_of_a_scored_point_that_fails_at_test_is_not_tried_again(lab):
    """Only a failure at validation leaves the scored entry the point's state. A declared
    re-run that fails at test lands a record of a point not run at split `test`, which
    supersedes the scored entry and is the point's state from then on: the plan does not
    name it, and labels the point `reuse`."""
    one = lab()
    one.describe()
    one.run_both()
    entry, staging = one.entry()
    assert store.land(one.root, entry, staging, NOW)[1]
    scored = _current(one, "test")

    one.again("2026-12-04-again", plan_entry(rerun_entries=[scored.hash]))
    m, _, _ = one.host("m")
    m.runtime.fail = _stopped_on("test")
    reports = one.run_both()
    (point,) = one.resolution.points
    # at split `test` the scored entry is superseded, so nothing is said to stay
    assert reports[-1]["not_run"] == [
        {"point": point.name, "split": "test", "reason": "test-read was stopped at its time cap"}
    ]
    failed, staging = one.entry()
    assert failed["coordinates"]["split"] == "test" and failed["supersedes"] == scored.hash
    assert store.land(one.root, failed, staging, NOW)[1]
    (point,) = plans.resolve(one.root, plans.load(one.root, one.plan_path)).points
    assert point.label == plans.REUSE and point.reason.endswith(plans.NOT_RUN_AND_NOT_RUN_AGAIN)


def test_landing_reads_the_plan_and_keeps_what_the_freeze_names(lab):
    """Owner's ruling, 2026-12-22. The sweep table and the validation score documents a
    freeze names come with the result, are staged, and are kept in the record; the
    validation predictions are not. Landing takes the re-run declaration from the plan the
    entry names and from nobody else. (Until this was built landing believed its caller
    both ways, and kept nothing of what the freeze names.)"""
    one = lab()
    one.describe()
    one.run_both()
    first, staging = one.entry()
    chosen_on = first["freeze"]["chosen_on"]
    named = [chosen_on["sweep_table"], *chosen_on["scores"]]
    assert chosen_on["scores"] and all(staging.fetch(name) is not None for name in named)
    assert all(staging.fetch(name) is None for name in chosen_on["predictions"])
    assert store.land(one.root, first, staging, NOW)[1]
    scored = _current(one, "test")
    for name in named:
        data = (one.root / chosen.path_of(name)).read_bytes()
        assert canon.content_hash(data) == name and data == canon.canonical(json.loads(data))
    assert len(list((one.root / chosen.FOLDER).iterdir())) == len(named)
    # the kept table is the one the choice was made on: a row for each value of the plan's
    # cut, each naming a kept score document, and the frozen cut among them
    table = json.loads((one.root / chosen.path_of(chosen_on["sweep_table"])).read_bytes())
    assert [row["cut"] for row in table["rows"]] == CUTS
    assert {row["score"] for row in table["rows"]} == set(chosen_on["scores"])
    assert first["freeze"]["cut"]["value"] in CUTS and store.problems(one.root) == []

    # a second result of the same plan, which declares no re-run: refused
    second = json.loads(canon.canonical(first))
    second["supersedes"] = scored.hash
    second["budget"]["planned"] = {"amount": 1.0, "unit": "hours"}
    assert plans.load(one.root, one.plan_path).entries[0].rerun_entries == ()
    with pytest.raises(store.LandingRefused, match="declares no re-run of what has landed"):
        store.land(one.root, second, staging, NOW)

    # a re-run its plan declares lands, and nobody states it
    one.again("2026-12-04-again", plan_entry(rerun_entries=[scored.hash]))
    assert [p.label for p in one.resolution.points] == [plans.RERUN]
    one.run_both()
    third, staging = one.entry()
    assert third["supersedes"] == scored.hash
    assert store.land(one.root, third, staging, NOW)[1]
    assert _current(one, "test").supersedes == scored.hash and store.problems(one.root) == []


def test_a_truth_host_started_again_after_the_freeze_still_keeps_what_it_names(lab):
    """The sweep table and the score documents cross with the freeze, so a fresh machine
    given the truth host's number scores test and keeps them with the result, though it
    never scored validation."""
    one = lab(plan_entry(sweep=SWEPT))
    one.describe()
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.WAITING
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.WAITING
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE
    assert one.run("another", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    entry, staging = one.entry()
    chosen_on = entry["freeze"]["chosen_on"]
    # two candidates at each value of the cut
    table = json.loads(staging.fetch(chosen_on["sweep_table"]).read_bytes())
    assert len(table["rows"]) == len(SWEPT["max_len"]) * len(CUTS)
    assert store.land(one.root, entry, staging, NOW)[1] and store.problems(one.root) == []
    assert (one.root / chosen.path_of(chosen_on["sweep_table"])).is_file()


def test_test_is_not_scored_before_its_freeze_is_written(lab):
    """Where only the cut is chosen the test read reaches the truth host before any freeze
    exists. The step that scores test reads the cut from the freeze and from nothing else:
    asked before the freeze is written, it refuses."""
    one = lab()
    document = one.describe()
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE
    made, work, cache = one.host("s")
    carrying = job._Run(document, 2, one.location, TRUTH_PLACE, work, cache, made)
    (score,) = [s for s in carrying.part["steps"] if s["kind"] == describe.SCORE_TEST]
    with pytest.raises(job.JobRefused, match="no freeze has been written for it"):
        carrying.score_test(score)
    assert made.bench.calls == [] and one.collect()[0] == {score["point"]: None}
    # in the order the description gives, it is written first
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    assert one.entry()[0]["freeze"]["cut"]["value"] == 0.4


def _unscorable_validation(bench):
    """A scoring environment that fails on every prediction of a validation read."""
    scoring = bench.score

    def score(root, pin, scenario, call, predictions, truth, arguments, out):
        if "candidate-" in str(predictions):
            raise bench_call.ScoringFailed("the scoring program failed: exit status 1")
        return scoring(root, pin, scenario, call, predictions, truth, arguments, out)

    bench.score = score


def test_a_validation_that_cannot_be_scored_after_the_test_read_leaves_the_point_not_run(lab):
    """Owner's ruling, 2026-12-17. The validation read and the test read both end well, and
    validation then cannot be scored: no freeze can be written, and the truth host never
    scores test. The point is not run at split `val`, with the reason; its entry states the
    test read as a step; the unscored test prediction is not kept."""
    one = lab()
    one.describe()
    s, _, _ = one.host("s")
    _unscorable_validation(s.bench)
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE
    report = one.run("s", 2, TRUTH_PLACE)
    assert report["ended"] == job.COMPLETE
    reason = "validation could not be scored: the scoring program failed on its prediction"
    assert _outcomes(report)["val-score"] == reason
    assert _outcomes(report)["freeze"].startswith("skipped: validation could not be scored")
    assert _outcomes(report)["test-score"] == f"recorded as not run: {reason}"
    assert s.bench.calls == []  # test was never scored

    entry, staging = one.entry()
    assert entry["coordinates"]["split"] == "val"
    assert entry["freeze"] is None
    assert entry["scores"] == {
        name: {"not_run": reason} for name in ("type-level", "type-level-ranking")
    }
    assert all(
        p == {"held": False, "reason": f"not run: {reason}"} for p in entry["predictions"].values()
    )
    # the record shows that test was read once at these coordinates, and never scored
    steps = entry["steps"]
    assert [(step["step"], step["side"]) for step in steps] == [
        ("val-predict", "method"),
        ("chosen-settings", "method"),
        ("test-read", "method"),
        ("not-run", "truth"),
    ]
    # the start of the test read follows the test read, not the split (ruling, 2026-12-18)
    assert entry["test_read_started"] == steps[2]["started"]
    received = {item["from_step"]: item for item in steps[3]["read"]}
    assert sorted(received) == ["test-read", "val-predict"]
    assert received["test-read"]["hash"] in {w["hash"] for w in steps[2]["wrote"]}
    # the unscored test prediction is not kept: the results area holds the entry and locks
    kept = [
        json.loads(p.read_bytes()) for p in _objects(one, rendezvous.RESULTS) if p.suffix == ".json"
    ]
    assert not any("directed" in document for document in kept)
    _, landed = store.land(one.root, entry, staging, NOW)
    assert landed and store.problems(one.root) == []
    # a later read at those coordinates is a re-run that a plan declares
    resolved = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [point.label for point in resolved.points] == [plans.REUSE]
    assert resolved.points[0].reason.endswith(plans.NOT_RUN_AND_NOT_RUN_AGAIN)
    assert all(r["ended"] == job.COMPLETE for r in one.run_both())


def test_a_validation_prediction_that_is_no_input_of_the_scorer_is_such_a_validation(
    lab, monkeypatch
):
    """The other way a validation cannot be scored: its prediction is not in the scorer's
    input shape. A refusal of anything else still stops the host."""
    one = lab()
    one.describe()
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE
    scenario = scenarios.of("structure-population")
    check = scenario.check

    def refusing(document, what):
        if what.endswith("/val-predict"):
            raise scenarios.ScenarioRefused(f"{what}.directed is not a list of edges")
        return check(document, what)

    monkeypatch.setattr(scenario, "check", refusing)
    report = one.run("s", 2, TRUTH_PLACE)
    reason = "validation could not be scored: its prediction is not in the scorer's input shape"
    assert _outcomes(report)["val-score"] == reason
    entry, _ = one.entry()
    assert entry["coordinates"]["split"] == "val"
    assert {score["not_run"] for score in entry["scores"].values()} == {reason}
    # what the scenario said is the host's to see, and is in no entry
    s_made, s_work, _ = one.host("s")
    (note,) = s_work.rglob(job.UNSCORED_FILE)
    assert "is not a list of edges" in json.loads(note.read_text())["fault"]
    assert "is not a list of edges" not in json.dumps(entry)


def test_a_validation_of_a_swept_entry_that_cannot_be_scored_still_stops_the_truth_host(lab):
    """No test read was made: the method host waits, and the fault is the operator's to
    look at, as before."""
    one = lab(plan_entry(sweep=SWEPT))
    one.describe()
    s, _, _ = one.host("s")
    _unscorable_validation(s.bench)
    one.run("m", 1, METHOD_PLACE)
    with pytest.raises(bench_call.ScoringFailed):
        one.run("s", 2, TRUTH_PLACE)
    m, _, _ = one.host("m")
    assert len(m.runtime.ran) == 2 and one.collect()[0] == {
        next(iter(one.document["points"])): None
    }


def test_a_plan_that_requires_committed_freezes_keeps_the_order_against_the_test_read(lab):
    """Owner's ruling, 2026-12-17: such a plan keeps today's order for every entry, one that
    chooses only its cut included. Its test read waits for the chosen settings."""
    one = lab(committed="true")
    document = one.describe()
    (point,) = document["points"].values()
    assert point["sweep"] == {} and point["freeze_before"] == "test-read"
    kinds = [[step["kind"] for step in host["steps"]] for host in document["hosts"]]
    assert kinds[0] == ["predict", "send"] and kinds[2] == ["wait", "predict", "send"]
    one.run("m", 1, METHOD_PLACE)
    third = one.run("m3", 3, "replica:method-3")
    assert third["ended"] == job.WAITING  # nothing is read before the truth host has frozen


def test_route_b_nothing_is_chosen_and_the_method_host_writes_the_freeze(lab):
    one = lab()
    add_graph_adapter(one.root)
    one.root, one.plan_path = checkout(one.root, graph_entry())
    document = one.describe()
    assert [point["route"] for point in document["points"].values()] == ["B"]
    kinds = [[step["kind"] for step in host["steps"]] for host in document["hosts"]]
    assert kinds == [["freeze", "predict", "send"], ["wait", "fetch-truth", "score-test"]]
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE  # no wait: no truth is needed
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    entry, staging = one.entry()
    steps = entry["steps"]
    assert [(step["step"], step["side"]) for step in steps] == [
        ("freeze", "method"),
        ("test-read", "method"),
        ("test-score", "truth"),
    ]
    assert steps[0]["isolation"] is None and steps[0]["program"]["name"] == "tbharness:freeze"
    assert steps[1]["isolation"] is not None
    assert entry["freeze"]["cut"] is None
    assert entry["freeze"]["chosen_on"] == freeze.nothing_chosen_on()
    assert sorted(entry["scores"]) == ["type-level"]
    assert entry["scores"]["type-level"]["output"]["directed"]["f1"] == 0.8
    assert store.land(one.root, entry, staging, NOW)[1]
    assert store.problems(one.root) == []


def test_a_swept_setting_of_an_entry_that_emits_a_graph_is_chosen_on_validation(lab):
    one = lab()
    add_graph_adapter(one.root)
    one.root, one.plan_path = checkout(one.root, graph_entry(sweep={"first": [1, 0]}))
    one.describe()
    one.run_both()
    entry, _ = one.entry()
    assert entry["freeze"]["chosen_settings"]["chosen"] == {"first": 0}
    assert entry["freeze"]["cut"] is None


def test_at_run_time_a_truth_host_runs_no_method_and_a_method_host_is_given_no_truth(lab):
    """The second and third refusals, met by a host that is given the wrong number."""
    one = lab(plan_entry(sweep=SWEPT))
    one.describe()
    one.run("m", 1, METHOD_PLACE)
    one.run("s", 2, TRUTH_PLACE)
    with pytest.raises(TruthRefused, match="has run a method"):
        one.run("m", 2, METHOD_PLACE)
    m, _, m_cache = one.host("m")
    assert not m.marks.holds_truth(CORPUS.name) and not (m_cache / CORPUS.path / "graphs").exists()

    # The truth host, given the method host's number, finds validation sent and the chosen
    # settings published, and would read test: it is refused at the launch.
    with pytest.raises(launch.LaunchRefused, match="marked as holding truth"):
        one.run("s", 1, TRUTH_PLACE)
    s, _, _ = one.host("s")
    assert s.runtime.ran == [] and not s.marks.ran_method(CORPUS.name)


def test_a_plan_that_requires_committed_freezes_is_split_and_refuses_an_uncommitted_one(lab):
    """Acceptance scenario 11: "the freeze is not in a pushed commit that the run has checked
    out ... it is refused"."""
    one = lab(committed="true")
    document = one.describe()
    assert one.resolution.method_hosts == plans.SPLIT and len(document["hosts"]) == 3
    one.run("m", 1, METHOD_PLACE)
    one.run("s", 2, TRUTH_PLACE)
    with pytest.raises(freeze.FreezeRefused, match="requires a committed freeze"):
        one.run("m3", 3, "replica:method-3")
    m3, _, _ = one.host("m3")
    assert m3.runtime.ran == [] and not m3.marks.ran_method(CORPUS.name)
    # Whoever lands the run is handed the freeze, at the path it is to be committed at.
    found, _ = one.collect()
    assert list(found.values()) == [None]
    (frozen,) = one.freezes.values()
    assert frozen["cut"] == {"rule": "strictly-above", "value": 0.4}
    assert freeze.committed_path(frozen).parts[:2] == ("record", "_freezes")


def _git(folder, *arguments):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *arguments],
        cwd=folder,
        check=True,
        capture_output=True,
    )


def test_a_host_runs_from_a_commit_and_says_which(tmp_path):
    """A result names the code that made it: a checkout with uncommitted changes to tracked
    files runs nothing."""
    with pytest.raises(job.JobRefused, match="is not a git checkout"):
        job.checkout_commit(tmp_path)
    _git(tmp_path, "init", "--initial-branch=main")
    (tmp_path / "tracked.txt").write_text("one\n")
    _git(tmp_path, "add", "tracked.txt")
    _git(tmp_path, "commit", "-m", "first")
    commit = job.checkout_commit(tmp_path)
    assert len(commit) == 40 and set(commit) <= set("0123456789abcdef")
    (tmp_path / "untracked.txt").write_text("a lock the build kept\n")
    assert job.checkout_commit(tmp_path) == commit  # an untracked file is not a change
    (tmp_path / "tracked.txt").write_text("two\n")
    with pytest.raises(job.JobRefused, match="uncommitted changes to tracked files"):
        job.checkout_commit(tmp_path)


def test_tbh_job_collect_writes_the_entries_and_prints_how_to_land_them(lab, capsys):
    one = lab()
    one.describe()
    one.run_both()
    description = one.tmp / "run.json"
    description.write_bytes(canon.canonical(one.document))
    out = one.tmp / "collected"
    arguments = ["job", "collect", "--description", str(description)]
    arguments += ["--store", str(one.location), "--out", str(out)]
    assert cli.main(arguments) == 0
    printed = capsys.readouterr().out
    (written,) = sorted((out / "entries").glob("*.json"))
    assert f"tbh land --root <checkout> --entry {written} --staging {out / 'staging'}\n" in printed
    assert "--rerun" not in printed
    land = ["land", "--root", str(one.root), "--entry", str(written)]
    land += ["--staging", str(out / "staging")]
    assert cli.main(land) == 0 and store.problems(one.root) == []
    assert capsys.readouterr().out.startswith(
        "landed: record/structure-population/0.3.0/xs/latent/"
    )


def test_a_clock_that_a_test_moves():
    clock = Clock()
    clock.sleep(5)
    assert clock.clock() == 5 and clock.now() == "2026-12-03T10:00:01Z"


def test_adding_an_algorithm_touches_its_own_folder_and_nothing_else(lab):
    """Acceptance scenario 1, as far as it can be shown before the roster file exists: a new
    adapter folder is all it takes for the algorithm to be listed, planned and run."""
    one = lab()
    before = {
        path.relative_to(one.root): path.read_bytes()
        for path in one.root.rglob("*")
        if path.is_file()
    }
    folder = add_graph_adapter(one.root)
    after = {
        path.relative_to(one.root): path.read_bytes()
        for path in one.root.rglob("*")
        if path.is_file() and folder not in path.parents
    }
    assert after == before
    from tbharness import declare

    assert GRAPH_ENTRY in [e.name for a in declare.every(one.root).values() for e in a.entries]
    assert BIGRAM in [e.name for a in declare.every(one.root).values() for e in a.entries]
