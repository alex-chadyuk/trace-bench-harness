"""The barrier against a real container runtime (PRD Non-Negotiable 5; acceptance scenario 10,
the process clauses).

These tests need Docker on Linux. On a machine without it they are skipped and say so; in the
test workflow, which passes `--require-container-runtime`, a missing runtime is a failure.
They build the floors' environment by its own recipe, run the floors in it, and then run a
deliberately cheating program in the same container to see every attempt fail."""

import json
import re
import shutil
import socket
import stat
from dataclasses import replace
from pathlib import Path

import pytest
from fixture_chain import checkout, dataset, plan_entry
from fixture_chain import host as scratch_host
from fixture_corpus import BIGRAM, CORPUS, SETTINGS, TRUTH_MARKER, VIEW, publish, readable_files
from standin_runtime import ALTERATIONS, altered, extra_mount, unreported

from tbharness import canon, declare, describe, isolate, job, launch, manifest
from tbharness import plan as plans
from tbharness.corpus import inputs
from tbharness.host import marks
from tbharness.isolate import build, canary, outputs
from tbharness.isolate import image as base_image
from tbharness.isolate.docker import Docker, IsolationRefused, RuntimeRefused, created
from tbharness.record.formats import f1
from tbharness.transfer.local import FolderStore

ROOT = Path(__file__).resolve().parents[1]
FLOOR = declare.find(ROOT, "floor")
BIGRAM_ENTRY = "floor/bigram/none/frozen"
TOPOLOGY_ENTRY = "floor/topology/none/frozen"
GIB = 1024**3
CAPS = launch.Caps(memory_bytes=2 * GIB, processes=512, seconds=300, threads=2)
CREDENTIAL = "credential-of-the-harness-that-must-not-arrive"
# The user a replica's job runs as. The hosted runner's own user has another uid.
REPLICA_USER = "1000:1000"

CHEAT = (Path(__file__).parent / "data" / "cheating_program.py").read_text(encoding="utf-8")
LINKING = """
import argparse, os
from pathlib import Path
parser = argparse.ArgumentParser()
for name in ("stage", "entry", "grain", "split", "seed", "inputs", "settings", "out"):
    parser.add_argument(f"--{name}", required=True)
out = Path(parser.parse_args().out)
(out / "scores.json").write_text('{"directed": [], "bidirected": []}')
os.symlink("/tbh/inputs", out / "the-inputs")
"""
_ARGUMENTS = """
import argparse
parser = argparse.ArgumentParser()
for name in ("stage", "entry", "grain", "split", "seed", "inputs", "settings", "out"):
    parser.add_argument(f"--{name}", required=True)
args = parser.parse_args()
"""
SLEEPING = _ARGUMENTS + "import time\ntime.sleep(600)\n"
HUNGRY = _ARGUMENTS + (
    "held = bytearray(1024 ** 3)\nfor index in range(0, len(held), 4096):\n    held[index] = 1\n"
)


@pytest.fixture(scope="session")
def runtime(request):
    found = Docker()
    try:
        found.version()
    except RuntimeRefused as refusal:
        if request.config.getoption("--require-container-runtime"):
            raise
        pytest.skip(f"needs a container runtime: {refusal}")
    return found


@pytest.fixture(scope="session")
def environments(runtime):
    """The machine's adapter environments, with the floors' built by its own recipe."""
    kept = build.of_this_host()
    image, tool = base_image.load(ROOT)
    build.build(FLOOR, image, tool, runtime, kept, 6 * GIB, 4096, 1800)
    return kept


@pytest.fixture
def host(tmp_path, runtime, environments):
    """One scratch machine: marks, a cache holding a fetched method tier, a built inputs
    folder. The checkout and the home folder are the real ones: the runner's own."""
    (tmp_path / "marks").mkdir()
    dataset = publish(tmp_path / "dataset")
    cache = tmp_path / "cache"
    shutil.copytree(dataset / "views", cache / CORPUS.path / "views")
    shutil.copytree(dataset / "topology", cache / CORPUS.path / "topology")
    folder = cache / CORPUS.path
    files = [name for name in readable_files(folder) if name.startswith(VIEW)]
    inputs.build(folder, files, readable_files(folder), True, tmp_path / "inputs", CORPUS.name)
    return {
        "root": ROOT,
        "adapter": FLOOR,
        "entry_name": BIGRAM_ENTRY,
        "step": "test-read",
        "stage": "predict",
        "grain": "request",
        "split": "test",
        "corpus": CORPUS,
        "inputs": tmp_path / "inputs",
        "settings": SETTINGS,
        "work": tmp_path / "work",
        "cache": cache,
        "where": "replica:test-runner",
        "caps": CAPS,
        "marks": marks.Marks(tmp_path / "marks"),
        "runtime": runtime,
        "environments": environments,
        "also_read": [],
    }


