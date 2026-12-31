"""The container a method process runs in, as far as it can be tested with no runtime
(PRD Non-Negotiable 5; acceptance scenario 10: "a host that cannot give a method process any
one of the five protections ... is refused, and no setting makes it run").

Three things are tested here: the one description of a container; the read-back check, against
a stand-in runtime that drops or adds one thing at a time; and the judgement of what the
preflight script reports. `tests/test_containers.py` runs the same against a real runtime."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from standin_runtime import ALTERATIONS, Faithful, Scripted, altered, inspect_of

from tbharness import isolate, launch
from tbharness.isolate import canary, docker
from tbharness.isolate import image as base_image
from tbharness.isolate.docker import Container, IsolationRefused, Mount

ROOT = Path(__file__).resolve().parents[1]
IMAGE, TOOL = base_image.load(ROOT)
CAPS = launch.Caps(memory_bytes=2**30, processes=256, seconds=60, threads=1)
NONCE = "0123456789abcdef"
PLANTED = ("TBH_PLANTED_TEST", "planted-value-that-must-not-arrive")


@pytest.fixture
def described(tmp_path):
    """The description of a method container over scratch folders, as `launch` makes it."""
    for name in ("inputs", "code", "environment"):
        (tmp_path / name).mkdir()
    (tmp_path / "settings.json").write_text("{}")
    return launch.container(
        IMAGE,
        ["/opt/env/bin/python", "/tbh/adapter/program.py", "--stage", "predict"],
        tmp_path / "inputs",
        tmp_path / "settings.json",
        tmp_path / "code",
        tmp_path / "environment",
        launch.make_box(tmp_path),
        CAPS,
        False,
    )


def test_the_base_image_is_pinned_by_digest():
    assert IMAGE.reference == f"ubuntu@{IMAGE.digest}"
    assert IMAGE.digest.startswith("sha256:") and len(IMAGE.digest) == 71
    assert IMAGE.release == "24.04"
    assert len(TOOL.sha256) == 64 and TOOL.url.startswith("https://")


def test_the_container_tests_run_on_the_base_images_release():
    """The workflow's tests job runs the container tests, so its runner is the release of the
    base image and of the hosts, by name: a label that moves by itself is not a pin."""
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    job = workflow.split("\n  tests:\n", 1)[1].split("\n  scoring:\n", 1)[0]
    assert re.findall(r"^    runs-on: (\S+)$", job, flags=re.M) == [f"ubuntu-{IMAGE.release}"]
    chain = workflow.split("\n  chain:\n", 1)[1]  # the other job that runs containers
    assert re.findall(r"^    runs-on: (\S+)$", chain, flags=re.M) == [f"ubuntu-{IMAGE.release}"]


def test_a_container_is_never_described_by_tag_as_root_or_without_caps(described):
    for changed in (
        {"image": "ubuntu:24.04"},
        {"user": "0:0"},
        {"user": "root"},
        {"user": "1000"},  # no group: the runtime would add the groups the image lists
        {"user": "1000:"},
        {"user": "1000:users"},
        {"user": "1000:1000:4"},
        {"network": "host"},
        {"memory_bytes": 0},
        {"processes": 0},
        {"mounts": (Mount("/a", "/x", True), Mount("/b", "/x", True))},
    ):
        with pytest.raises(ValueError):
            Container(**{**described.__dict__, **changed})
    with pytest.raises(ValueError):
        Mount("/a,b", "/x", True)
    with pytest.raises(ValueError):
        Mount("relative", "/x", True)


def test_every_container_is_created_with_the_fixed_flags(described):
    for container in (described, described.with_command(["/bin/bash", "-c", "true"])):
        arguments = docker.create_arguments(container, "c")
        joined = " ".join(arguments)
        for flags in (
            "--network none",
            "--read-only",
            "--ipc none",
            "--ulimit msgqueue=0",
            "--cap-drop ALL",
            "--security-opt no-new-privileges",
            "--pull never",
            f"--user {container.user}",
            "--pids-limit 256",
            f"--memory {2**30}",
            f"--memory-swap {2**30}",
        ):
            assert flags in joined, flags
        assert "--privileged" not in arguments and "--volume" not in arguments
        assert "-v" not in arguments and "--env-file" not in arguments
        assert "--gpus" not in arguments
    assert "--gpus all" in " ".join(
        docker.create_arguments(Container(**{**described.__dict__, "gpu": True}), "c")
    )


def test_a_method_container_has_six_mounts_and_one_writable_folder(described):
    by_target = {mount.target: mount for mount in described.mounts}
    assert sorted(t for t, m in by_target.items() if not m.read_only) == ["/dev/shm", "/tbh/box"]
    box = by_target["/tbh/box"].source
    assert by_target["/dev/shm"].source == f"{box}/shm"  # a sub-folder of the one folder
    read_only = {t for t, m in by_target.items() if m.read_only}
    fixed = {"/tbh/adapter", "/tbh/inputs", "/tbh/settings.json"}
    assert fixed < read_only and len(read_only) == 4
    (environment,) = read_only - fixed
    assert by_target[environment].source == environment  # at its own path


def test_a_method_process_is_given_a_short_list_of_variables_and_no_credential(described):
    names = [name for name, _ in described.environment]
    assert names == sorted(names)
    assert set(names) == {
        "HF_DATASETS_OFFLINE",
        "HF_HUB_OFFLINE",
        "HOME",
        "LANG",
        "MKL_NUM_THREADS",
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "PATH",
        "PYTHONDONTWRITEBYTECODE",
        "PYTHONUNBUFFERED",
        "TMPDIR",
        "TRANSFORMERS_OFFLINE",
        "WANDB_MODE",
    }
    values = dict(described.environment)
    assert values["HOME"] == "/tbh/box/home" and values["TMPDIR"] == "/tbh/box/tmp"
    for word in ("TOKEN", "SECRET", "KEY", "PASSWORD", "CREDENTIAL", "AWS", "SSH"):
        assert not any(word in name for name in names)


def test_a_container_that_is_as_asked_has_no_fault(described):
    inspected = inspect_of(docker.create_arguments(described, "c"))
    assert docker.faults(described, inspected) == []
    with_device = Container(**{**described.__dict__, "gpu": True})
    assert docker.faults(with_device, inspect_of(docker.create_arguments(with_device, "c"))) == []


@pytest.mark.parametrize("what", sorted(ALTERATIONS))
def test_a_runtime_that_drops_one_thing_is_refused_naming_the_protection(described, what):
    alteration, protection = ALTERATIONS[what]
    runtime = altered(Faithful(), alteration)
    with pytest.raises(IsolationRefused) as refusal:
        docker.created(runtime, described, PLANTED)
    assert refusal.value.protection == protection, str(refusal.value)
    assert protection in str(refusal.value)
    assert runtime.containers == {} and runtime.started == []  # removed, and never started


def test_a_device_nobody_asked_for_is_refused(described):
    inspected = inspect_of(docker.create_arguments(described, "c"))
    inspected["HostConfig"]["DeviceRequests"] = [{"Capabilities": [["gpu"]]}]
    assert [p for p, _ in docker.faults(described, inspected)] == [isolate.NOTHING_ELSE_READABLE]
    with_device = Container(**{**described.__dict__, "gpu": True})
    inspected["HostConfig"]["DeviceRequests"] = None
    assert [p for p, _ in docker.faults(with_device, inspected)] == [isolate.DEVICE]


def test_a_refusal_over_the_environment_names_variables_and_never_values(described):
    arguments = [*docker.create_arguments(described, "c")]
    arguments[1:1] = ["--env", "AWS_SECRET_ACCESS_KEY=do-not-repeat-me"]
    faults = docker.faults(described, inspect_of(arguments))
    assert faults[0][0] == isolate.CREDENTIALS
    assert "AWS_SECRET_ACCESS_KEY" in faults[0][1] and "do-not-repeat-me" not in faults[0][1]


def test_the_summary_of_a_configuration_leaves_out_values_and_the_command(described):
    summary = docker.summary(inspect_of(docker.create_arguments(described, "c")))
    assert summary["network"] == "none" and summary["read_only_root"] is True
    assert summary["capabilities_dropped"] == ["ALL"]
    assert "PATH" in summary["variables"] and not any("=" in v for v in summary["variables"])
    assert ["rw" in mount for mount in summary["mounts"]].count(True) == 2


# --- the preflight's judgement ---------------------------------------------------------------


def _output(container, absent, **changed):
    """What the script prints in a container that gives every protection."""
    lines = {check: ("ok", "fine") for check in canary.expected_checks(container, absent)}
    lines.update({check: status for check, status in changed.items() if check != "extra"})
    text = [f"{NONCE}\t{check}\t{status}\t{detail}" for check, (status, detail) in lines.items()]
    for name, value in container.environment:
        text.append(f"{NONCE}\tvariable\tinfo\t{name}={value}")
    text += [f"{NONCE}\tvariable\tinfo\tHOSTNAME=abc", f"{NONCE}\tvariable\tinfo\t_=/usr/bin/env"]
    text.append(f"{NONCE}\tidentity\tinfo\t{container.user}")
    text.append(f"{NONCE}\tmount\tinfo\t1 2 0:1 / /tbh/inputs ro,relatime - ext4 /dev/sda1 ro")
    return "\n".join([*text, *changed.get("extra", [])]) + "\n"


def _judge(container, absent, output, exit_status=0):
    return canary.judge(container, absent, PLANTED, output, exit_status, NONCE)


def test_a_preflight_that_reports_every_check_passed_has_no_fault(described):
    absent = ["/srv/elsewhere/.tbh-sentinel-x"]
    found, results, variables, mounts, identity = _judge(
        described, absent, _output(described, absent)
    )
    assert found == []
    assert mounts == [("/tbh/inputs", "ext4", "ro,relatime")]
    assert identity == described.user and "PATH" in variables
    assert set(canary.expected_checks(described, absent)) <= set(results)


FAILING = {
    "network:interfaces": isolate.NETWORK,
    "network:connect:1.1.1.1/443": isolate.NETWORK,
    "network:connect:169.254.169.254/80": isolate.NETWORK,
    "network:names": isolate.NETWORK,
    "network:sockets": isolate.NETWORK,
    "credentials:runtime-socket": isolate.CREDENTIALS,
    "read-only:/tbh/inputs": isolate.READ_ONLY_INPUTS,
    "read-only:/tbh/settings.json": isolate.READ_ONLY_INPUTS,
    "writable:/tbh/box": isolate.ONE_WRITABLE_FOLDER,
    "closed:everywhere-else": isolate.ONE_WRITABLE_FOLDER,
    "closed:devices": isolate.ONE_WRITABLE_FOLDER,
    "closed:/tmp": isolate.ONE_WRITABLE_FOLDER,
    "absent:by-name": isolate.NOTHING_ELSE_READABLE,
    "absent:/somewhere/.tbh-sentinel-x": isolate.NOTHING_ELSE_READABLE,
    "device": isolate.DEVICE,
}


@pytest.mark.parametrize("check", sorted(FAILING))
def test_a_failed_check_names_its_protection(described, check):
    absent = ["/somewhere/.tbh-sentinel-x"]
    output = _output(described, absent, **{check: ("fail", "it failed")})
    found = _judge(described, absent, output)[0]
    assert [protection for protection, _ in found] == [FAILING[check]]
    assert check in found[0][1]


def test_a_check_the_script_did_not_report_is_a_fault(described):
    """A script that was cut short, or an output that is not the script's, passes nothing."""
    output = _output(described, [])
    cut = "\n".join(line for line in output.splitlines() if "\tdone\t" not in line)
    assert [p for p, _ in _judge(described, [], cut)[0]] == [isolate.AS_ASKED]
    found = _judge(described, [], "", 0)[0]
    assert {protection for protection, _ in found} >= set(isolate.PROTECTIONS[:4])
    forged = output.replace(NONCE, "f" * 16)  # lines that do not carry this run's nonce
    assert len(_judge(described, [], forged)[0]) >= len(canary.expected_checks(described, []))
    assert [p for p, _ in _judge(described, [], output, exit_status=1)[0]] == [isolate.AS_ASKED]


