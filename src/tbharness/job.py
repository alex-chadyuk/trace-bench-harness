"""Carrying out one host's part of a run.

    tbh job exec --root . --description <file> --host <n> --store <location> \
        --place replica:<name> | off-cloud --work <folder> --cache <folder>

A host is given a run's description, its own number in it, and the location of the transfer
store. It carries out its steps in the order the description lists them (`describe`):

    method host   predict       fetch the method tier; build the inputs folder; launch the
                                adapter's program in its container (`launch`)
                  freeze        where nothing is chosen: write the empty chosen settings
                  write-chosen-settings   where only the cut is chosen: write the chosen
                                settings, which are empty, and read test without a wait
                  send          put what the steps wrote in the store's from-method area and
                                announce it
                  wait          for the chosen settings, which arrive by content hash
    truth host    wait          for what a method host sent on; fetch it, checking every hash
                  fetch-truth   mark the host, then fetch (`corpus.fetch`, the truth door)
                  score-validation   cut each candidate's scores at each value of the plan's
                                list and score each, in the scoring environment; write the
                                sweep table, and each score document in canonical JSON
                  freeze        apply the plan's rule; write the chosen settings and the
                                freeze; publish the chosen settings to the method host
                  score-test    cut at the frozen value, read from the freeze; score; write
                                the proposed entry. Refused before the freeze is written

What a freeze names of its choice is kept with the result (owner's ruling, 2026-12-22):
the sweep table and the validation score documents are items of the point's `frozen`
crossing, so that a truth host started again has them, and of its `result` crossing, from
which `collect` stages them for landing. The validation predictions are not kept.

Every step that is not a method process leaves a manifest too, and the manifests of one point
form the chain an entry carries. A file one step wrote and another reads is hashed again where
it is read, and refused on a mismatch, naming it (acceptance scenario 34).

A method process that is stopped at a cap, or fails, leaves no result. The point is then
recorded as "not run", with the reason, by the truth host, and its remaining steps are skipped
on both hosts. A host's report names every point of its part that is not run (`not_run`),
on the host that saw the process fail with the process's last output, and `tbh job exec`
then ends with a status of its own, so that a failure does not read as a clean end.

Where only the cut is chosen, the method host reads test before the truth host has scored
validation. If validation then cannot be scored (its prediction is not in the scorer's input
shape, or the scorer fails on it), no freeze can be written and test is never scored: the
point is recorded as not run at split `val`, with the reason; its entry states the test read
as a step; and the unscored test prediction is not kept (owner's ruling, 2026-12-17).

A run resumes from the store. A crossing that has been announced is done, whoever announced
it, so a host that is started again, or a fresh one given the same number, skips what was sent
and goes on. A wait that passes its cap ends the host cleanly: nothing is lost, and the same
line run later, on that host or on another method host, reads test once the chosen settings
are there.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from . import (
    canon,
    declare,
    describe,
    envlock,
    freeze,
    launch,
    manifest,
    scenarios,
)
from . import select as selection
from .bench import call as bench_call
from .bench import envs as bench_envs
from .bench import pins
from .corpus import Corpus
from .corpus import inputs as corpus_inputs
from .corpus.fetch import MANIFEST, Fetcher, from_dataset_host
from .errors import Refusal
from .host import identity
from .host import marks as host_marks
from .isolate import build
from .isolate import image as base_image
from .isolate.docker import Docker
from .record.formats import f1
from .scenarios import base as scenario_base
from .transfer import rendezvous
from .transfer.rendezvous import FROM_METHOD, RESULTS, TO_METHOD

HARNESS = manifest.HARNESS
NOT_RUN_FILE = "NOT-RUN.json"
UNSCORED_FILE = "VALIDATION-UNSCORED.json"  # a truth host's note: validation was not scorable
NOT_RUN_SAID_FILE = "NOT-RUN-SAID.txt"  # what the failed process last said; never sent on
NOT_RUN_STEP = "not-run"
SENDS_FILE = "sends.json"
SWEEP_TABLE_FILE = "sweep-table.json"
SCORES = "scores"  # the validation score documents, each named by its content hash
COMPLETE, WAITING = "complete", "waiting for another host"
BUILT_IN_REPOSITORY = "built-in"
GIB = 1024**3


class JobRefused(Refusal):
    """A host cannot carry out a step of its description as it stands."""


class _Unscorable(Exception):
    """A validation prediction that cannot be scored: `why`, in words an entry may hold, and
    the fault as it was raised, which is the host's to see."""

    def __init__(self, why, fault):
        super().__init__(why)
        self.why, self.fault = why, fault


class Bench:
    """The scoring environments of a benchmark version, as the job uses them. A test gives
    a stand-in with the same three methods."""

    def method_readable_files(self, root, pin, scenario, corpus_folder, work):
        return bench_call.method_readable_files(root, pin, scenario, corpus_folder, work)

    def score(self, root, pin, scenario, call, predictions, truth, arguments, out):
        return bench_call.score(root, pin, scenario, call, predictions, truth, arguments, out)

    def lock(self, environment):
        return bench_envs.lock(environment)


@dataclass(frozen=True)
class Host:
    """What one machine brings to a run: its marks, its adapter environments, its container
    runtime, its door to the dataset host, its scoring environments, and its clock. Two of
    these with two marks folders are two hosts, which is how the chain is tested."""

    root: Path  # the harness checkout
    commit: str  # the commit that checkout is at
    marks: object
    environments: object
    runtime: object
    download: object
    bench: object
    now: object  # () -> a UTC time, as manifests write it
    clock: object  # () -> seconds, for waits
    sleep: object  # (seconds) ->


def checkout_commit(root):
    """The commit of the harness checkout a host runs from. Refused for a checkout with
    uncommitted changes to tracked files: a result names the code that made it."""

    def git(*arguments):
        return subprocess.run(
            ["git", *arguments], cwd=root, check=False, capture_output=True, text=True
        )

    head = git("rev-parse", "HEAD")
    if head.returncode != 0:
        raise JobRefused(f"{root} is not a git checkout of the harness")
    if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        raise JobRefused(
            f"{root} has uncommitted changes to tracked files; a run is made from a commit"
        )
    return head.stdout.strip()


def this_host(root):
    """The machine this process runs on."""
    return Host(
        root=Path(root),
        commit=checkout_commit(root),
        marks=host_marks.of_this_host(),
        environments=build.of_this_host(),
        runtime=Docker(),
        download=from_dataset_host,
        bench=Bench(),
        now=launch.now,
        clock=time.monotonic,
        sleep=time.sleep,
    )


