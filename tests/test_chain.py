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

from tbharness import canon, cli, describe, freeze, job, launch, manifest
from tbharness import plan as plans
from tbharness.corpus.fetch import TruthRefused
from tbharness.isolate import build
from tbharness.isolate.docker import Exit
from tbharness.record import store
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


@pytest.fixture
def lab(tmp_path, monkeypatch):
    (tmp_path / "home").mkdir()
    monkeypatch.setattr(build, "home", lambda: tmp_path / "home")

    def make(*entries, **plan):
        return Lab(tmp_path, *entries, **plan)

    return make


def _outcomes(report):
    return {step["step"].rsplit("/", 1)[-1]: step["outcome"] for step in report["steps"]}


def test_route_a_runs_end_to_end_and_its_entry_passes_the_chain_check_and_lands(lab):
    one = lab()
    one.describe()
    first, second, third, fourth = one.run_both()
    assert first["ended"] == job.WAITING and "wait-chosen-settings" in _outcomes(first)
    assert second["ended"] == job.WAITING and _outcomes(second)["freeze"].startswith("frozen")
    assert third["ended"] == job.COMPLETE and _outcomes(third)["val-predict"].startswith("skipped")
    assert fourth["ended"] == job.COMPLETE

    entry, staging = one.entry()
    steps = entry["steps"]
    assert [step["step"] for step in steps] == [
        "val-predict",
        "val-score",
        "freeze",
        "test-read",
        "test-score",
    ]
    assert [step["side"] for step in steps] == ["method", "truth", "truth", "method", "truth"]
    manifest.check_steps(steps, "steps")
    method, truth = {s["host"]["id"] for s in steps[::3]}, {s["host"]["id"] for s in steps[1::3]}
    assert len(method) == 1 and len(truth | {steps[2]["host"]["id"]}) == 1 and method != truth
    assert steps[0]["host"]["place"] == METHOD_PLACE and steps[1]["host"]["place"] == TRUTH_PLACE
    assert not any(step["host"]["holds_truth"] for step in steps if step["side"] == "method")
    assert not any(step["host"]["ran_method"] for step in steps if step["side"] == "truth")

    # The cut was chosen on validation by the plan's rule: F1 is 2/3 at 0.0, 0.2 and 0.4 and
    # 1/2 above, and a tie goes to the larger cut.
    frozen = entry["freeze"]
    assert frozen["cut"] == {"rule": "strictly-above", "value": 0.4}
    assert frozen["chosen_settings"]["chosen"] == {}
    given = [item for item in steps[3]["read"] if item["role"] == "chosen-settings"]
    assert [(i["from_step"], i["hash"]) for i in given] == [
        ("freeze", frozen["chosen_settings_hash"])
    ]
    assert entry["test_read_started"] == steps[3]["started"]
    assert entry["scores"]["type-level"]["output"]["directed"]["f1"] == 0.5
    assert sorted(entry["predictions"]) == ["type-level", "type-level-ranking"]

    path, landed = store.land(one.root, entry, staging, store.RERUN_NOT_DECLARED, NOW)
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
    with pytest.raises(describe.DescriptionRefused, match="nothing to describe"):
        describe.describe(one.root, resolved)
    assert store.land(one.root, entry, staging, store.RERUN_NOT_DECLARED, NOW) == (path, False)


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
    for chosen, fault in (
        ({"max_len": 32}, "which the plan did not list"),
        ({"max_len": 64.0}, "which the plan did not list"),  # written forms are compared
        ({}, "the chosen settings hold no value"),
        ({"max_len": 64, "tau": 0.4}, "'tau' is not one the plan sweeps"),
    ):
        with pytest.raises(freeze.FreezeRefused, match=fault):
            freeze.check_chosen({**expected, "chosen": chosen}, expected, listed)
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
    one = lab()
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
    assert len(m.runtime.ran) == 1  # validation only: no test read was started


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
    one = lab()
    one.describe()
    waited = one.run("m", 1, METHOD_PLACE)
    assert waited["ended"] == job.WAITING
    assert _outcomes(waited)["wait-chosen-settings"].startswith("ended: nothing was announced")
    m, _, _ = one.host("m")
    assert m.clock() >= 60 and len(m.runtime.ran) == 1
    one.run("s", 2, TRUTH_PLACE)

    resumed = one.run("m2", 1, "replica:method-2")
    assert resumed["ended"] == job.COMPLETE
    assert _outcomes(resumed)["val-predict"] == "skipped: its outputs were sent on before"
    assert _outcomes(resumed)["send-validation"] == "sent before"
    m2, _, _ = one.host("m2")
    assert len(m2.runtime.ran) == 1 and "test" in m2.runtime.ran[0]
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    entry, _ = one.entry()
    places = [step["host"]["place"] for step in entry["steps"] if step["side"] == "method"]
    assert places == [METHOD_PLACE, "replica:method-2"]
    f1.check(_receipted(entry), "the entry")