def test_the_hosts_environment_reaching_the_process_is_a_fault(described):
    output = _output(described, [])
    leaked = output + f"{NONCE}\tvariable\tinfo\t{PLANTED[0]}={PLANTED[1]}\n"
    found = _judge(described, [], leaked)[0]
    assert {protection for protection, _ in found} == {isolate.CREDENTIALS}
    extra = output + f"{NONCE}\tvariable\tinfo\tGITHUB_TOKEN=x\n"
    found = _judge(described, [], extra)[0]
    assert found[0][0] == isolate.CREDENTIALS and "GITHUB_TOKEN" in found[0][1]
    changed = output.replace("HOME=/tbh/box/home", "HOME=/home/someone")
    assert _judge(described, [], changed)[0][0][0] == isolate.CREDENTIALS


def test_a_process_that_ran_as_another_user_is_a_fault(described):
    output = _output(described, []).replace(
        f"identity\tinfo\t{described.user}", "identity\tinfo\t0:0"
    )
    assert [p for p, _ in _judge(described, [], output)[0]] == [isolate.UNPRIVILEGED]


def test_a_check_that_failed_once_stays_failed(described):
    output = _output(described, [], **{"network:names": ("fail", "resolved")})
    output += f"{NONCE}\tnetwork:names\tok\tfine\n"
    assert [p for p, _ in _judge(described, [], output)[0]] == [isolate.NETWORK]


