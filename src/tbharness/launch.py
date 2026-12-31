"""Launching a method process: the one way an algorithm runs.

    <environment's python> <program> --stage train|predict --entry <roster entry>
        --grain <grain> --split <split> --seed <the corpus's seed>
        --inputs DIR --settings FILE --out DIR

The grain, the split and the corpus's seed are told to the program: they are coordinates and
conditions of the result, which the harness knows, and not settings of the algorithm. The
seed is always the seed of the corpus the step reads; a method that draws random numbers
draws them from it (owner's ruling, 2026-12-04).

The process runs in a container (`isolate.docker`), described once by `container` below. The
same description is used for the preflight and for the process itself:

    /tbh/inputs            read-only   the inputs folder (`corpus.inputs`)
    /tbh/settings.json     read-only   the declared settings, and nothing else
    /tbh/adapter           read-only   the adapter's folder: its program
    <environment folder>   read-only   at its own path on the host
    /tbh/box               writable    the one folder: out/, home/, tmp/
    /dev/shm               writable    box/shm, a sub-folder of the one folder

Its variables are the short list in `variables`; none of the harness's own reaches it.

`launch` is the second of the three refusals of PRD Non-Negotiable 5. Under the marks
folder's lock it refuses a host that holds truth for the corpus; it runs the preflight, which
refuses a host that does not give all five protections; only then does it mark the host as
having run a method, release the lock, and start the process. A failed preflight sets no
mark. Afterwards the inputs must be unchanged, and the output folder must hold exactly the
files the scenario declares (`tbharness.scenarios`, `isolate.outputs`). The manifest names each
by the scored object it holds: `prediction:<object>` for a test read, `validation:<object>`
for a read of another split.

What it returns is the step's manifest: the first thing in the harness that writes one for a
process that really ran.

There is no argument of `launch`, no sub-command option and no environment variable that
skips the truth-mark check, the preflight, or any protection. A test asserts it.
"""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from . import canon, manifest, scenarios
from .corpus import inputs as corpus_inputs
from .errors import Refusal
from .host import identity
from .host import marks as host_marks
from .isolate import build, canary, outputs
from .isolate import image as base_image
from .isolate.docker import NETWORK_NONE, Container, Mount, created
from .scenarios import base as scenario_base

INPUTS = "/tbh/inputs"
SETTINGS = "/tbh/settings.json"
ADAPTER = "/tbh/adapter"
BOX = "/tbh/box"
SHARED_MEMORY = "/dev/shm"
STAGES = ("train", "predict")
_SYSTEM_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
_PREFLIGHT_SECONDS = 300
HOW_MARKED = "a method process was launched"


class LaunchRefused(Refusal):
    """A method process may not be started on this host for this corpus."""


class MethodFailed(Refusal):
    """A method process started and left no result. `reason` is the short form a "not run"
    record carries; `started` is when the process was started."""

    def __init__(self, message, reason, started):
        super().__init__(message)
        self.reason, self.started = reason, started


@dataclass(frozen=True)
class Caps:
    """The limits one process runs under. Each is a setting of the run and none has a value
    written in code."""

    memory_bytes: int
    processes: int
    seconds: int
    threads: int


def now():
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def variables(python_folder, threads):
    """Every variable a method process has. No home folder of the host, no token, no path of
    the harness: `HOME` and `TMPDIR` are inside the one writable folder, the model hubs are
    told they are offline, and thread counts are the run's own."""
    return (
        ("HF_DATASETS_OFFLINE", "1"),
        ("HF_HUB_OFFLINE", "1"),
        ("HOME", f"{BOX}/home"),
        ("LANG", "C.UTF-8"),
        ("MKL_NUM_THREADS", str(threads)),
        ("OMP_NUM_THREADS", str(threads)),
        ("OPENBLAS_NUM_THREADS", str(threads)),
        ("PATH", f"{python_folder}:{_SYSTEM_PATH}"),
        ("PYTHONDONTWRITEBYTECODE", "1"),
        ("PYTHONUNBUFFERED", "1"),
        ("TMPDIR", f"{BOX}/tmp"),
        ("TRANSFORMERS_OFFLINE", "1"),
        ("WANDB_MODE", "offline"),
    )


def make_box(work):
    """The one writable folder of a process, under the step's work folder."""
    box = Path(work) / "box"
    for name in ("out", "home", "tmp", "shm"):
        (box / name).mkdir(parents=True)
    return box