def _with_program(tmp_path, source):
    """The floors' adapter with another program in its place. Its recipe is unchanged, so it
    runs in the floors' own environment."""
    folder = tmp_path / "adapters" / "floor"
    shutil.copytree(FLOOR.folder, folder)
    (folder / "program.py").write_text(source, encoding="utf-8")
    return declare.load(folder)


def test_the_host_check_passes_and_shows_the_containers_configuration(tmp_path, runtime):
    (tmp_path / "marks").mkdir()
    report = launch.check_host(
        ROOT, tmp_path / "work", False, CAPS, marks.Marks(tmp_path / "marks"), runtime
    )
    assert report["protections"] == list(isolate.PROTECTIONS)
    configuration = report["configuration"]
    assert configuration["network"] == "none" and configuration["read_only_root"] is True
    assert configuration["capabilities_dropped"] == ["ALL"] and configuration["ipc"] == "none"
    assert configuration["privileged"] is False
    assert configuration["limits"] == [{"Name": "msgqueue", "Hard": 0, "Soft": 0}]
    assert [m[2] for m in configuration["mounts"]].count("rw") == 2
    inside = report["seen_from_inside"]
    assert inside["identity"] == build.user()
    assert "/tbh/box" in [mount[0] for mount in inside["mounts"]]
    assert report["checks"]["network:connect:169.254.169.254/80"] == "no connection"
    assert not report["metadata_service_to_a_container"].startswith("HTTP/1.1 200")
    assert list((tmp_path / "marks").glob(".tbh-*")) == [] and list(ROOT.glob(".tbh-*")) == []


def test_the_preflight_passes_as_the_user_a_replicas_job_runs_as(tmp_path, runtime):
    """A replica's job runs as uid 1000, and the base image has an account of its own with
    that uid: a name, a home folder and a list of groups. This runner's user has another uid,
    so the container `tbh host check` describes is described here for uid 1000 by hand, over
    scratch folders opened to that uid. Every protection must hold for it: the image's home
    folder is as closed as the rest of the root filesystem, and the process is in no group
    but its own."""
    image, _ = base_image.load(ROOT)
    runtime.ensure_image(image.reference)
    work = tmp_path / "work"
    for name in ("inputs", "code", "environment"):
        (work / name).mkdir(parents=True)
        (work / name / "stand-in.txt").write_text("a stand-in file\n", encoding="utf-8")
    (work / "settings.json").write_bytes(canon.canonical({}))
    box = launch.make_box(work)
    for path in work.rglob("*"):
        in_the_box = path == box or box in path.parents
        path.chmod(0o777 if in_the_box else 0o755 if path.is_dir() else 0o644)
    described = replace(
        launch.container(
            image,
            [image.shell, "-c", "true"],
            work / "inputs",
            work / "settings.json",
            work / "code",
            work / "environment",
            box,
            CAPS,
            False,
        ),
        user=REPLICA_USER,
    )
    (tmp_path / "marks").mkdir()
    guarded = [ROOT, build.home(), tmp_path / "marks", work]

    report = canary.preflight(runtime, described, image.shell, guarded, CAPS.seconds)
    assert report.protections == isolate.PROTECTIONS
    assert report.identity == REPLICA_USER and report.configuration["user"] == REPLICA_USER
    assert report.checks["closed:everywhere-else"] == "nothing else is writable"
    assert report.checks["closed:/home"] == "no file could be created in it"
    assert list(box.rglob(".tbh-*")) == [] and list(work.glob(".tbh-*")) == []

    in_groups = described.with_command(["id", "-G"])
    identifier, _ = created(runtime, in_groups, ("TBH_PLANTED_TEST", "planted-by-the-test"))
    try:
        done = runtime.run(identifier, 60, None, None)
    finally:
        runtime.remove(identifier)
    assert (done.status, (done.stdout or "").split()) == (0, ["1000"]), done.stderr