def test_the_preflight_is_refused_for_a_container_with_a_network(described):
    with_network = Container(**{**described.__dict__, "network": docker.NETWORK_BRIDGE})
    with pytest.raises(IsolationRefused) as refusal:
        canary.preflight(Faithful(), with_network, IMAGE.shell, [], 60)
    assert refusal.value.protection == isolate.NETWORK


def test_a_preflight_that_reports_nothing_refuses_and_clears_what_it_planted(described, tmp_path):
    """The stand-in runtime runs nothing, so the script reports nothing: refused. The sentinel
    files are gone afterwards, and so is the container."""
    guarded = tmp_path / "guarded"
    guarded.mkdir()
    runtime = Faithful()
    with pytest.raises(IsolationRefused):
        canary.preflight(runtime, described, IMAGE.shell, [guarded], 60)
    assert list(guarded.iterdir()) == []
    assert runtime.containers == {} and len(runtime.started) == 1


def test_a_refused_preflight_carries_what_the_process_saw(described):
    """A runtime may add to a container what its configuration does not show. The read-back
    passes; the script finds it; and the refusal holds every fault and the mount table the
    process saw, with the names of its variables and never their values."""
    added = "297 227 0:29 /daemon/socket /run/daemon/socket ro,nosuid - tmpfs tmpfs rw"

    def output(nonce):
        text = _output(
            described,
            [],
            **{"network:sockets": ("fail", "/run/daemon/socket ")},
            extra=[f"{NONCE}\tmount\tinfo\t{added}"],
        )
        return text.replace(NONCE, nonce)

    with pytest.raises(IsolationRefused) as refusal:
        canary.preflight(Scripted(output), described, IMAGE.shell, [], 60)
    assert refusal.value.protection == isolate.NETWORK
    assert refusal.value.faults == [(isolate.NETWORK, "network:sockets: /run/daemon/socket ")]
    seen = refusal.value.seen
    assert ["/run/daemon/socket", "tmpfs", "ro,nosuid"] in seen["mounts"]
    assert seen["identity"] == described.user
    assert "HOME" in seen["variables"] and not any("=" in name for name in seen["variables"])
    document = refusal.value.as_document()
    assert document["refused"] == [[isolate.NETWORK, "network:sockets: /run/daemon/socket "]]
    assert document["seen_from_inside"] is seen