def core_lock():
    """The lock of the environment the harness itself runs in: what its own interpreter
    lists (`envlock`). A step of the harness's own names it."""
    found = {(d.metadata["Name"], d.version) for d in metadata.distributions()}
    return envlock.written("\n".join(f"{name}=={version}" for name, version in sorted(found)))


def _read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else canon.canonical(data))
    return path


def _file(role, path, from_step):
    content_hash, size = canon.file_hash(path)
    item = {"role": role, "hash": content_hash, "bytes": size}
    return item if from_step is False else {**item, "from_step": from_step}


def _wrote(step, role, what):
    """The one item a manifest wrote under `role`."""
    found = [item for item in step["wrote"] if item["role"] == role]
    if len(found) != 1:
        raise JobRefused(f"{what}: its manifest names {len(found)} files with role {role!r}")
    return found[0]


class _Run:
    """One host's part of one run."""

    def __init__(self, document, number, location, where, work, cache, host):
        self.document = describe.check(document)
        self.part = describe.host_of(document, number)
        self.number, self.side = number, self.part["side"]
        self.run = describe.run_id(document)
        self.host, self.where, self.cache = host, identity.place(where), Path(cache)
        self.base = Path(work) / self.run
        self.base.mkdir(parents=True, exist_ok=True)
        self.store = rendezvous.open_store(location, self.side, self.base / "transfer")
        self.points = document["points"]
        self.pin = pins.pin(host.root, document["benchmark"]["version"])
        stated = document["benchmark"]
        if (self.pin.commit, self.pin.dataset, self.pin.dataset_revision) != (
            stated["commit"],
            stated["dataset"],
            stated["dataset_revision"],
        ):
            raise JobRefused(
                "this checkout pins another benchmark commit or dataset than the description "
                "was written for"
            )
        self.scenario = scenarios.of(document["scenario"])
        self.fetcher = Fetcher(self.cache, host.download)
        self._locks = {}

    # --- names and places -------------------------------------------------------------------

    def key(self, relative):
        return f"{self.run}/{relative}"

    def folder(self, point, name):
        return self.base / point / name

    def command(self):
        """What a step of the harness's own records as its command: the line this host was
        started with, less the two folders and the store's location, which are the host's."""
        return [
            *("tbh", "job", "exec"),
            *("--description", self.run),
            *("--host", str(self.number)),
        ]

    def lock(self, text):
        """Keep a lock's text for sending on; return `(its content hash, its file)`."""
        written = envlock.written(text)
        name = canon.content_hash(written.encode("utf-8"))
        if name not in self._locks:
            path = self.base / "locks" / f"{name.removeprefix(canon.PREFIX)[:16]}.txt"
            self._locks[name] = _write(path, written.encode("utf-8"))
        return name, self._locks[name]

    def announced(self, area, relative):
        return self.store.pointer(area, self.key(relative))

    def adapter(self, point):
        stated = self.points[point]["adapter"]
        adapter = declare.find(self.host.root, stated["name"])
        if adapter.version != stated["version"]:
            raise JobRefused(
                f"{point}: the description names version {stated['version']} of adapter "
                f"{adapter.name}, and this checkout holds version {adapter.version}"
            )
        return adapter

    def harness_manifest(self, kind, name, corpus, environment, read, wrote, started, clock):
        """The manifest of a step that is the harness's own: no method process, no isolation."""
        document = {
            "format": manifest.FORMAT,
            "step": name,
            "side": self.side,
            "corpus": corpus,
            "command": self.command(),
            "program": {"name": f"{HARNESS}{kind}", "version": self.host.commit},
            "environment": environment,
            "isolation": None,
            "host": identity.facts(self.host.marks, corpus, self.where),
            "read": read,
            "wrote": wrote,
            "started": started,
            "finished": self.host.now(),
            "spend": {"amount": round(self.host.clock() - clock, 3), "unit": "seconds"},
        }
        return manifest.check(document, f"the manifest of {name}")

    # --- "not run" --------------------------------------------------------------------------

    def not_run(self, point):
        """Why a point is not run, as `{step, reason, started}`, or None. A method host knows
        from the file it left; a fresh one from what was sent on."""
        marker = self.base / point / NOT_RUN_FILE
        if marker.is_file():
            return _read_json(marker)
        if self.side != describe.METHOD:
            return None
        for crossing in (describe.VALIDATION, describe.TEST):
            for item in self.announced(FROM_METHOD, f"{point}/{crossing}") or []:
                if item["what"] == NOT_RUN_STEP:
                    kept = self.store.fetch(FROM_METHOD, item, marker)
                    return _read_json(kept)
        return None

    # --- a method host's steps --------------------------------------------------------------

    def _crossing_of(self, step):
        """The key under which a method step's outputs are sent on."""
        for other in self.part["steps"]:
            if (
                other["kind"] == describe.SEND
                and other["point"] == step["point"]
                and step["name"] in other["of"]
            ):
                return other["key"]
        raise JobRefused(f"{step['step']}: the description sends its outputs nowhere")

    def _settled(self, step):
        """Why a method step has nothing left to do, or None."""
        if self.not_run(step["point"]):
            return "skipped: the point is recorded as not run"
        if self.announced(FROM_METHOD, self._crossing_of(step)) is not None:
            return "skipped: its outputs were sent on before"
        return None

    def _fresh(self, folder):
        """A step's folder, empty: what an interrupted attempt left is set aside."""
        if folder.exists():
            aside = 0
            while folder.with_name(f"{folder.name}.interrupted-{aside}").exists():
                aside += 1
            folder.rename(folder.with_name(f"{folder.name}.interrupted-{aside}"))
        folder.mkdir(parents=True)
        return folder

    def _chosen(self, name, point):
        """The chosen settings a test read is given: `(values, the manifest's read item)`.
        Checked again here, whoever wrote them: for this point, and every value on the plan's
        list."""
        # who wrote them: the method host's freeze where nothing is chosen, its own step
        # where only the cut is, and else the truth host's freeze
        wrote, folder = describe.FREEZE_STEP, "given"
        if point["route"] == "B":
            folder = describe.FREEZE_STEP
        elif point["freeze_before"] == describe.BEFORE_TEST_SCORING:
            wrote = folder = describe.CHOSEN_STEP
        source = self.folder(name, folder) / "chosen-settings.json"
        if not source.is_file():
            raise JobRefused(f"{name}: the test read has not been given its chosen settings")
        expected = freeze.chosen_settings(
            point["coordinates"],
            point["conditions_digest"],
            self.document["plan"]["hash"],
            point["adapter"],
            {},
        )
        chosen = freeze.check_chosen(_read_json(source), expected, point["sweep"])
        if point["require_committed_freeze"]:
            freeze.require_committed(self.host.root, _read_json(source))
        return chosen, _file(f1.CHOSEN_SETTINGS_ROLE, source, wrote)

    def predict(self, step):
        settled = self._settled(step)
        if settled:
            return settled
        name, point = step["point"], self.points[step["point"]]
        folder = self.folder(name, step["name"])
        if (folder / SENDS_FILE).is_file():
            return "done before"
        adapter = self.adapter(name)
        entry = adapter.entry(point["coordinates"]["entry"])
        grain = point["conditions"]["grain"]
        corpus = Corpus.parse(point["corpus"])
        if step["split"] == "test":
            chosen, given = self._chosen(name, point)
            settings, also_read = {**point["fixed"], **chosen}, [given]
        else:
            swept = next(c["settings"] for c in point["candidates"] if c["step"] == step["name"])
            settings, also_read = {**point["fixed"], **swept}, []

        # Asked here before anything is fetched or built for the step. The launch asks
        # again, under the marks folder's lock, and that is the check that counts.
        if self.host.marks.holds_truth(corpus.name):
            raise launch.LaunchRefused(
                f"this host is marked as holding truth for {corpus.name}; no method process "
                "for that corpus is started on it"
            )
        image, tool = base_image.load(self.host.root)
        built = self.host.environments.built(adapter, image, tool)
        # The description states the command with the environment at its fixed place. What
        # this host would run must be that command: the same environment, by its key.
        expected = launch.command(
            adapter, entry, built, "predict", grain, step["split"], corpus.seed
        )
        here = Path(expected[0]).relative_to(self.host.environments.root)
        if [str(build.fixed_root() / here), *expected[1:]] != step["command"]:
            raise JobRefused(
                f"{step['step']}: on this host the command would be {expected}, and the "
                f"description states {step['command']}; the adapter's recipe or the base image "
                "is not the one the run was described with"
            )
        folder = self._fresh(folder)
        reads = adapter.reads(entry, adapter.settings_document(entry, settings), grain)
        version = self.pin.version
        corpus_folder, files = self.fetcher.fetch_method(
            corpus, self.pin.dataset_revision, version, reads
        )
        if entry.prior:
            self.fetcher.fetch_prior(corpus, self.pin.dataset_revision, version)
        readable = self.host.bench.method_readable_files(
            self.host.root, self.pin, self.scenario.NAME, corpus_folder, folder / "readable"
        )
        corpus_inputs.build(
            corpus_folder, files, readable, entry.prior, folder / "inputs", corpus.name
        )
        caps = step["caps"]
        try:
            launch.launch(
                self.host.root,
                adapter,
                entry.name,
                step["name"],
                "predict",
                grain,
                step["split"],
                corpus,
                folder / "inputs",
                settings,
                folder / "launch",
                self.cache,
                self.where,
                launch.Caps(
                    int(caps["memory_gib"] * GIB),
                    caps["processes"],
                    caps["seconds"],
                    caps["threads"],
                ),
                self.host.marks,
                self.host.runtime,
                self.host.environments,
                also_read,
            )
        except launch.MethodFailed as failure:
            _write(
                self.base / name / NOT_RUN_FILE,
                {"step": step["name"], "reason": failure.reason, "started": failure.started},
            )
            # the process's last output stays on this host, for its report; only the
            # reason, in fixed words, is sent on and reaches an entry
            _write(self.base / name / NOT_RUN_SAID_FILE, str(failure).encode("utf-8"))
            return f"not run: {failure.reason}"
        _, lock = self.lock(built.lock)
        sends = [("manifest", "manifest.json", folder / "launch" / "manifest.json")]
        sends += [
            ("prediction", file_name, folder / "launch" / "box" / "out" / file_name)
            for file_name in sorted(self.scenario.outputs(entry.emits))
        ]
        sends.append(("lock", "lock.txt", lock))
        _write(
            folder / SENDS_FILE, [[what, file_name, str(path)] for what, file_name, path in sends]
        )
        return "done"

    def freeze_without_a_choice(self, step):
        """Route B, on the method host: nothing is chosen, so the freeze needs no truth and
        is written by the run that reads test."""
        settled = self._settled(step)
        if settled:
            return settled
        name, point = step["point"], self.points[step["point"]]
        folder = self.folder(name, step["name"])
        if (folder / SENDS_FILE).is_file():
            return "done before"
        folder = self._fresh(folder)
        started, clock = self.host.now(), self.host.clock()
        chosen = freeze.chosen_settings(
            point["coordinates"],
            point["conditions_digest"],
            self.document["plan"]["hash"],
            point["adapter"],
            {},
        )
        frozen = freeze.freeze(
            chosen,
            None,
            freeze.nothing_chosen_on(),
            self.host.commit,
            self.pin.commit,
            self.document["plan"]["hash"],
            self.host.now(),
        )
        settings_file = _write(folder / "chosen-settings.json", chosen)
        freeze_file = _write(folder / "freeze.json", frozen)
        environment, lock = self.lock(core_lock())
        document = self.harness_manifest(
            describe.FREEZE,
            step["name"],
            point["corpus"],
            environment,
            [],
            [
                _file(f1.CHOSEN_SETTINGS_ROLE, settings_file, False),
                _file("freeze", freeze_file, False),
            ],
            started,
            clock,
        )
        sends = [
            ("manifest", "manifest.json", _write(folder / "manifest.json", document)),
            ("chosen-settings", "chosen-settings.json", settings_file),
            ("freeze", "freeze.json", freeze_file),
            ("lock", "lock.txt", lock),
        ]
        _write(
            folder / SENDS_FILE, [[what, file_name, str(path)] for what, file_name, path in sends]
        )
        return "done"

    def write_chosen_settings(self, step):
        """Where only the cut is chosen, on the method host: the chosen settings are empty
        and follow from the plan alone, so the host writes them itself and reads test
        without waiting. The truth host's freeze names the same settings by their hash."""
        settled = self._settled(step)
        if settled:
            return settled
        name, point = step["point"], self.points[step["point"]]
        folder = self.folder(name, step["name"])
        if (folder / SENDS_FILE).is_file():
            return "done before"
        if point["sweep"] or point["require_committed_freeze"]:
            raise JobRefused(
                f"{step['step']}: the point sweeps a setting or its plan requires committed "
                "freezes; its chosen settings come from the truth host"
            )
        folder = self._fresh(folder)
        started, clock = self.host.now(), self.host.clock()
        chosen = freeze.chosen_settings(
            point["coordinates"],
            point["conditions_digest"],
            self.document["plan"]["hash"],
            point["adapter"],
            {},
        )
        settings_file = _write(folder / "chosen-settings.json", chosen)
        environment, lock = self.lock(core_lock())
        document = self.harness_manifest(
            describe.WRITE_CHOSEN,
            step["name"],
            point["corpus"],
            environment,
            [],
            [_file(f1.CHOSEN_SETTINGS_ROLE, settings_file, False)],
            started,
            clock,
        )
        sends = [
            ("manifest", "manifest.json", _write(folder / "manifest.json", document)),
            ("chosen-settings", "chosen-settings.json", settings_file),
            ("lock", "lock.txt", lock),
        ]
        _write(
            folder / SENDS_FILE, [[what, file_name, str(path)] for what, file_name, path in sends]
        )
        return "done"

    def send(self, step):
        """Put what this point's steps wrote in the from-method area, and announce it. The
        pointer is written last, so a crossing is whole or it is not there."""
        if self.announced(FROM_METHOD, step["key"]) is not None:
            return "sent before"
        name, items = step["point"], []
        failed = self.not_run(name)
        if failed and failed["step"] not in step["of"]:
            # the step that left no result belongs to an earlier crossing, which told of it
            return "skipped: the point is recorded as not run"
        if failed:
            marker = self.base / name / NOT_RUN_FILE
            self.store.put(FROM_METHOD, marker)
            items.append(rendezvous.item(NOT_RUN_STEP, NOT_RUN_FILE, marker))
        for covered in step["of"]:
            sends = self.folder(name, covered) / SENDS_FILE
            if not sends.is_file():
                if failed:
                    continue
                raise JobRefused(f"{step['step']}: step {covered} has not run on this host")
            for what, file_name, path in _read_json(sends):
                self.store.put(FROM_METHOD, path)
                items.append(rendezvous.item(what, f"{covered}/{file_name}", path))
        self.store.announce(FROM_METHOD, self.key(step["key"]), items)
        return "sent"

    def wait_for_chosen_settings(self, step):
        name = step["point"]
        if self.not_run(name):
            return "skipped: the point is recorded as not run"
        if self.announced(FROM_METHOD, f"{name}/{describe.TEST}") is not None:
            return "skipped: test was read before"
        items = self.store.wait(
            TO_METHOD,
            self.key(step["key"]),
            step["longest_minutes"] * 60,
            step["poll_seconds"],
            self.host.clock,
            self.host.sleep,
        )
        chosen = [item for item in items if item["what"] == "chosen-settings"]
        if len(chosen) != 1 or len(items) != 1:
            raise JobRefused(
                f"{step['step']}: the crossing holds {[item['what'] for item in items]}; "
                "chosen settings and nothing else cross to a method host here"
            )
        self.store.fetch(TO_METHOD, chosen[0], self.folder(name, "given") / "chosen-settings.json")
        return f"given chosen settings {chosen[0]['hash']}"

    # --- a truth host's steps ---------------------------------------------------------------

    def _result_is_in(self, point):
        return self.announced(RESULTS, f"{point}/{describe.RESULT}") is not None

    def wait_for_a_method_host(self, step):
        name = step["point"]
        crossing = step["key"].rsplit("/", 1)[-1]
        if self._result_is_in(name):
            return "skipped: the point's result is in"
        if crossing == describe.VALIDATION and self.announced(RESULTS, f"{name}/{describe.FROZEN}"):
            return "skipped: the point is frozen"
        items = self.store.wait(
            FROM_METHOD,
            self.key(step["key"]),
            step["longest_minutes"] * 60,
            step["poll_seconds"],
            self.host.clock,
            self.host.sleep,
        )
        self._receive(name, crossing, items)
        return f"received {len(items)} files"

    def _receive(self, point, crossing, items):
        folder = self.folder(point, "received") / crossing
        if folder.exists():
            shutil.rmtree(folder)
        for item in items:
            self.store.fetch(FROM_METHOD, item, folder / item["name"])
        _write(folder / "crossing.json", items)
        return folder

    def _received(self, point, crossing):
        """What a method host sent on for a point: `(the folder it was fetched to, the
        pointer's items)`. A truth host that was started after the crossing fetches it here."""
        folder = self.folder(point, "received") / crossing
        if not (folder / "crossing.json").is_file():
            items = self.announced(FROM_METHOD, f"{point}/{crossing}")
            if items is None:
                raise JobRefused(f"{point}: nothing has been sent on for its {crossing} crossing")
            self._receive(point, crossing, items)
        return folder, _read_json(folder / "crossing.json")

    def _received_not_run(self, point, crossing):
        folder, items = self._received(point, crossing)
        if any(item["what"] == NOT_RUN_STEP for item in items):
            return _read_json(folder / NOT_RUN_FILE)
        return None

    def _received_step(self, point, crossing, name):
        """A method step's manifest as received, checked: it is a manifest, of this corpus,
        and the lock it names came with it."""
        folder, _ = self._received(point, crossing)
        document = manifest.check(
            _read_json(folder / name / "manifest.json"), f"the manifest of {point}/{name}"
        )
        if document["corpus"] != self.points[point]["corpus"] or document["step"] != name:
            raise JobRefused(f"{point}/{name}: the manifest received is another step's")
        lock = folder / name / "lock.txt"
        if canon.file_hash(lock)[0] != document["environment"]:
            raise JobRefused(
                f"{point}/{name}: the environment lock received is not the one its manifest names"
            )
        self._locks[document["environment"]] = lock
        return document, folder / name

    def _written_file(self, document, folder, role, file_name):
        """A file a received step wrote, read through its manifest's hash."""
        item = _wrote(document, role, document["step"])
        canon.read_verified(folder / file_name, item["hash"])
        return folder / file_name, item

    def fetch_truth(self, step):
        corpus = Corpus.parse(step["corpus"])
        pending = [
            name
            for name, point in self.points.items()
            if point["corpus"] == corpus.name and not self._result_is_in(name)
        ]
        if not pending:
            return "skipped: every result on this corpus is in"
        self.fetcher.fetch_truth(
            corpus, self.pin.dataset_revision, self.pin.version, self.host.marks, self.host.now()
        )
        return "fetched"

    def _truth(self, point):
        corpus = Corpus.parse(self.points[point]["corpus"])
        folder = self.fetcher.folder(corpus)
        if not self.host.marks.holds_truth(corpus.name) or not (folder / MANIFEST).is_file():
            raise JobRefused(f"{point}: truth for {corpus.name} has not been fetched to this host")
        return folder

    def _score(self, point, scored_object, predictions, work):
        """One scoring call, in the scoring environment: the benchmark's own output, with
        what ran."""
        file_name = self.scenario.file_of(scored_object)
        call, arguments = self.scenario.call(
            scored_object, file_name, self.points[point]["conditions"]["grain"]
        )
        return self.host.bench.score(
            self.host.root,
            self.pin,
            self.scenario.NAME,
            call,
            predictions,
            self._truth(point),
            _write(Path(work) / f"{scored_object}.args.json", arguments),
            Path(work) / f"{scored_object}.score.json",
        )

    def _publish_not_run(
        self, name, split, failed, earlier, frozen, test_read_started, received=()
    ):
        """Record a point that was left without a result: by a method process, or by a
        validation that could not be scored. The entry holds no score and no prediction;
        its last step is this host's note of why. `test_read_started` is the start of the
        point's test read, where one was made or tried, and None otherwise. `received`
        names the files of earlier steps that this host was sent and did not score."""
        point = self.points[name]
        started, clock = self.host.now(), self.host.clock()
        reason = failed["reason"]
        environment, _ = self.lock(core_lock())
        read = list(received)
        if frozen is not None:
            kept = _wrote(earlier[-1], "freeze", "the freeze")
            read.append({**kept, "from_step": earlier[-1]["step"]})
        note = self.harness_manifest(
            NOT_RUN_STEP, NOT_RUN_STEP, point["corpus"], environment, read, [], started, clock
        )
        objects = self.scenario.objects(point["emits"])
        entry = self._entry(
            name,
            split,
            frozen,
            test_read_started,
            [*earlier, note],
            {scored: {"held": False, "reason": f"not run: {reason}"} for scored in objects},
            {scored: {"not_run": reason} for scored in objects},
        )
        self._publish_result(name, entry, [])
        return f"recorded as not run: {reason}"

    def score_validation(self, step):
        name, point = step["point"], self.points[step["point"]]
        if self._result_is_in(name):
            return "skipped: the point's result is in"
        if self.announced(RESULTS, f"{name}/{describe.FROZEN}") is not None:
            return "skipped: the point is frozen"
        failed = self._received_not_run(name, describe.VALIDATION)
        if failed:
            return self._publish_not_run(name, "val", failed, [], None, None)
        if not self._freeze_precedes_the_test_read(point):
            # the method host reads test without waiting for this host: a validation that
            # cannot be scored is then no refusal of the run, but a point that is not run
            if self._unscored(name) is not None:
                return "skipped: validation could not be scored"
            try:
                return self._score_validation(step)
            except _Unscorable as found:
                _write(
                    self.base / name / UNSCORED_FILE,
                    {
                        "step": step["name"],
                        "reason": f"validation could not be scored: {found.why}",
                        "started": self.host.now(),
                        "fault": str(found.fault),
                    },
                )
                return f"validation could not be scored: {found.why}"
        return self._score_validation(step)

    @staticmethod
    def _freeze_precedes_the_test_read(point):
        return point["freeze_before"] == describe.BEFORE_TEST_READ

    def _unscored(self, point):
        """This host's note that a point's validation could not be scored, or None."""
        marker = self.base / point / UNSCORED_FILE
        return _read_json(marker) if marker.is_file() else None

    def _scorable(self, point, why, call):
        """What `call` returns. A prediction the scenario refuses as no input of the scorer,
        or one the scoring program fails on, stops the host where the freeze precedes the
        test read, as any refusal does; where the test read was made already it is a
        validation that cannot be scored."""
        try:
            return call()
        except (scenarios.ScenarioRefused, bench_call.ScoringFailed) as fault:
            if self._freeze_precedes_the_test_read(point):
                raise
            raise _Unscorable(why, fault) from fault

    @staticmethod
    def _score_file(folder, content_hash):
        """Where a validation score document sits in a folder, by its content hash."""
        return folder / SCORES / f"{content_hash.removeprefix(canon.PREFIX)}.json"

    def _chosen_on(self, folder, chosen_on):
        """What a freeze names of its choice, as files of `folder` checked against the
        hashes it names them by: `[(what, name in a crossing, path), ...]`, the sweep table
        and each validation score document. The validation predictions are not kept."""
        if chosen_on["sweep_table"] is None:
            return []
        table = folder / SWEEP_TABLE_FILE
        canon.read_verified(table, chosen_on["sweep_table"])
        found = [("sweep-table", SWEEP_TABLE_FILE, table)]
        for score in chosen_on["scores"]:
            path = self._score_file(folder, score)
            canon.read_verified(path, score)
            found.append(("validation-score", f"{SCORES}/{path.name}", path))
        return found

    def _score_validation(self, step):
        name, point = step["point"], self.points[step["point"]]
        folder = self._fresh(self.folder(name, step["name"]))
        started, clock = self.host.now(), self.host.clock()
        select, emits = point["select"], point["emits"]
        derived = self.scenario.derived(emits)
        values = point["cut"]["values"] if point["cut"] else [None]
        written = next(iter(self.scenario.outputs(emits).items()))  # (file, scored object)
        rows, read = [], []
        for index, candidate in enumerate(point["candidates"]):
            document, received = self._received_step(name, describe.VALIDATION, candidate["step"])
            role = scenario_base.role(written[1], "val")
            source, item = self._written_file(document, received, role, written[0])
            read.append({**item, "from_step": candidate["step"]})
            prediction = self._scorable(
                point,
                "its prediction is not in the scorer's input shape",
                lambda source=source, candidate=candidate: self.scenario.check(
                    _read_json(source), f"{name}/{candidate['step']}"
                ),
            )
            scored_once = None
            for cut_index, value in enumerate(values):
                work = folder / f"candidate-{index}" / f"cut-{cut_index}"
                (work / "predictions").mkdir(parents=True)
                shutil.copyfile(source, work / "predictions" / written[0])
                for cut_object in derived:
                    _write(
                        work / "predictions" / self.scenario.file_of(cut_object),
                        self.scenario.cut(prediction, value),
                    )
                if select["object"] in derived or scored_once is None:
                    scored_once = self._scorable(
                        point,
                        "the scoring program failed on its prediction",
                        lambda work=work: self._score(
                            name, select["object"], work / "predictions", work
                        ),
                    )
                scored_file = work / "predictions" / self.scenario.file_of(select["object"])
                # the score document, in canonical JSON, so that the file's hash is the
                # hash the sweep table and the freeze name it by
                kept = _write(self._score_file(folder, canon.hash_of(scored_once)), scored_once)
                rows.append(
                    {
                        "settings": candidate["settings"],
                        "cut": value,
                        "value": self.scenario.metric(scored_once["output"], select["metric"]),
                        "prediction": canon.file_hash(scored_file)[0],
                        "validation": item["hash"],
                        "score": canon.file_hash(kept)[0],
                    }
                )
        table = {
            "point": name,
            "object": select["object"],
            "metric": select["metric"],
            "rows": rows,
        }
        table_file = _write(folder / SWEEP_TABLE_FILE, table)
        environment, lock = self.lock(self.host.bench.lock(self.pin.scored_in(self.scenario.NAME)))
        shutil.copyfile(lock, folder / "lock.txt")
        _write(
            folder / "manifest.json",
            self.harness_manifest(
                describe.SCORE_VALIDATION,
                step["name"],
                point["corpus"],
                environment,
                read,
                [_file("sweep-table", table_file, False)],
                started,
                clock,
            ),
        )
        return f"scored {len(rows)} candidates"

    def freeze_the_choice(self, step):
        """Route A, on the truth host: apply the plan's rule, write both parts of the freeze,
        keep them in the results area, and only then publish the chosen settings."""
        name, point = step["point"], self.points[step["point"]]
        if self._result_is_in(name):
            return "skipped: the point's result is in"
        if self.announced(RESULTS, f"{name}/{describe.FROZEN}") is None:
            scored = self.folder(name, describe.VAL_SCORE)
            if self._unscored(name) is not None:
                return "skipped: validation could not be scored, and no freeze can be written"
            if not (scored / "manifest.json").is_file():
                if self._received_not_run(name, describe.VALIDATION):
                    return "skipped: the point is recorded as not run"
                raise JobRefused(f"{name}: validation has not been scored on this host")
            folder = self._fresh(self.folder(name, step["name"]))
            started, clock = self.host.now(), self.host.clock()
            table_file = scored / SWEEP_TABLE_FILE
            table = _read_json(table_file)
            listed = dict(point["sweep"])
            if point["cut"]:
                listed[selection.CUT] = point["cut"]["values"]
            select = point["select"]
            best = selection.choose(select["rule"], table["rows"], select["ties"], listed)
            plan_hash = self.document["plan"]["hash"]
            chosen = freeze.chosen_settings(
                point["coordinates"],
                point["conditions_digest"],
                plan_hash,
                point["adapter"],
                best["settings"],
            )
            freeze.check_chosen(chosen, {**chosen, "chosen": {}}, point["sweep"])
            cut = {"rule": point["cut"]["rule"], "value": best["cut"]} if point["cut"] else None
            frozen = freeze.freeze(
                chosen,
                cut,
                {
                    "sweep_table": canon.file_hash(table_file)[0],
                    "predictions": sorted({row["validation"] for row in table["rows"]}),
                    "scores": sorted({row["score"] for row in table["rows"]}),
                },
                self.host.commit,
                self.pin.commit,
                plan_hash,
                self.host.now(),
            )
            settings_file = _write(folder / "chosen-settings.json", chosen)
            freeze_file = _write(folder / "freeze.json", frozen)
            environment, lock = self.lock(core_lock())
            manifest_file = _write(
                folder / "manifest.json",
                self.harness_manifest(
                    describe.FREEZE,
                    step["name"],
                    point["corpus"],
                    environment,
                    [{**_file("sweep-table", table_file, False), "from_step": describe.VAL_SCORE}],
                    [
                        _file(f1.CHOSEN_SETTINGS_ROLE, settings_file, False),
                        _file("freeze", freeze_file, False),
                    ],
                    started,
                    clock,
                ),
            )
            crossing = [
                ("freeze", "freeze.json", freeze_file),
                ("chosen-settings", "chosen-settings.json", settings_file),
                # the sweep table and the validation score documents it names
                *self._chosen_on(scored, frozen["chosen_on"]),
                ("manifest", f"{describe.VAL_SCORE}/manifest.json", scored / "manifest.json"),
                ("lock", f"{describe.VAL_SCORE}/lock.txt", scored / "lock.txt"),
                ("manifest", f"{describe.FREEZE_STEP}/manifest.json", manifest_file),
                ("lock", f"{describe.FREEZE_STEP}/lock.txt", lock),
            ]
            items = []
            for what, file_name, path in crossing:
                self.store.put(RESULTS, path)
                items.append(rendezvous.item(what, file_name, path))
            self.store.announce(RESULTS, self.key(f"{name}/{describe.FROZEN}"), items)
        if step["publishes"] is None:
            # only the cut was chosen: the method host wrote the same chosen settings itself,
            # and nothing crosses to it
            return "frozen"
        # The chosen settings cross last, and from the results area's copy, so that a host
        # started again after the freeze was kept publishes exactly what was kept.
        kept = self._frozen(name)
        self.store.put(TO_METHOD, kept / "chosen-settings.json")
        self.store.announce(
            TO_METHOD,
            self.key(step["publishes"]),
            [
                rendezvous.item(
                    "chosen-settings", "chosen-settings.json", kept / "chosen-settings.json"
                )
            ],
        )
        return "frozen, and the chosen settings published"

    def _frozen(self, point):
        """The freeze of a route-A point, fetched from the results area by content hash: the
        folder that holds it, with the manifests of the two steps that made it."""
        items = self.announced(RESULTS, f"{point}/{describe.FROZEN}")
        if items is None:
            raise JobRefused(f"{point}: no freeze has been written for it")
        folder = self.folder(point, "frozen")
        if folder.exists():
            shutil.rmtree(folder)
        for item in items:
            kept = self.store.fetch(RESULTS, item, folder / item["name"])
            if item["what"] == "lock":
                self._locks[item["hash"]] = kept
        return folder

    def _entry(self, name, split, frozen, test_read_started, steps, predictions, scores):
        point = self.points[name]
        adapter = self.adapter(name)
        algorithm = (
            {"repository": BUILT_IN_REPOSITORY, "commit": self.host.commit}
            if adapter.repository is None
            else {"repository": adapter.repository, "commit": adapter.commit}
        )
        return {
            "format": f1.FORMAT,
            "coordinates": {**point["coordinates"], "split": split},
            "conditions": point["conditions"],
            "conditions_digest": point["conditions_digest"],
            "versions": {
                "harness_commit": self.host.commit,
                "adapter_version": adapter.version,
                "algorithm": algorithm,
                "benchmark_version": self.pin.version,
                "scorer_commit": self.pin.commit,
                "dataset_revision": self.pin.dataset_revision,
                "corpus_manifest_hash": canon.file_hash(self._truth(name) / MANIFEST)[0],
            },
            "plan": dict(self.document["plan"]),
            "freeze": frozen,
            "test_read_started": test_read_started,
            "budget": {
                "planned": point["budget"],
                "actual": {
                    "amount": round(sum(step["spend"]["amount"] for step in steps), 3),
                    "unit": "seconds",
                },
            },
            "compute": {"device": point["device"], "caps": point["caps"]},
            "steps": steps,
            "predictions": predictions,
            "scores": scores,
            "supersedes": point["supersedes"][split],
        }

    def _publish_result(self, name, entry, prediction_files):
        """Check a proposed entry as landing will, then keep it in the results area with its
        prediction files, the lock of every environment its steps name, and what its freeze
        names of its choice: the sweep table and the validation score documents, from the
        point's `frozen` crossing as this host fetched it."""
        staged = json.loads(canon.canonical(entry))
        for prediction in staged["predictions"].values():
            if "hash" in prediction:
                prediction["receipt"] = {"checked": self.host.now()}
        f1.check(staged, f"the entry of {name}")
        folder = self.folder(name, describe.RESULT)
        items = [rendezvous.item("entry", "entry.json", _write(folder / "entry.json", entry))]
        items += [rendezvous.item("prediction", path.name, path) for path in prediction_files]
        locks = []
        for environment in sorted({step["environment"] for step in entry["steps"]}):
            if environment not in self._locks:
                raise JobRefused(f"{name}: no lock was received for environment {environment}")
            locks.append(self._locks[environment])
            items.append(rendezvous.item("lock", "lock.txt", self._locks[environment]))
        chosen_on = []
        if entry["freeze"] is not None:
            chosen_on = self._chosen_on(self.folder(name, "frozen"), entry["freeze"]["chosen_on"])
        items += [rendezvous.item(what, file_name, path) for what, file_name, path in chosen_on]
        kept = [path for _, _, path in chosen_on]
        for path in [folder / "entry.json", *prediction_files, *locks, *kept]:
            self.store.put(RESULTS, path)
        self.store.announce(RESULTS, self.key(f"{name}/{describe.RESULT}"), items)

    def _earlier_steps(self, name, test_read_ran):
        """The manifests of everything before the test read, in order, with the freeze:
        `(steps, the freeze, the freeze's file)`. Where only the cut is chosen the method
        host wrote the chosen settings in a step of its own, which is a step of the result
        only if the test read that names them ran."""
        point = self.points[name]
        if point["route"] == "B":
            document, folder = self._received_step(name, describe.TEST, describe.FREEZE_STEP)
            freeze_file, _ = self._written_file(document, folder, "freeze", "freeze.json")
            self._written_file(document, folder, f1.CHOSEN_SETTINGS_ROLE, "chosen-settings.json")
            return [document], _read_json(freeze_file), freeze_file
        steps = [
            self._received_step(name, describe.VALIDATION, candidate["step"])[0]
            for candidate in point["candidates"]
        ]
        if test_read_ran and not self._freeze_precedes_the_test_read(point):
            # the method host's own step, which wrote the chosen settings its test read names
            steps.append(self._received_step(name, describe.TEST, describe.CHOSEN_STEP)[0])
        kept = self._frozen(name)
        for step_name in (describe.VAL_SCORE, describe.FREEZE_STEP):
            steps.append(
                manifest.check(
                    _read_json(kept / step_name / "manifest.json"), f"{name}/{step_name}"
                )
            )
        freeze_file = kept / "freeze.json"
        canon.read_verified(freeze_file, _wrote(steps[-1], "freeze", "the freeze")["hash"])
        return steps, _read_json(freeze_file), freeze_file

    def score_test(self, step):
        name, point = step["point"], self.points[step["point"]]
        if self._result_is_in(name):
            return "skipped: the point's result is in"
        failed = self._received_not_run(name, describe.TEST)
        unscored = self._unscored(name)
        if unscored is not None:
            return self._publish_unscored(name, unscored, failed)
        # test is scored from a freeze that is written, and from nothing else: this refuses
        # a point that has none
        earlier, frozen, freeze_file = self._earlier_steps(name, not failed)
        if failed:
            return self._publish_not_run(name, "test", failed, earlier, frozen, failed["started"])
        folder = self._fresh(self.folder(name, step["name"]))
        started, clock = self.host.now(), self.host.clock()
        read_step, received = self._received_step(name, describe.TEST, describe.TEST_READ)
        given = [item for item in read_step["read"] if item["role"] == f1.CHOSEN_SETTINGS_ROLE]
        if [item["hash"] for item in given] != [frozen["chosen_settings_hash"]]:
            raise JobRefused(
                f"{name}: the test read names chosen settings "
                f"{[item['hash'] for item in given]}, and the freeze names "
                f"{frozen['chosen_settings_hash']}"
            )
        emits = point["emits"]
        file_name, written = next(iter(self.scenario.outputs(emits).items()))
        role = scenario_base.role(written, "test")
        source, item = self._written_file(read_step, received, role, file_name)
        prediction = self.scenario.check(_read_json(source), f"{name}/{describe.TEST_READ}")
        predictions = folder / "predictions"
        predictions.mkdir()
        shutil.copyfile(source, predictions / file_name)
        files = {written: predictions / file_name}
        read = [
            {**item, "from_step": describe.TEST_READ},
            {**_file("freeze", freeze_file, False), "from_step": describe.FREEZE_STEP},
        ]
        wrote = []
        for cut_object in self.scenario.derived(emits):
            if frozen["cut"] is None:
                raise JobRefused(f"{name}: emits scores, and its freeze holds no cut")
            files[cut_object] = _write(
                predictions / self.scenario.file_of(cut_object),
                self.scenario.cut(prediction, frozen["cut"]["value"]),
            )
            wrote.append(_file(scenario_base.role(cut_object, "test"), files[cut_object], False))
        scores = {}
        for scored in self.scenario.objects(emits):
            scores[scored] = self._score(name, scored, predictions, folder)
            data = canon.canonical(scores[scored])
            wrote.append(
                {
                    "role": scenario_base.SCORE_ROLE.format(object=scored),
                    "hash": canon.content_hash(data),
                    "bytes": len(data),
                }
            )
        environment, _ = self.lock(self.host.bench.lock(self.pin.scored_in(self.scenario.NAME)))
        scoring = self.harness_manifest(
            describe.SCORE_TEST,
            step["name"],
            point["corpus"],
            environment,
            read,
            wrote,
            started,
            clock,
        )
        entry = self._entry(
            name,
            "test",
            frozen,
            read_step["started"],
            [*earlier, read_step, scoring],
            {
                scored: dict(zip(("hash", "bytes"), canon.file_hash(path), strict=True))
                for scored, path in files.items()
            },
            scores,
        )
        # Two prediction files of one result must not share a name in the results area.
        named = []
        for scored, path in sorted(files.items()):
            kept = folder / "kept" / f"{scored}.json"
            kept.parent.mkdir(exist_ok=True)
            shutil.copyfile(path, kept)
            named.append(kept)
        self._publish_result(name, entry, named)
        return "scored, and the proposed entry kept"

    def _publish_unscored(self, name, unscored, test_failed):
        """Record a point whose validation could not be scored after its test read was
        made: not run at split `val`, with the reason. The entry states the validation
        reads and, where it ran, the test read as steps, so that the record shows that test
        was read once at these coordinates and never scored. The test prediction is named
        by its hash in this host's note and is not kept."""
        point = self.points[name]
        emits = point["emits"]
        file_name, written = next(iter(self.scenario.outputs(emits).items()))
        steps, received, test_read_started = [], [], None
        for candidate in point["candidates"]:
            document, folder = self._received_step(name, describe.VALIDATION, candidate["step"])
            role = scenario_base.role(written, "val")
            _, item = self._written_file(document, folder, role, file_name)
            steps.append(document)
            received.append({**item, "from_step": candidate["step"]})
        if not test_failed:
            steps.append(self._received_step(name, describe.TEST, describe.CHOSEN_STEP)[0])
            read_step, folder = self._received_step(name, describe.TEST, describe.TEST_READ)
            role = scenario_base.role(written, "test")
            _, item = self._written_file(read_step, folder, role, file_name)
            steps.append(read_step)
            received.append({**item, "from_step": describe.TEST_READ})
            test_read_started = read_step["started"]
        failed = {key: unscored[key] for key in ("step", "reason", "started")}
        return self._publish_not_run(name, "val", failed, steps, None, test_read_started, received)

    # --- what the host reports as not run ---------------------------------------------------

    def _split_of(self, point, name):
        """The split a method step of the description reads, whichever host has the step."""
        for part in self.document["hosts"]:
            for step in part["steps"]:
                if step.get("point") == point and step.get("name") == name:
                    return step.get("split")
        return None

    def _kept_entry(self, point):
        """The proposed entry a truth host kept for a point, or None where none is in."""
        items = self.announced(RESULTS, f"{point}/{describe.RESULT}")
        for item in items or []:
            if item["what"] == "entry":
                kept = self.folder(point, "kept-result") / "entry.json"
                return _read_json(self.store.fetch(RESULTS, item, kept))
        return None

    def points_not_run(self):
        """Every point of this host's part that is recorded as not run: `[{point, split,
        reason}, ...]`, read from what the run has kept, so that a host started again says
        the same. `split` is where the point's record lands. A method host that saw the
        process fail adds what it last said (`said`). Where the record lands at `val`
        beside a scored entry that a declared re-run was to supersede, that entry stays
        the point's state and is named (`scored_entry_stays`): the same plan, run again,
        tries the re-run again."""
        found = []
        for name in sorted({step["point"] for step in self.part["steps"] if "point" in step}):
            if self.side == describe.METHOD:
                failed = self.not_run(name)
                if not failed:
                    continue
                split = self._split_of(name, failed["step"])
                item = {"point": name, "split": split, "reason": failed["reason"]}
                said = self.base / name / NOT_RUN_SAID_FILE
                if said.is_file():
                    item["said"] = said.read_text(encoding="utf-8")
            else:
                entry = self._kept_entry(name)
                if entry is None or not f1.not_run(entry):
                    continue
                split = entry["coordinates"]["split"]
                reasons = sorted({score["not_run"] for score in entry["scores"].values()})
                item = {"point": name, "split": split, "reason": "; ".join(reasons)}
            scored = self.points[name]["supersedes"]["test"]
            if split == "val" and scored is not None:
                item["scored_entry_stays"] = scored
            found.append(item)
        return found

    # --- the host's steps, in order ---------------------------------------------------------

    def step(self, step):
        kind, method = step["kind"], self.side == describe.METHOD
        if kind == describe.PREDICT:
            return self.predict(step)
        if kind == describe.SEND:
            return self.send(step)
        if kind == describe.WAIT:
            return (
                self.wait_for_chosen_settings(step) if method else self.wait_for_a_method_host(step)
            )
        if kind == describe.FREEZE:
            return self.freeze_without_a_choice(step) if method else self.freeze_the_choice(step)
        if kind == describe.WRITE_CHOSEN:
            return self.write_chosen_settings(step)
        if kind == describe.FETCH_TRUTH:
            return self.fetch_truth(step)
        if kind == describe.SCORE_VALIDATION:
            return self.score_validation(step)
        return self.score_test(step)