def container(image, command, inputs, settings_file, code, environment, box, caps, gpu):
    """The one description of a method container: for the process and for its preflight, for
    a launch and for `tbh host check`. Every path is resolved first, so that what the runtime
    reports back can be compared with what was asked."""
    environment = Path(environment).resolve(strict=True)
    box = Path(box).resolve(strict=True)
    mounts = (
        Mount(str(Path(inputs).resolve(strict=True)), INPUTS, True),
        Mount(str(Path(settings_file).resolve(strict=True)), SETTINGS, True),
        Mount(str(Path(code).resolve(strict=True)), ADAPTER, True),
        Mount(str(environment), str(environment), True),
        Mount(str(box), BOX, False),
        Mount(str(box / "shm"), SHARED_MEMORY, False),
    )
    return Container(
        image=image.reference,
        command=tuple(command),
        mounts=mounts,
        environment=variables(environment / build.PREFIX / "bin", caps.threads),
        user=build.user(),
        workdir=BOX,
        network=NETWORK_NONE,
        memory_bytes=caps.memory_bytes,
        processes=caps.processes,
        gpu=gpu,
    )


def command(adapter, entry, built, stage, grain, split, seed):
    """The command of a method process, in container paths only. `seed` is the seed of the
    corpus the step reads."""
    if stage not in STAGES:
        raise LaunchRefused(f"stage {stage!r} is not one of {STAGES}")
    if type(seed) is not int or seed < 0:
        raise LaunchRefused(f"seed {seed!r} is not a corpus's seed, a non-negative integer")
    return [
        str(built.python),
        f"{ADAPTER}/{adapter.program}",
        *("--stage", stage),
        *("--entry", entry.name),
        *("--grain", grain),
        *("--split", split),
        *("--seed", str(seed)),
        *("--inputs", INPUTS),
        *("--settings", SETTINGS),
        *("--out", f"{BOX}/out"),
    ]


def admit(marks, corpus_name, where, moment, preflight):
    """The check a host passes before it runs a method for a corpus, as one step under the
    marks folder's lock. Returns `(the host facts as read at the start, the preflight's
    report)`. `preflight` is the preflight of the process about to start."""
    with marks.lock():
        host = identity.facts(marks, corpus_name, where)
        if host["holds_truth"]:
            raise LaunchRefused(
                f"this host is marked as holding truth for {corpus_name}; no method process "
                "for that corpus is started on it"
            )
        report = preflight()
        marks.set(host_marks.RAN_METHOD, corpus_name, HOW_MARKED, moment)
    return host, report


def check_host(root, work, gpu, caps, marks, runtime):
    """The preflight on its own, with stand-in folders in place of an adapter's: can this host
    give a method process its protections? Returns a report, or refuses, naming what the host
    lacks. The report also says what the instance metadata service answers a container on the
    host's network, which an environment build needs to be nothing: the caller refuses the
    host on that (`build.refuse_token`) after showing the report."""
    version = runtime.version()
    image, _ = base_image.load(root)
    runtime.ensure_image(image.reference)
    work = Path(work)
    if work.exists():
        raise LaunchRefused(f"{work} already exists; the check's work folder is new")
    for name in ("inputs", "code", "environment"):
        (work / name).mkdir(parents=True)
        (work / name / "stand-in.txt").write_text("a stand-in file\n", encoding="utf-8")
    (work / "settings.json").write_bytes(canon.canonical({}))
    described = container(
        image,
        [image.shell, "-c", "true"],
        work / "inputs",
        work / "settings.json",
        work / "code",
        work / "environment",
        make_box(work),
        caps,
        gpu,
    )
    guarded = [root, build.home(), marks.root, work]
    report = canary.preflight(runtime, described, image.shell, guarded, caps.seconds)
    answer = build.metadata_answer(runtime, image)
    return {
        "host": {"id": identity.host_id(marks), "marks_folder": str(marks.root)},
        "runtime": {"name": runtime.name, "version": version},
        "image": image.reference,
        "device": "gpu" if gpu else "none",
        "metadata_service_to_a_container": answer,
        **report.as_document(),
    }


def _file(role, path):
    content_hash, size = canon.file_hash(path)
    return {"role": role, "from_step": None, "hash": content_hash, "bytes": size}


def _folder(role, listing):
    return {
        "role": role,
        "from_step": None,
        "hash": canon.hash_of(listing),
        "bytes": sum(row[2] for row in listing),
    }