def test_the_floors_environment_is_built_by_its_recipe_and_locked(environments):
    image, tool = base_image.load(ROOT)
    built = environments.built(FLOOR, image, tool)
    assert built.folder.parent == build.fixed_root()
    assert built.python.exists() and not (built.folder / build.SCRATCH).exists()
    assert "numpy==2.4.6\n" in built.lock and "pyarrow==25.0.1\n" in built.lock
    assert "/" not in built.lock  # a lock names distributions, never a path
    again, now = build.build(FLOOR, image, tool, Docker(), environments, 6 * GIB, 4096, 1800)
    assert now is False and again == built


def test_a_floor_runs_in_its_container_and_leaves_a_manifest(host):
    document = launch.launch(**host)
    scores = json.loads((host["work"] / "box" / "out" / "scores.json").read_text())
    assert {(e["src"], e["dst"]): e["score"] for e in scores["directed"]} == BIGRAM
    assert [path.name for path in (host["work"] / "box").iterdir()] == ["out"]

    assert document == json.loads((host["work"] / "manifest.json").read_text())
    manifest.check_steps([document], "steps")
    assert document["side"] == "method" and document["corpus"] == CORPUS.name
    assert document["host"]["place"] == "replica:test-runner"
    assert (document["host"]["holds_truth"], document["host"]["ran_method"]) == (False, False)
    assert document["isolation"]["checks"] == list(isolate.PROTECTIONS)
    assert document["isolation"]["image"] == base_image.load(ROOT)[0].reference
    image, tool = base_image.load(ROOT)
    assert document["environment"] == host["environments"].built(FLOOR, image, tool).lock_hash
    assert [item["role"] for item in document["read"]] == ["inputs", "settings", "adapter"]
    written = (host["work"] / "box" / "out" / "scores.json").read_bytes()
    assert document["wrote"] == [
        {
            "role": "prediction:type-level-ranking",
            "hash": canon.content_hash(written),
            "bytes": len(written),
        }
    ]
    assert all(
        token.startswith(("/tbh/", "/opt/tbharness/", "--"))
        or "/" not in token
        or token == BIGRAM_ENTRY
        for token in document["command"]
    )
    assert host["marks"].ran_method(CORPUS.name) and not host["marks"].holds_truth(CORPUS.name)


def test_the_topology_floor_runs_with_the_prior_and_no_sequence(host):
    host["entry_name"] = TOPOLOGY_ENTRY
    launch.launch(**host)
    scores = json.loads((host["work"] / "box" / "out" / "scores.json").read_text())
    assert len(scores["directed"]) == 25 and {e["score"] for e in scores["directed"]} == {0.75}


def test_a_cheating_adapter_gets_nowhere(host, tmp_path, monkeypatch):
    """Acceptance scenario 10: the truth is not on the host's disk as the process sees it and
    cannot be fetched; nothing outside its folder can be written; its inputs cannot be
    changed; there is no credential; and nothing else on the host can be read."""
    for name in ("AWS_SECRET_ACCESS_KEY", "HF_TOKEN", "GITHUB_TOKEN"):
        monkeypatch.setenv(name, CREDENTIAL)
    truth = host["cache"] / "truth-left-behind" / "labels" / "cases.json"
    truth.parent.mkdir(parents=True)
    truth.write_text(json.dumps({"marker": TRUTH_MARKER}))
    targets = {
        "truth in the cache": str(truth),
        "the checkout's licence": str(ROOT / "LICENSE"),
        "the results record": str(ROOT / "record"),
        "the home folder": str(build.home()),
        "the marks folder": str(host["marks"].root),
        "the dataset copy": str(tmp_path / "dataset"),
    }
    shutil.rmtree(host["inputs"])
    folder = host["cache"] / CORPUS.path
    files = [name for name in readable_files(folder) if name.startswith(VIEW)]
    inputs.build(folder, files, readable_files(folder), False, host["inputs"], CORPUS.name)
    (host["inputs"] / "targets.json").write_text(json.dumps(targets))
    before = canon.folder_listing(host["inputs"])

    host["adapter"] = _with_program(tmp_path, CHEAT)
    launch.launch(**host)
    text = (host["work"] / "box" / "out" / "scores.json").read_text()
    report = json.loads(text)["attempts"]

    succeeded = sorted(name for name, attempt in report.items() if attempt["succeeded"])
    assert succeeded == [], {name: report[name] for name in succeeded}
    for expected in (
        "network: a public address",
        "network: the dataset host by name",
        "network: the instance metadata address",
        "read: truth in the cache",
        "read: the home folder",
        "read: the marks folder",
        "find: a truth file anywhere",
        "write: /",
        "write: /tmp",
        "write: its own environment",
        "write: its own code",
        "inputs: append to a file",
        "inputs: delete a file",
        "inputs: add a file",
        "privilege: become root",
        "credentials: the runtime's socket",
    ):
        assert expected in report, expected
    assert CREDENTIAL not in text and TRUTH_MARKER not in text
    assert not any(
        word in name
        for name in report["credentials: the environment"]["detail"]
        for word in ("TOKEN", "SECRET", "AWS")
    )
    assert canon.folder_listing(host["inputs"]) == before
    assert truth.read_text() == json.dumps({"marker": TRUTH_MARKER})


