"""Launching a method process, as far as it can be tested with no runtime (PRD Non-Negotiable
5; acceptance scenario 10: "a host marked as holding truth ... a method process ... is
refused, and it is still refused after the truth files have been deleted").

The launcher's admission step, `launch.admit`, is the second of the three refusals. The whole
launch is run here against a stand-in runtime that gives what it is asked and runs nothing;
`tests/test_containers.py` runs it against a real one."""

import inspect
import shutil
from pathlib import Path

import pytest
from fixture_corpus import CORPUS, SETTINGS, VIEW, publish
from standin_runtime import ALTERATIONS, Faithful, altered

from tbharness import declare, launch, manifest
from tbharness.host import marks
from tbharness.isolate import build
from tbharness.isolate import image as base_image
from tbharness.isolate.docker import IsolationRefused

ROOT = Path(__file__).resolve().parents[1]
FLOOR = declare.find(ROOT, "floor")
ENTRY = "floor/bigram/none/frozen"
NOW = "2026-12-03T10:00:00Z"
CAPS = launch.Caps(memory_bytes=2**30, processes=256, seconds=60, threads=1)
PASSED = object()


@pytest.fixture
def kept(tmp_path):
    (tmp_path / "marks").mkdir()
    return marks.Marks(tmp_path / "marks")


def _mark(kept, kind):
    with kept.lock():
        kept.set(kind, CORPUS.name, "a test", NOW)


def test_a_host_that_passes_is_marked_as_having_run_a_method(kept):
    host, report = launch.admit(kept, CORPUS.name, "replica:method-1", NOW, lambda: PASSED)
    assert report is PASSED
    assert host["place"] == "replica:method-1"
    assert (host["holds_truth"], host["ran_method"]) == (False, False)  # as read at the start
    assert kept.ran_method(CORPUS.name) and not kept.holds_truth(CORPUS.name)
    assert kept.listing()[0]["how"] == launch.HOW_MARKED
    again, _ = launch.admit(kept, CORPUS.name, "replica:method-1", NOW, lambda: PASSED)
    assert again["ran_method"] is True and again["id"] == host["id"]


def test_a_method_is_refused_on_a_host_that_holds_truth_and_the_preflight_is_not_run(kept):
    _mark(kept, marks.HOLDS_TRUTH)
    ran = []
    with pytest.raises(launch.LaunchRefused, match="marked as holding truth for someone/bench"):
        launch.admit(kept, CORPUS.name, "off cloud", NOW, lambda: ran.append(1))
    assert ran == [] and not kept.ran_method(CORPUS.name)


def test_it_is_still_refused_after_the_truth_and_the_cache_are_deleted(kept, tmp_path):
    """The mark is outside the cache and the checkout, so deleting either leaves it."""
    cache = tmp_path / "cache"
    folder = publish(cache)
    assert (folder / "graphs" / "scoring-target.json").is_file()
    _mark(kept, marks.HOLDS_TRUTH)
    shutil.rmtree(cache)
    assert not cache.exists()
    with pytest.raises(launch.LaunchRefused, match="holding truth"):
        launch.admit(kept, CORPUS.name, "off cloud", NOW, lambda: PASSED)
    other = "someone/bench:instances/xs/latent/seed=1"  # another corpus is another matter
    launch.admit(kept, other, "off cloud", NOW, lambda: PASSED)


def test_a_failed_preflight_sets_no_mark(kept):
    def refuse():
        raise IsolationRefused("no network access", "it reached a public address")

    with pytest.raises(IsolationRefused):
        launch.admit(kept, CORPUS.name, "off cloud", NOW, refuse)
    assert kept.listing() == []
    launch.admit(kept, CORPUS.name, "off cloud", NOW, lambda: PASSED)  # and the lock was released


def test_a_step_that_does_not_say_where_it_ran_is_refused_before_anything(kept):
    with pytest.raises(marks.HostRefused, match="does not say where a step ran"):
        launch.admit(kept, CORPUS.name, "my laptop", NOW, lambda: PASSED)
    assert kept.listing() == []