def launch(
    root,
    adapter,
    entry_name,
    step,
    stage,
    grain,
    split,
    corpus,
    inputs,
    settings,
    work,
    cache,
    where,
    caps,
    marks,
    runtime,
    environments,
    also_read,
):
    """Run one method process and return its step manifest.

    `inputs` is a built inputs folder; `settings` the plan's fixed settings and the chosen
    ones; `work` a new folder of this step, which will hold the settings file, the logs and
    the box; `cache` the folder corpora are fetched to, which the process must not see;
    `where` says where the host is (`replica:<name>` or `off cloud`); `also_read` names what
    the step was given from an earlier step, as items of a manifest's `read` list: the chosen
    settings of a test read, by the content hash they were fetched under."""
    version = runtime.version()
    image, tool = base_image.load(root)
    entry = adapter.entry(entry_name)
    if adapter.fetch:
        raise LaunchRefused(
            f"adapter {adapter.name} declares files to fetch before it runs; that is not built yet"
        )
    names = scenarios.of(entry.scenario).outputs(entry.emits)  # file -> scored object
    for item in also_read:
        if sorted(item) != ["bytes", "from_step", "hash", "role"] or not item["from_step"]:
            raise LaunchRefused(f"{item!r} does not name what a step read from an earlier one")
    built = environments.built(adapter, image, tool)
    runtime.ensure_image(image.reference)

    work = Path(work)
    if work.exists():
        raise LaunchRefused(f"{work} already exists; a step's work folder is new")
    work.mkdir(parents=True)
    settings_file = work / "settings.json"
    settings_file.write_bytes(canon.canonical(adapter.settings_document(entry, settings)))
    listing = canon.folder_listing(inputs)
    described = container(
        image,
        command(adapter, entry, built, stage, grain, split, corpus.seed),
        inputs,
        settings_file,
        adapter.folder,
        built.folder,
        make_box(work),
        caps,
        adapter.needs_gpu,
    )
    guarded = [root, build.home(), marks.root, cache]

    host, report = admit(
        marks,
        corpus.name,
        where,
        now(),
        lambda: canary.preflight(runtime, described, image.shell, guarded, _PREFLIGHT_SECONDS),
    )

    started, clock = now(), time.monotonic()
    identifier, _ = created(runtime, described, ("TBH_PLANTED_LAUNCH", "none"))
    try:
        with open(work / "stdout.log", "wb") as out, open(work / "stderr.log", "wb") as err:
            done = runtime.run(identifier, caps.seconds, out, err)
    finally:
        runtime.remove(identifier)
    finished, spent = now(), time.monotonic() - clock

    box = work / "box"
    flag = done.said_of_the_memory_flag()  # a diagnostic: in the message, never in the reason
    if done.stopped_for:
        reason = f"{step} was stopped at its {done.stopped_for} cap"
        raise MethodFailed(f"not run: {reason} ({entry.name}){flag}", reason, started)
    if done.status != 0:
        tail = (work / "stderr.log").read_text(encoding="utf-8", errors="replace")[-2000:]
        reason = f"{step} ended with exit status {done.status}"
        raise MethodFailed(
            f"not run: {reason} ({entry.name}){flag}:\n{tail.strip()}", reason, started
        )
    corpus_inputs.unchanged(inputs, listing, corpus.name)
    written = outputs.walk(box / "out", tuple(names))
    for scratch in ("home", "tmp", "shm"):
        shutil.rmtree(box / scratch)

    document = {
        "format": manifest.FORMAT,
        "step": step,
        "side": "method",
        "corpus": corpus.name,
        "command": list(described.command),
        "program": {"name": f"{adapter.name}:{entry.name}", "version": str(adapter.version)},
        "environment": built.lock_hash,
        "isolation": {
            "runtime": runtime.name,
            "version": version,
            "image": image.reference,
            "checks": list(report.protections),
        },
        "host": host,
        "read": [
            _folder("inputs", listing),
            _file("settings", settings_file),
            _folder("adapter", canon.folder_listing(adapter.folder)),
            *(dict(item) for item in also_read),
        ],
        "wrote": [
            {"role": scenario_base.role(names[name], split), "hash": content_hash, "bytes": size}
            for name, content_hash, size in written
        ],
        "started": started,
        "finished": finished,
        "spend": {"amount": round(spent, 3), "unit": "seconds"},
    }
    manifest.check(document, "the step's manifest")
    (work / "manifest.json").write_bytes(canon.canonical(document))
    return document