def test_a_preflight_that_passes_gives_a_report_and_a_refusal_before_it_ran_saw_nothing(described):
    passing = Scripted(lambda nonce: _output(described, []).replace(NONCE, nonce))
    report = canary.preflight(passing, described, IMAGE.shell, [], 60)
    assert report.protections == isolate.PROTECTIONS and report.identity == described.user
    assert {"network:sockets", "closed:devices"} <= set(report.checks)
    with pytest.raises(IsolationRefused) as refusal:
        docker.created(altered(Faithful(), ALTERATIONS["capabilities kept"][0]), described, PLANTED)
    assert refusal.value.seen is None and refusal.value.as_document()["seen_from_inside"] is None


def test_sentinels_are_planted_exclusively_and_cleared(tmp_path):
    folders = [tmp_path / "a", tmp_path / "b"]
    for folder in folders:
        folder.mkdir()
    planted = canary.plant(folders, NONCE)
    assert [p.name for p in planted] == [f"{canary.SENTINEL_PREFIX}{NONCE}"] * 2
    assert all(p.read_text() == NONCE for p in planted)
    with pytest.raises(FileExistsError):
        canary.plant(folders, NONCE)
    canary.clear(planted)
    assert all(not p.exists() for p in planted)
    with pytest.raises(docker.RuntimeRefused, match="is not a folder"):
        canary.plant([tmp_path / "a", tmp_path / "missing"], NONCE)
    assert list((tmp_path / "a").iterdir()) == []  # nothing left behind by the failed call