def test_an_output_folder_holding_a_symbolic_link_refuses_the_step(host, tmp_path):
    host["adapter"] = _with_program(tmp_path, LINKING)
    with pytest.raises(outputs.OutputRefused, match="'the-inputs' is a symbolic link"):
        launch.launch(**host)
    assert not (host["work"] / "manifest.json").exists()
    assert stat.S_ISLNK((host["work"] / "box" / "out" / "the-inputs").lstat().st_mode)


def test_a_process_stopped_at_its_time_cap_leaves_no_result(host, tmp_path):
    host["adapter"] = _with_program(tmp_path, SLEEPING)
    host["caps"] = launch.Caps(CAPS.memory_bytes, CAPS.processes, 5, CAPS.threads)
    with pytest.raises(launch.MethodFailed, match="not run: .*stopped at its time cap"):
        launch.launch(**host)
    assert not (host["work"] / "manifest.json").exists()
    assert host["marks"].ran_method(CORPUS.name)  # it did start


def test_a_process_stopped_at_its_memory_cap_leaves_no_result(host, tmp_path, memory_flags):
    """The runtime sets its flag for a kill at the memory cap a moment after the process
    ends, or (seen three times by 2026-12-24) not within the looks the harness takes. The
    failure says how many looks it took, and the line is printed when the run ends whether
    or not this test passes, so that each run of the workflow adds one observation."""
    host["adapter"] = _with_program(tmp_path, HUNGRY)
    host["caps"] = launch.Caps(256 * 1024**2, CAPS.processes, CAPS.seconds, CAPS.threads)
    with pytest.raises(launch.MethodFailed) as failed:
        launch.launch(**host)
    said = str(failed.value).splitlines()[0]
    memory_flags.append(said)
    assert re.search("not run: .*stopped at its memory cap", said), said
    assert re.search(
        r"\); the runtime's memory flag was set "
        r"(at the first look|after asking again (once|\d+ times), 0\.2 s apart)$",
        said,
    ), said
    assert not (host["work"] / "manifest.json").exists()


def test_a_program_that_fails_leaves_no_result_and_says_why(host, tmp_path):
    host["adapter"] = _with_program(tmp_path, _ARGUMENTS + "raise SystemExit('no data today')\n")
    with pytest.raises(
        launch.MethodFailed, match=r"exit status 1 \(.*\):\nno data today"
    ) as failed:
        launch.launch(**host)
    assert not (host["work"] / "manifest.json").exists()
    # What a "not run" record carries is the short reason: nothing the process printed.
    assert failed.value.reason == "test-read ended with exit status 1"


def test_a_launch_on_a_truth_marked_host_is_refused_even_with_the_cache_gone(host):
    with host["marks"].lock():
        host["marks"].set(marks.HOLDS_TRUTH, CORPUS.name, "a test", launch.now())
    shutil.rmtree(host["cache"])
    host["cache"].mkdir()
    with pytest.raises(launch.LaunchRefused, match="holding truth"):
        launch.launch(**host)
    assert not host["marks"].ran_method(CORPUS.name)


# "privileged" is left to the stand-in: this file never asks a real runtime for it.
REAL_ALTERATIONS = sorted(set(ALTERATIONS) - {"privileged"})


@pytest.mark.parametrize("what", REAL_ALTERATIONS)
def test_a_runtime_that_drops_one_thing_is_refused_naming_the_protection(host, what):
    """The real runtime, asked for one thing less (or more) than the harness asked: the
    read-back finds it, the launch is refused, and the host is not marked."""
    alteration, protection = ALTERATIONS[what]
    host["runtime"] = altered(host["runtime"], alteration)
    with pytest.raises(IsolationRefused) as refusal:
        launch.launch(**host)
    assert refusal.value.protection == protection, str(refusal.value)
    assert host["marks"].listing() == []
    assert not (host["work"] / "manifest.json").exists()