def test_the_command_of_a_method_process_holds_container_paths_only(tmp_path):
    built = build.Built(tmp_path / "floor-0123", "sha256:" + "0" * 64, "numpy==1\n")
    entry = FLOOR.entry(ENTRY)
    command = launch.command(FLOOR, entry, built, "predict", "request", "test", 3)
    assert command[0] == str(tmp_path / "floor-0123" / "env" / "bin" / "python")
    assert command[1:] == [
        "/tbh/adapter/program.py",
        *("--stage", "predict"),
        *("--entry", ENTRY),
        *("--grain", "request"),
        *("--split", "test"),
        *("--seed", "3"),
        *("--inputs", "/tbh/inputs"),
        *("--settings", "/tbh/settings.json"),
        *("--out", "/tbh/box/out"),
    ]
    for seed in ("3", 3.0, True, -1, None):
        with pytest.raises(launch.LaunchRefused, match="is not a corpus's seed"):
            launch.command(FLOOR, entry, built, "predict", "request", "test", seed)
    with pytest.raises(launch.LaunchRefused, match="stage 'sweep'"):
        launch.command(FLOOR, entry, built, "sweep", "request", "test", 3)


# --- the whole launch, against a stand-in runtime ---------------------------------------------


class Environments(build.Environments):
    """Adapter environments on a scratch folder, with one that counts as built."""

    def built(self, adapter, image, tool):
        folder = self.folder(adapter, image, tool)
        (folder / build.PREFIX / "bin").mkdir(parents=True, exist_ok=True)
        return build.Built(folder, "sha256:" + "ab" * 32, "numpy==2.4.6\n")


@pytest.fixture
def asked(tmp_path, kept, monkeypatch):
    """Everything `launch.launch` is given, over scratch folders: a scratch checkout that
    holds the base-image file, and a scratch home folder, so that the sentinels of a preflight
    are planted nowhere else."""
    corpus = publish(tmp_path / "dataset")
    shutil.copytree(corpus / VIEW, tmp_path / "inputs" / "corpus" / VIEW)
    for name in ("cache", "envs", "home"):
        (tmp_path / name).mkdir()
    shutil.copytree(ROOT / "isolation", tmp_path / "checkout" / "isolation")
    monkeypatch.setattr(build, "home", lambda: tmp_path / "home")
    return {
        "root": tmp_path / "checkout",
        "adapter": FLOOR,
        "entry_name": ENTRY,
        "step": "test-read",
        "stage": "predict",
        "grain": "request",
        "split": "test",
        "corpus": CORPUS,
        "inputs": tmp_path / "inputs",
        "settings": SETTINGS,
        "work": tmp_path / "work",
        "cache": tmp_path / "cache",
        "where": "replica:method-1",
        "caps": CAPS,
        "marks": kept,
        "runtime": Faithful(),
        "environments": Environments(tmp_path / "envs"),
        "also_read": [],
    }


def test_launch_takes_exactly_these_arguments_and_none_that_weakens_it(asked):
    assert list(inspect.signature(launch.launch).parameters) == list(asked)
    assert all(p.default is p.empty for p in inspect.signature(launch.launch).parameters.values())


def test_a_launch_on_a_truth_marked_host_is_refused_before_any_container(asked, kept):
    _mark(kept, marks.HOLDS_TRUTH)
    with pytest.raises(launch.LaunchRefused, match="holding truth"):
        launch.launch(**asked)
    assert asked["runtime"].started == [] and not kept.ran_method(CORPUS.name)


def test_a_host_whose_preflight_reports_nothing_runs_no_method_and_gets_no_mark(asked, kept):
    """The stand-in runs nothing, so the preflight has nothing to show: the launch is refused,
    the method container is never created, and the host is not marked."""
    with pytest.raises(IsolationRefused):
        launch.launch(**asked)
    assert len(asked["runtime"].started) == 1  # the preflight, and nothing after it
    assert kept.listing() == []
    for guarded in (asked["root"], asked["cache"], kept.root, build.home()):
        assert list(guarded.glob(".tbh-sentinel-*")) == [], guarded  # planted, then cleared