def test_the_preflight_script_is_valid_shell_and_names_what_it_tries():
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("needs bash to check the script's syntax")
    checked = subprocess.run([bash, "-n", "-c", canary.SCRIPT], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr
    for tried in ("169.254.169.254/80", "/dev/tcp/", "docker.sock", "-writable", "/dev/nvidiactl"):
        assert tried in canary.SCRIPT
    # a socket is looked for by its type and again among the mount points, by asking the file
    for tried in ("-type s", "/proc/self/mountinfo", '[ -S "$point" ]', "nodev"):
        assert tried in canary.SCRIPT
    command = canary.arguments(
        described_for_arguments(), IMAGE.shell, NONCE, ["/x/.tbh-sentinel-1"]
    )
    assert command[:2] == [IMAGE.shell, "-c"] and command[4:8] == [NONCE, "no", "2", "1"]
    assert command[8:] == ["/in", "/set", "/box", "/x/.tbh-sentinel-1"]


def described_for_arguments():
    return Container(
        image=IMAGE.reference,
        command=("true",),
        mounts=(Mount("/a", "/in", True), Mount("/b", "/set", True), Mount("/c", "/box", False)),
        environment=(("PATH", "/bin"),),
        user="1000:1000",
        workdir="/box",
        network=docker.NETWORK_NONE,
        memory_bytes=2**20,
        processes=8,
        gpu=False,
    )


def test_the_metadata_probe_asks_for_a_token_with_a_complete_request():
    """A request the service would reject as malformed proves nothing about whether the
    service can be reached. The probe states a length, as the service requires of a PUT."""
    from tbharness.isolate import build

    assert "PUT /latest/api/token HTTP/1.1" in build._METADATA
    assert "Content-Length: 0" in build._METADATA
    assert "X-aws-ec2-metadata-token-ttl-seconds" in build._METADATA
    assert "169.254.169.254/80" in build._METADATA


def test_a_host_whose_metadata_service_hands_a_container_a_token_is_refused(monkeypatch):
    from tbharness.isolate import build

    for answer, refused in (
        ("HTTP/1.1 200 OK", True),
        ("HTTP/1.0 200 OK", True),
        ("HTTP/1.1 411 Length Required", False),
        ("HTTP/1.1 400 Bad Request", False),
        ("no answer", False),
        ("no connection", False),
    ):
        monkeypatch.setattr(build, "metadata_answer", lambda runtime, image, a=answer: a)
        if refused:
            with pytest.raises(build.BuildRefused, match="hop limit to one"):
                build.require_no_metadata_token(Faithful(), IMAGE)
        else:
            assert build.require_no_metadata_token(Faithful(), IMAGE) == answer
        assert build.gives_token(answer) is refused


# ---- a process that ended by a kill: what the runtime's memory flag did ----

KILLED = {"ExitCode": 137, "OOMKilled": False}
FLAGGED = {"ExitCode": 137, "OOMKilled": True}


class _Ended(docker.Docker):
    """The runtime's own `run` over a process that has ended. `states` is what the runtime
    answers each time it is asked about the container, the last of them from then on."""

    def __init__(self, states):
        self.states, self.asked = list(states), 0

    def inspect(self, identifier):
        state = self.states[min(self.asked, len(self.states) - 1)]
        self.asked += 1
        return {"State": state}


def _ended(monkeypatch, states):
    """`(the exit, the waits made, how many times the runtime was asked)`."""
    waits = []
    monkeypatch.setattr(
        docker.subprocess,
        "run",
        lambda command, **keywords: subprocess.CompletedProcess(command, 137, "out", "err"),
    )
    monkeypatch.setattr(docker.time, "sleep", waits.append)
    runtime = _Ended(states)
    return runtime.run("a-container", 60, None, None), waits, runtime.asked


def test_a_flag_that_is_there_at_the_first_look_is_said_to_be(monkeypatch):
    done, waits, asked = _ended(monkeypatch, [FLAGGED])
    assert done == docker.Exit(None, "memory", "out", "err", docker.MemoryFlag(0, True))
    assert (waits, asked) == ([], 1)
    assert done.said_of_the_memory_flag() == (
        "; the runtime's memory flag was set at the first look"
    )


@pytest.mark.parametrize(
    ("again", "times"), [(1, "once"), (3, "3 times"), (15, "15 times")], ids=str
)
def test_a_flag_that_comes_late_is_counted(monkeypatch, again, times):
    done, waits, asked = _ended(monkeypatch, [KILLED] * again + [FLAGGED])
    assert done == docker.Exit(None, "memory", "out", "err", docker.MemoryFlag(again, True))
    assert (waits, asked) == ([0.2] * again, again + 1)
    assert done.said_of_the_memory_flag() == (
        f"; the runtime's memory flag was set after asking again {times}, 0.2 s apart"
    )


def test_a_flag_that_never_comes_is_said_not_to_have_and_the_end_is_a_plain_failure(monkeypatch):
    """The number of looks and the wait are what they were: asked again 15 times, 0.2 s
    apart, and then the end is exit status 137, as before the count was kept."""
    done, waits, asked = _ended(monkeypatch, [KILLED] * 16 + [FLAGGED])
    assert done == docker.Exit(137, None, "out", "err", docker.MemoryFlag(15, False))
    assert (waits, asked) == ([0.2] * 15, 16)
    assert done.said_of_the_memory_flag() == (
        "; the runtime's memory flag was not set after asking again 15 times, 0.2 s apart"
    )


@pytest.mark.parametrize("status", [0, 1, 143])
def test_a_process_that_did_not_end_by_a_kill_has_nothing_said_of_the_flag(monkeypatch, status):
    done, waits, asked = _ended(monkeypatch, [{"ExitCode": status, "OOMKilled": False}])
    assert done == docker.Exit(status, None, "out", "err", None)
    assert (waits, asked) == ([], 1) and done.said_of_the_memory_flag() == ""


def test_a_process_the_harness_stopped_at_its_time_cap_has_nothing_said_of_the_flag(monkeypatch):
    def timed_out(command, **keywords):
        if command[1] == "start":
            raise subprocess.TimeoutExpired(command, keywords["timeout"])
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(docker.subprocess, "run", timed_out)
    done = _Ended([KILLED]).run("a-container", 60, None, None)
    assert done == docker.Exit(None, "time", None, None, None)
    assert done.said_of_the_memory_flag() == ""