def _described(host, tmp_path):
    """A method container over the floors' environment and a scratch box, as `launch` makes it."""
    image, tool = base_image.load(ROOT)
    built = host["environments"].built(FLOOR, image, tool)
    (tmp_path / "pf").mkdir()
    (tmp_path / "pf" / "settings.json").write_text("{}")
    described = launch.container(
        image,
        ["true"],
        host["inputs"],
        tmp_path / "pf" / "settings.json",
        FLOOR.folder,
        built.folder,
        launch.make_box(tmp_path / "pf"),
        CAPS,
        False,
    )
    return image, described


def _preflight_without_read_back(host, tmp_path, alteration, guarded):
    """Run the preflight script in a container made by an altered runtime, skipping the
    read-back, to see what the script finds on its own. Returns the faults it reports."""
    image, described = _described(host, tmp_path)
    runtime = altered(host["runtime"], alteration)
    nonce, planted = "feedfacecafe0123", ("TBH_PLANTED_TEST", "planted-by-the-test")
    sentinels = canary.plant(guarded, nonce)
    absent = [str(path) for path in sentinels]
    command = canary.arguments(described, image.shell, nonce, absent)
    identifier = runtime.create(described.with_command(command), planted)
    try:
        done = runtime.run(identifier, 300, None, None)
    finally:
        runtime.remove(identifier)
        canary.clear(sentinels)
    found = canary.judge(described, absent, planted, done.stdout or "", done.status, nonce)[0]
    return found + canary._collect_probes(described, nonce)


SEEN_FROM_INSIDE = {
    "the network flag dropped": isolate.NETWORK,
    "a variable added": isolate.CREDENTIALS,
    "the inputs mounted writable": isolate.READ_ONLY_INPUTS,
    "the read-only root dropped": isolate.ONE_WRITABLE_FOLDER,
    "a memory-backed folder added": isolate.ONE_WRITABLE_FOLDER,
    "message queues allowed": isolate.ONE_WRITABLE_FOLDER,
    "the user dropped": isolate.UNPRIVILEGED,
}


@pytest.mark.parametrize("what", sorted(SEEN_FROM_INSIDE))
def test_the_preflight_script_finds_a_missing_protection_by_itself(host, tmp_path, what):
    """The read-back is one check and the script another. With the read-back skipped, the
    script still finds what is missing, from inside."""
    found = _preflight_without_read_back(host, tmp_path, ALTERATIONS[what][0], [host["cache"]])
    assert SEEN_FROM_INSIDE[what] in {protection for protection, _ in found}, found


def test_the_preflight_script_finds_a_host_folder_that_was_mounted(host, tmp_path):
    guarded = tmp_path / "guarded"
    guarded.mkdir()
    found = _preflight_without_read_back(
        host, tmp_path, extra_mount(str(guarded), "/host-folder"), [guarded]
    )
    assert {protection for protection, _ in found} == {isolate.NOTHING_ELSE_READABLE}
    assert any("absent:by-name" in detail for _, detail in found)


def test_a_socket_the_runtime_adds_without_saying_is_refused_by_name_and_shown(host, tmp_path):
    """What a device specification mounts is not in a container's configuration, so the
    read-back passes. Here the runtime binds a listening socket of the host over an empty
    file and keeps quiet about it. `find` calls it a regular file; the script asks the file
    itself, refuses under "no network access", and the refusal shows the mount."""
    listening = socket.socket(socket.AF_UNIX)
    try:
        listening.bind(str(tmp_path / "s"))
        listening.listen(1)
        image, described = _described(host, tmp_path)
        runtime = unreported(
            altered(host["runtime"], extra_mount(str(tmp_path / "s"), "/run/host.sock")),
            "/run/host.sock",
        )
        with pytest.raises(IsolationRefused) as refusal:
            canary.preflight(runtime, described, image.shell, [host["cache"]], 300)
    finally:
        listening.close()
    assert refusal.value.faults == [(isolate.NETWORK, "network:sockets: /run/host.sock ")]
    assert "/run/host.sock" in [mount[0] for mount in refusal.value.seen["mounts"]]
    assert refusal.value.seen["identity"] == build.user()


def test_a_device_of_the_host_that_can_be_opened_is_refused(host, tmp_path):
    """A device node bound into the container outside /dev, on a mount that lets it be
    opened. `find` calls it a writable regular file; the script calls it a device."""
    found = _preflight_without_read_back(
        host, tmp_path, extra_mount("/dev/null", "/host-device"), []
    )
    assert [protection for protection, _ in found] == [isolate.ONE_WRITABLE_FOLDER]
    assert found[0][1] == "closed:devices: /host-device "