def run(document, number, location, where, work, cache, host):
    """Carry out host `number`'s steps of a described run. Returns a report: what each step
    did, whether the host is done or ended at a wait, and every point of its part that is
    recorded as not run (`points_not_run`). A refusal stops the host and is raised; a
    method process that left no result does not: its point is recorded as not run and the
    others go on."""
    carrying = _Run(document, number, location, where, work, cache, host)
    report = {"run": carrying.run, "host": number, "side": carrying.side, "steps": []}
    for step in carrying.part["steps"]:
        try:
            outcome = carrying.step(step)
        except rendezvous.WaitEnded as ended:
            report["steps"].append({"step": step["step"], "outcome": f"ended: {ended}"})
            report["ended"] = WAITING
            report["not_run"] = carrying.points_not_run()
            return report
        report["steps"].append({"step": step["step"], "outcome": outcome})
    report["ended"] = COMPLETE
    report["not_run"] = carrying.points_not_run()
    return report


def collect(document, location, staging, scratch):
    """Bring a run's results to where they are landed. Returns `(entries, freezes)`.

    `entries` maps each point to the proposed entry a truth host has kept, or None where no
    result is in yet; its prediction files, its environment locks, and the sweep table and
    validation score documents its freeze names are copied into the folder store `staging`
    (`transfer.local.FolderStore`), each checked against its content hash.
    `freezes` maps each point whose plan requires a committed freeze to its freeze, once it
    is written: to be committed at `freeze.committed_path` before the point's test is read."""
    describe.check(document)
    run_name = describe.run_id(document)
    store = rendezvous.open_store(location, rendezvous.LANDING, Path(scratch) / "transfer")
    entries, freezes = {}, {}
    for name, point in document["points"].items():
        fetched = Path(scratch) / "fetched" / name
        if point["require_committed_freeze"]:
            for item in store.pointer(RESULTS, f"{run_name}/{name}/{describe.FROZEN}") or []:
                if item["what"] == "freeze":
                    freezes[name] = _read_json(store.fetch(RESULTS, item, fetched / "freeze.json"))
        items = store.pointer(RESULTS, f"{run_name}/{name}/{describe.RESULT}")
        entries[name] = None
        for index, item in enumerate(items or []):
            local = store.fetch(RESULTS, item, fetched / f"{index}")
            staging.put(local)
            if item["what"] == "entry":
                entries[name] = _read_json(local)
    return entries, freezes