def _receipted(entry):
    staged = json.loads(canon.canonical(entry))
    for prediction in staged["predictions"].values():
        if "hash" in prediction:
            prediction["receipt"] = {"checked": NOW}
    return staged


def test_a_plan_that_splits_its_method_work_describes_three_hosts(lab):
    one = lab(method_hosts="split")
    document = one.describe()
    assert [host["side"] for host in document["hosts"]] == ["method", "truth", "method"]
    kinds = [[step["kind"] for step in host["steps"]] for host in document["hosts"]]
    assert kinds[0] == ["predict", "send"] and kinds[2] == ["wait", "predict", "send"]
    assert one.run("m", 1, METHOD_PLACE)["ended"] == job.COMPLETE  # it waits for nobody
    one.run("s", 2, TRUTH_PLACE)
    assert one.run("m3", 3, "replica:method-3")["ended"] == job.COMPLETE
    assert one.run("s", 2, TRUTH_PLACE)["ended"] == job.COMPLETE
    assert one.entry()[0]["scores"]["type-level"]["output"]["directed"]["f1"] == 0.5


def _stopped_on(split):
    def fail(command):
        if command[command.index("--split") + 1] == split:
            return Exit(None, "time", None, None)
        return None

    return fail


def test_a_test_read_stopped_at_a_cap_is_recorded_as_not_run_with_its_reason(lab):
    one = lab()
    one.describe()
    m, _, _ = one.host("m")
    m.runtime.fail = _stopped_on("test")
    reports = one.run_both()
    assert _outcomes(reports[2])["test-read"] == "not run: test-read was stopped at its time cap"
    assert _outcomes(reports[3])["test-score"].startswith("recorded as not run")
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
    _, landed = store.land(one.root, entry, staging, store.RERUN_NOT_DECLARED, NOW)
    assert landed and store.problems(one.root) == []
    # A point recorded as not run is not run again by the same plan; a later one declares it.
    resolved = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [point.label for point in resolved.points] == [plans.REUSE]
    assert all(r["ended"] == job.COMPLETE for r in one.run_both())


def test_a_validation_read_that_fails_is_recorded_as_not_run_and_no_test_is_read(lab):
    one = lab()
    one.describe()
    m, _, _ = one.host("m")
    m.runtime.fail = lambda command: Exit(3, None, None, None)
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
    assert store.land(one.root, entry, staging, store.RERUN_NOT_DECLARED, NOW)[1]
    resolved = plans.resolve(one.root, plans.load(one.root, one.plan_path))
    assert [(point.label, point.supersedes) for point in resolved.points] == [(plans.REUSE, None)]
    assert len(m.runtime.ran) == 1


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
    assert store.land(one.root, entry, staging, store.RERUN_NOT_DECLARED, NOW)[1]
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
    one = lab()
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
    assert f"tbh land --root <checkout> --entry {written}" in printed
    assert "--rerun not-declared" in printed
    land = ["land", "--root", str(one.root), "--entry", str(written)]
    land += ["--staging", str(out / "staging"), "--rerun", "not-declared"]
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