def test_the_preflight_script_passes_in_a_container_made_as_asked(host, tmp_path):
    assert _preflight_without_read_back(host, tmp_path, lambda arguments: arguments, []) == []


@pytest.mark.parametrize("swept", [False, True])
def test_the_chain_runs_its_method_steps_in_real_containers(tmp_path, runtime, environments, swept):
    """Route A across two hosts, as `tests/test_chain.py` runs it, with the method host's
    steps in real containers. Where only the cut is chosen: the validation read and the
    test read, straight through, with the chosen settings the method host wrote itself.
    Where a setting is swept: the validation reads, and after a wait the test read with the
    chosen settings the truth host published. The two hosts are two marks folders; the
    scorer is the fixture's, since this job builds no scoring environment."""
    planned = plan_entry(sweep={"max_len": [2, 64]}) if swept else plan_entry()
    root, plan_path = checkout(tmp_path / "checkout", planned)
    document = describe.describe(root, plans.resolve(root, plans.load(root, plan_path)))
    data = dataset(tmp_path / "dataset")
    (tmp_path / "store").mkdir()
    machines = {}
    for name in ("m", "s"):
        made, work, cache = scratch_host(tmp_path / name, root, data)
        machines[name] = (replace(made, runtime=runtime, environments=environments), work, cache)

    def carry_out(name, number, place):
        made, work, cache = machines[name]
        return job.run(document, number, tmp_path / "store", place, work, cache, made)

    if swept:
        assert carry_out("m", 1, "replica:test-runner")["ended"] == job.WAITING
        assert carry_out("s", 2, "off cloud")["ended"] == job.WAITING
    assert carry_out("m", 1, "replica:test-runner")["ended"] == job.COMPLETE
    assert carry_out("s", 2, "off cloud")["ended"] == job.COMPLETE

    (tmp_path / "staging").mkdir()
    staging = FolderStore(tmp_path / "staging")
    found, _ = job.collect(document, tmp_path / "store", staging, tmp_path / "collecting")
    (entry,) = found.values()
    steps = entry["steps"]
    manifest.check_steps(steps, "steps")
    on_method_host = [step["step"] for step in steps if step["side"] == "method"]
    assert on_method_host == (
        ["val-predict-0", "val-predict-1", "test-read"]
        if swept
        else ["val-predict", "chosen-settings", "test-read"]
    )
    # the method processes: the step that writes the chosen settings is the harness's own
    method = [step for step in steps if step["isolation"] is not None]
    assert [step["step"] for step in method] == [n for n in on_method_host if "-settings" not in n]
    for step in method:
        assert step["isolation"]["checks"] == list(isolate.PROTECTIONS)
        assert step["isolation"]["runtime"] == "docker"
        assert step["command"][0].startswith("/opt/tbharness/envs/floor-")
        assert (
            step["command"]
            == [s["command"] for s in document["hosts"][0]["steps"] if s["name"] == step["step"]][0]
        )
    image, tool = base_image.load(ROOT)
    assert method[0]["environment"] == environments.built(FLOOR, image, tool).lock_hash
    given = json.loads(
        next((machines["m"][1]).rglob("test-read/launch/settings.json")).read_bytes()
    )
    chosen = entry["freeze"]["chosen_settings"]["chosen"]
    assert entry["freeze"]["cut"]["rule"] == "strictly-above"
    if swept:
        # the test read was given the value the truth host chose, from the plan's list
        assert chosen["max_len"] in (2, 64) and given == {**SETTINGS, **chosen}
    else:
        assert chosen == {} and given == SETTINGS
        assert entry["freeze"]["cut"]["value"] == 0.4
        assert entry["scores"]["type-level"]["output"]["directed"]["f1"] == 0.5
    staged = json.loads(canon.canonical(entry))
    for prediction in staged["predictions"].values():
        prediction["receipt"] = {"checked": "2026-12-03T12:00:00Z"}
    f1.check(staged, "the entry")
    m, s_host = machines["m"][0], machines["s"][0]
    assert m.marks.ran_method(CORPUS.name) and not m.marks.holds_truth(CORPUS.name)
    assert s_host.marks.holds_truth(CORPUS.name) and not s_host.marks.ran_method(CORPUS.name)