@pytest.mark.parametrize("what", sorted(ALTERATIONS))
def test_a_launch_through_a_runtime_that_drops_one_thing_is_refused(asked, kept, what):
    alteration, protection = ALTERATIONS[what]
    asked["runtime"] = altered(Faithful(), alteration)
    with pytest.raises(IsolationRefused) as refusal:
        launch.launch(**asked)
    assert refusal.value.protection == protection
    assert asked["runtime"].started == []  # refused at the read-back: not even the preflight ran
    assert kept.listing() == []


def test_the_settings_file_given_to_the_process_holds_declared_settings_only(asked):
    with pytest.raises(IsolationRefused):
        launch.launch(**asked)
    written = (asked["work"] / "settings.json").read_bytes()
    assert written == b'{"max_len":64,"num_sequences":0,"ordering":"end","sequence_sample":"head"}'
    asked["work"] = asked["work"].with_name("work-2")
    asked["settings"] = {**SETTINGS, "tau": 0.07}
    with pytest.raises(declare.DeclarationRefused, match="'tau' is not one adapter floor declares"):
        launch.launch(**asked)


def test_a_work_folder_is_new_and_an_unbuilt_environment_is_refused(asked, tmp_path):
    asked["work"].mkdir()
    with pytest.raises(launch.LaunchRefused, match="already exists"):
        launch.launch(**asked)
    asked["work"] = tmp_path / "work-2"
    asked["environments"] = build.Environments(tmp_path / "envs")
    with pytest.raises(build.BuildRefused, match="is not built"):
        launch.launch(**asked)
    with pytest.raises(build.BuildRefused, match="does not exist"):
        build.Environments(tmp_path / "no-such-folder").require_folder()


def test_the_environment_folder_is_named_by_recipe_image_and_tool(tmp_path):
    (tmp_path / "envs").mkdir()
    environments = build.Environments(tmp_path / "envs")
    image, tool = base_image.load(ROOT)
    folder = environments.folder(FLOOR, image, tool)
    assert folder.parent == tmp_path / "envs" and folder.name.startswith("floor-")
    other_image = base_image.Image(image.name, image.release, "sha256:" + "1" * 64, image.shell)
    assert environments.folder(FLOOR, other_image, tool) != folder
    assert build.fixed_root() == Path("/opt", "tbharness", "envs")
    assert list(inspect.signature(build.of_this_host).parameters) == []


def test_a_manifest_like_the_one_a_launch_writes_passes_the_manifest_check():
    document = {
        "format": 1,
        "step": "test-read",
        "side": "method",
        "corpus": CORPUS.name,
        "command": ["/opt/tbharness/envs/floor-0/env/bin/python", "/tbh/adapter/program.py"],
        "program": {"name": f"floor:{ENTRY}", "version": "1"},
        "environment": "sha256:" + "ab" * 32,
        "isolation": {
            "runtime": "docker",
            "version": "29.0.0",
            "image": base_image.load(ROOT)[0].reference,
            "checks": ["no network access"],
        },
        "host": {
            "id": "host-" + "0" * 32,
            "place": "off cloud",
            "holds_truth": False,
            "ran_method": False,
        },
        "read": [{"role": "inputs", "from_step": None, "hash": "sha256:" + "1" * 64, "bytes": 3}],
        "wrote": [
            {"role": "prediction:type-level-ranking", "hash": "sha256:" + "2" * 64, "bytes": 5}
        ],
        "started": NOW,
        "finished": NOW,
        "spend": {"amount": 0.5, "unit": "seconds"},
    }
    manifest.check(document, "the step's manifest")
    manifest.check_steps([document], "steps")
