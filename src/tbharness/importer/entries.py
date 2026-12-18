"""From the earlier harness's landed cells to format-0 entries (plan D7).

A landed cell is a folder that holds an `annotate.json`: one roster entry at one grain on one
corpus, scored. `entry` walks from it to the records it came from and writes one format-0
entry: the test read (found by the folder the score step says it read), the freeze the test
read names, and the validation steps the freeze names. Every link is one the earlier harness
recorded; a cell whose links cannot be followed is not imported, and says why.

Nothing reaches an entry that the classification does not name. Every argument of every
record read is looked up in the table: a setting goes to the conditions, the cut and the
freeze to the freeze, the place to the step; a coordinate, the grain and the entry's name
must agree with where the cell sits; everything else is dropped. An argument the table does
not classify stops the import, and so does a field of `annotate.json` this module does not
know.

An entry's conditions are the settings of its test read. The earlier harness gave some
validation reads another value of a setting (a smaller sample): each such setting is kept in
the entry's freeze with the validation read's value, and the classification lists the
settings that may differ so (`[validation]`).

Three families are written: the floors, the three external methods, and TRACE
with its baselines, each in the main results and in every study family that holds
it. A cell of another family is listed as not imported, with that as its reason.

An external method searched one value on validation (the argument `settings`: a grid at the
validation read, the one frozen value at the test read). That value is the entry's chosen
value, in its freeze; the entry's unscored block says what the number means
(`setting_name`), and carries the fit's own record without the device it resolved to.

A freeze names each validation table it read by its folder and by the hash of its bytes.
Where the folder is the one a validation scoring recorded, that is the link. Where the
freeze ran on another machine over a copy, the folder is one no run wrote to, and the link
is the hash: the one validation scoring of the corpus whose table has the bytes the freeze
states. A tracked manifest of the earlier harness says so where one names both the scoring's
own record and its table; otherwise the table is looked for among the held files. Such a
step carries the hash (`val_table`).

A score step names the folder it read, and a validation scoring the folder of the read it
scored. Where that folder is one a run of the corpus recorded writing to, the folder is the
link. Where the step ran on another machine over a copy, it is not, and the link is what
the read itself names: the one read of the corpus on the test split whose cut arguments
name the cell, or the one read on the validation split, at the cell's grain, that names
its roster entry. A read found so must agree with the score record on everything both
state.

An entry of TRACE or of one of its baselines reads a trained sequence model.
The cell names the model by the hash of its weights; the one training record that states
that hash is the entry's training step, in the cell's own result folder or, for a study
family that trained none, in the main results of the same corpus. The training arguments
are settings of the entry (owner's ruling, 2026-12-04), the grain of the training view is
a fact of version 0 (2026-12-05) and is named in the unscored block, and the training
budget the earlier harness registered is the entry's planned budget.

The earlier harness kept its main results in one folder of its tree and each study family
in a folder beside it (`results`, `results-start`, ...). An entry of a study family is
written like any other: it sits at the same coordinates as the main result of its roster
entry and at other conditions, so neither supersedes the other. It sets no benchmarking
conditions.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .. import canon, conditions, manifest, select
from ..scenarios import structure_population as structure
from . import classify, inventory, reruns, targets
from . import index as indexing
from .source import ImportRefused

# The earlier harness kept two result trees, which the import's source and the keys of its
# classification name `structure` and `rootcause`. A tree says where a record was found. The
# scenario of an entry says what its result is scored against, and comes from its score
# command: a landed cell (`annotate`) is an entry of the type-level scenario.
TREE = "structure"
SCENARIO = structure.NAME
SEQUENCE = "structure-sequence"  # the scenario of a per-sequence score (`seqscore`, `floorseq`)
PER_SEQUENCE_FILE = "seqscore.json"
MAIN = "results"  # the folder of a tree that holds the main results
ANNOTATE = "annotate.json"
RUN = "run"
TEST, VAL = "test", "val"
# A landed score file's name, and the scored object it is the score of. A name with no
# object is a landed score that no entry carries yet.
SCORE_FILES = {
    TREE: {
        "score.json": structure.TYPE_LEVEL,
        "score-ranking.json": structure.RANKING,
        PER_SEQUENCE_FILE: None,
    },
    targets.TREE: {targets.AXES[axis]: targets.OBJECTS[axis] for axis in targets.AXES},
}
# The earlier harness's file names for a cell's two prediction files, in the folder of its
# test read (`constants.PREDICTION_JSON_FMT`, `RANKING_JSON_FMT` there).
HELD_FILES = {
    structure.TYPE_LEVEL: "prediction-{grain}-{arm}-{path}-{cut}.json",
    structure.RANKING: "ranking-{grain}-{arm}-{path}.json",
}
REPLICA_FILE = ".tfvars"
FLOORS, EXTERNAL, TRACE_FAMILY = "floors", "external", "trace"
# annotate's arm_class -> a written family (`reference` is the earlier harness's class of
# TRACE's arms); a baseline is an entry of TRACE's adapter
FAMILIES = {
    "floor": FLOORS,
    "external": EXTERNAL,
    "reference": TRACE_FAMILY,
    "baseline": TRACE_FAMILY,
}
# The TRACE family. A cell names its read by the probe and the noise; its chosen values
# sit in the earlier harness's slots c, N and g; a cut argument says `shipped` where the
# algorithm cuts by its own rule.
CHOSEN_SLOTS = {"context": "c", "particles": "N", "guidance": "g"}
SHIPPED = "shipped"
PROBES = "probes"  # what a sweep of the TRACE family ran over: the probes it names
MODEL_HASH = "model_sha256"  # the hash of the trained model's weights, on every step that read it
PREPARE_HASH = "prepare_json_sha256"
TRAINING, FREEZE_COMMAND = "pretrain", "freeze"
# The validation sample: a list of one value per grain; the Shapley probe has its own.
SAMPLE, SHAPLEY_SAMPLE, SHAPLEY = "num_sequences", "shapley_sequences", "shapley"
BUDGET_FIELDS = ("configs_tried_on_val", "total_steps", "wall_clock_s")
BUDGET_UNIT = "training steps"
# The counts a read of TRACE states of itself, carried in the unscored block.
TRACE_FACTS = (
    "n_cells",
    "n_pairs",
    "n_probed",
    "n_sequences",
    "n_skipped_short",
    "n_stored",
    "tok_pos",
)
# An external method's one searched value: the argument that holds it, and where the earlier
# harness put it in a freeze cell and in annotate.json (its `N` slot).
SEARCHED, SEARCHED_SLOT = "settings", "N"
# What an external method's test read says of the method, carried in the unscored block.
METHOD_FACTS = ("setting_name", "method_commit", "mask_mode", "hard_output")
METHOD_HASH = "method_sha256"  # carried on the read steps, under the earlier name
VAL_TABLE = "val_table"  # what a validation scoring's results call its table
RESOLVED_DEVICE = "device"  # a fit's record of where it ran: never in an entry
# The cut rule of every frozen cell of the earlier harness: the largest directed F1 on
# validation over the family's grid, an edge kept when its score is strictly above the cut.
CUT_RULE = f"{select.ARG_MAX} directed F1 on validation; {select.STRICTLY_ABOVE}"
# What becomes of each field of annotate.json. A field in neither list stops the import.
ANNOTATE_UNSCORED = (
    "arm_class",
    "budget",
    "causal_validity",
    "config_hash",
    "confounded_pairs",
    "corrupted_cells",
    "coverage",
    "empty_prediction",
    "floor",
    "memory",
    "model_sha256",
    "noise",
    "oracle",
    "per_lag_recall",
    "probe",
    "probe_amp",
    "schema",
    "shipped_cut",
    "structural_limitation",
    "unreachable_tokens",
)
ANNOTATE_ELSEWHERE = (
    "arm",  # the entry's name
    "cell",
    "corpus_id",
    "cut",
    "files",  # names of files in the score step's folder
    "frozen",  # the freeze
    "grain",
    "path",
    "rung",
    "score",  # score.json again
    "score_ranking",  # read from score-ranking.json
    "seed",
    "split",
    "tool_version",  # the benchmark version
    "variant",
)
NOT_GIVEN = "not given to the validation read"
COMPUTE = (
    "platform",
    "n_cpu",
    "host_ram_gb",
    "gpu_name",
    "peak_rss_bytes",
    "peak_device_bytes",
)


def _json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


class NotImported(ImportRefused):
    """A landed cell that no entry is written for. The message is the reason."""


@dataclass(frozen=True)
class Run:
    """One run record of the earlier harness."""

    folder: Path
    command: str
    arguments: dict
    results: dict
    meta: dict


class Reading:
    """The tracked files one entry is built from: every file read through it is named in the
    entry, by its path in the earlier repository and the hash of its bytes."""

    def __init__(self, exported):
        self.exported = Path(exported)
        self.files = {}

    def path(self, file):
        return Path(file).relative_to(self.exported).as_posix()

    def json(self, file):
        try:
            data = Path(file).read_bytes()
        except FileNotFoundError:
            raise NotImported(f"{self.path(file)} is not among the tag's tracked files") from None
        self.files[self.path(file)] = hashlib.sha256(data).hexdigest()
        return json.loads(data)

    def run(self, folder):
        arguments = self.json(folder / indexing.ARGUMENTS)
        return Run(
            folder=folder,
            command=arguments["command"],
            arguments=arguments["arguments"],
            results=self.json(folder / indexing.RESULTS),
            meta=self.json(folder / indexing.META),
        )

    def records(self):
        return [{"path": path, "sha256": digest} for path, digest in sorted(self.files.items())]


class Import:
    """One import: its source, its classification, the runs that were made again, the
    root-cause roster with its targets, its reference rows, the exported tag, and the folder that holds
    prediction files of the earlier harness's runs, laid out as its work folders were."""

    def __init__(self, source, table, rerun_table, targets_table, reference_table, exported, held):
        self.source = source
        self.table = table
        self.rerun_table = rerun_table
        self.targets_table = targets_table
        self.reference_table = reference_table
        self._results = {}
        self.exported = Path(exported)
        self.held = Path(held)
        self._records = {}
        self._runs = {}
        self._manifests = {}
        self._named = {}
        self._hashes = {}

    def tree(self, tree):
        return self.exported / self.source.trees[tree]

    def by_class(self, tree, run):
        """A record's arguments by class. An argument the table does not name stops the
        import; so does a kept value that reads as a path or holds a private identifier."""
        found = {}
        for name, value in run.arguments.items():
            kind = classify.class_of(self.table, tree, run.command, name)
            if kind is None:
                raise ImportRefused(
                    f"argument {name!r} of the {tree} command {run.command!r} is not "
                    "classified; the import stops at an argument its table does not name"
                )
            if kind in classify.KEPT:
                fault = classify.value_fault(value)
                if fault:
                    raise ImportRefused(
                        f"argument {name!r} of the {tree} command {run.command!r} is "
                        f"classified {kind!r} and its value {fault}"
                    )
            found.setdefault(kind, {})[name] = value
        return found

    def records(self, corpus_folder):
        """Every run record under one corpus's results, sorted: `[(the record's folder, its
        command, its arguments)]`."""
        if corpus_folder not in self._records:
            found = []
            for arguments in sorted(Path(corpus_folder).rglob(indexing.ARGUMENTS)):
                document = _json(arguments)
                found.append((arguments.parent, document["command"], document["arguments"]))
            self._records[corpus_folder] = found
        return self._records[corpus_folder]

    def runs_writing(self, corpus_folder):
        """`{the folder a run wrote to, as it recorded it: [its record's folder]}` for every
        run record under one corpus's results."""
        if corpus_folder not in self._runs:
            found = {}
            for folder, _, arguments in self.records(corpus_folder):
                wrote = arguments.get("output_folder")
                if isinstance(wrote, str):
                    found.setdefault(wrote.rstrip("/"), []).append(folder)
            self._runs[corpus_folder] = found
        return self._runs[corpus_folder]

    def manifest_naming(self, corpus_folder, folder, wrote):
        """The tracked manifest of the corpus that names a run's own record: `(its path, what
        it names)`, or None. It is the one that states, for the record's `run_meta.json`
        under the folder the run wrote to, the hash of the tracked file. That file holds the
        run's times, so two runs that wrote to one folder name are told apart by it."""
        if not isinstance(wrote, str):
            return None
        key = f"{wrote.rstrip('/')}/{RUN}/{indexing.META}"
        digest = hashlib.sha256((folder / indexing.META).read_bytes()).hexdigest()
        if corpus_folder not in self._manifests:
            self._manifests[corpus_folder] = inventory.manifests(corpus_folder)
        found = [
            (manifest, files)
            for manifest, files in self._manifests[corpus_folder]
            if files.get(key, (None, None))[0] == digest
        ]
        if len(found) > 1:
            raise NotImported(
                f"{len(found)} manifests of the corpus name the record of the run that wrote "
                f"to {wrote}"
            )
        return found[0] if found else None

    def named(self, corpus_folder):
        """The files the tracked manifests under one corpus's results name (`inventory.named`)."""
        if corpus_folder not in self._named:
            self._named[corpus_folder] = inventory.named(corpus_folder)
        return self._named[corpus_folder]

    def rerun(self, corpus_folder, wrote):
        """The run that was made again of the read of one corpus that wrote to `wrote`:
        `(re-run, its read)`, or None (`reruns.repeating`)."""
        results, *corpus = Path(corpus_folder).relative_to(self.tree(TREE)).parts
        return reruns.repeating(self.rerun_table, results, "/".join(corpus), str(wrote).rstrip("/"))

    def results_hash(self, record):
        """The SHA-256 of a run record's `results.json`, as hex: what a later record of the
        earlier harness states of the record it read."""
        if record not in self._results:
            data = (Path(record) / indexing.RESULTS).read_bytes()
            self._results[record] = hashlib.sha256(data).hexdigest()
        return self._results[record]

    def held_hash(self, wrote, name):
        """The SHA-256 of a held file a run wrote, as hex, or None if it is not held."""
        file = self.held / wrote / name
        if file not in self._hashes:
            held = file.is_file() and not file.is_symlink()
            self._hashes[file] = (
                canon.file_hash(file)[0].removeprefix(canon.PREFIX) if held else None
            )
        return self._hashes[file]

    def validation_scoring(self, reading, corpus_folder, table, stated, what):
        """The run that wrote one validation table of a freeze, and the hashes its step
        carries: `(run, hashes)`. `table` is the path the freeze run names and `stated` the
        SHA-256 the freeze file states for it. The path is the link where a run of the corpus
        wrote to its folder. Otherwise the hash is: first as a tracked manifest states it,
        for the table of a scoring whose own record the same manifest names; then over the
        held tables of the corpus's validation scorings."""
        runs = self.runs_writing(corpus_folder)
        if str(Path(table).parent).rstrip("/") in runs:
            return self.run_writing(reading, corpus_folder, Path(table).parent, what), {}
        scorings = [
            (wrote, folder, name)
            for wrote, folders in sorted(runs.items())
            for folder in folders
            if isinstance(name := _json(folder / indexing.RESULTS).get(VAL_TABLE), str)
        ]
        stating = []
        for wrote, folder, name in scorings:
            tied = self.manifest_naming(corpus_folder, folder, wrote)
            if tied is not None and tied[1].get(f"{wrote}/{name}", (None, None))[0] == stated:
                stating.append((folder, tied[0]))
        if len(stating) == 1:
            ((folder, manifest),) = stating
            reading.json(manifest)
            return reading.run(folder), {VAL_TABLE: stated}
        if len(stating) > 1:
            raise NotImported(
                f"{what}: a manifest states the hash of its freeze's table for {len(stating)} "
                "validation scorings of the corpus"
            )
        found = [
            folder for wrote, folder, name in scorings if self.held_hash(wrote, name) == stated
        ]
        if len(found) != 1:
            raise NotImported(
                f"{what}: its freeze names a table in a folder no run of the corpus wrote to, "
                f"and {len(found)} validation scorings of the corpus hold a table with the hash "
                "the freeze states"
            )
        return reading.run(found[0]), {VAL_TABLE: stated}

    def classed(self, command, arguments):
        """A record's arguments by class, as the table says and with no check: for looking
        at a record before it is read for an entry, where the import stops at any argument
        the table does not classify."""
        found = {}
        for name, value in arguments.items():
            kind = classify.class_of(self.table, TREE, command, name)
            found.setdefault(kind, {})[name] = value
        return found

    def table_holds(self, scoring, stated, arm, path, grain):
        """Whether the table a validation scoring wrote holds a row of one roster entry at
        one grain. The table is read among the held files, and only if its bytes have the
        hash a freeze states for it; a table that is not held, or is another one, holds
        nothing here."""
        wrote = str(scoring.arguments["output_folder"]).rstrip("/")
        name = scoring.results.get(VAL_TABLE)
        if not isinstance(name, str) or self.held_hash(wrote, name) != stated:
            return False
        rows = _json(self.held / wrote / name).get("cells", [])
        return any(
            (row.get("arm"), row.get("path"), row.get("grain")) == (arm, path, grain)
            for row in rows
        )

    def reads(self, corpus_folder, split):
        """The records of a corpus that were made on one split: `[(folder, arguments by
        class)]`."""
        found = []
        for folder, command, arguments in self.records(corpus_folder):
            given = self.classed(command, arguments)
            if given.get("coordinate", {}).get("split") == split:
                found.append((folder, given))
        return found

    def test_read(self, reading, corpus_folder, score_step, cell, what):
        """The test read a score step read. Where the folder the score step names is one a
        run of the corpus wrote to, that run. Where the score step ran on another machine
        over a copy, the folder is one no run wrote to, and the test read is the one read of
        the corpus on the test split whose cut arguments name the cell."""
        wrote = str(score_step.arguments["run_dir"]).rstrip("/")
        if wrote in self.runs_writing(corpus_folder):
            return self.run_writing(reading, corpus_folder, wrote, what)
        found = [
            folder
            for folder, given in self.reads(corpus_folder, TEST)
            if cell in _cells_cut(given.get("cut", {}))
        ]
        if len(found) != 1:
            raise NotImported(
                f"{what}: the score step names a folder no run of the corpus wrote to, and "
                f"{len(found)} reads of the corpus on the test split name the cell"
            )
        return reading.run(found[0])

    def validation_read(self, corpus_folder, scoring, grain, named, what):
        """The folder of the record of the validation read a validation scoring scored.
        Where the folder the scoring names is one a run of the corpus wrote to, that run's.
        Otherwise the one read of the corpus on the validation split, at the grain, that
        names the roster entry (`named`: the name its reads know it by)."""
        wrote = str(scoring.arguments["sweep_dir"]).rstrip("/")
        folders = self.runs_writing(corpus_folder).get(wrote)
        if folders is None:
            folders = [
                folder
                for folder, given in self.reads(corpus_folder, VAL)
                if grain in _listed(given.get("grain", {})) and named in _read_names(given)
            ]
            if len(folders) != 1:
                raise NotImported(
                    f"{what}: the validation scoring names a folder no run of the corpus "
                    f"wrote to, and {len(folders)} reads of the corpus on the validation split "
                    f"name {named} at the grain {grain}"
                )
        if len(folders) != 1:
            raise NotImported(
                f"{what}: {len(folders)} run records of the corpus wrote to the folder it names"
            )
        return folders[0]

    def training(self, reading, tree, corpus_folder, corpus, model, what):
        """The training of the model a cell names by the hash of its weights: `(the
        preparation's run, the training's run)`. The one training record that states the
        hash, in the cell's own result folder or, where that folder holds none, in the main
        results of the same corpus."""
        for folder in dict.fromkeys((corpus_folder, tree / MAIN / corpus)):
            found = [
                record
                for record, command, _ in self.records(folder)
                if command == TRAINING and _json(record / indexing.RESULTS).get(MODEL_HASH) == model
            ]
            if found:
                break
        if len(found) != 1:
            raise NotImported(
                f"{what}: {len(found)} training records of the corpus state the hash of its model"
            )
        training = reading.run(found[0])
        (prepared,) = self.by_class(TREE, training)["provenance"].values()
        return self.run_writing(reading, folder, prepared, f"{what}: the preparation"), training

    def run_writing(self, reading, corpus_folder, wrote, what):
        """The one run record of a corpus that wrote to the folder `wrote`."""
        folders = self.runs_writing(corpus_folder).get(str(wrote).rstrip("/"), [])
        if len(folders) != 1:
            raise NotImported(
                f"{what}: {len(folders)} run records of the corpus wrote to the folder it names"
            )
        return reading.run(folders[0])


def result_folders(source):
    """The folders of a tree that hold landed results: the main results and one per study
    family, in the order the import's source lists them."""
    return [name for name in source.exported if name == MAIN or name.startswith(f"{MAIN}-")]


def cells(tree, folders):
    """Every landed cell of a structure tree under the named result folders, as sorted
    folders."""
    return sorted(
        path.parent for folder in folders for path in (Path(tree) / folder).rglob(ANNOTATE)
    )


def score_files(importing):
    """Every landed score file of the exported tag: `{its path in the earlier repository:
    (the tree it is in, the scored object it is the score of, or None)}`."""
    found = {}
    for tree in sorted(importing.source.trees):
        names = SCORE_FILES.get(tree, {})
        for path in sorted(importing.tree(tree).rglob("*.json")):
            if path.name in names:
                found[path.relative_to(importing.exported).as_posix()] = (
                    tree,
                    names[path.name],
                )
    return found


def place_of(importing, tree, run):
    """Where a step ran, as format 0 says it: the replica its record names, off the cloud
    where the name is not a replica's file (the earlier harness's word for a local run), or
    that no replica was named."""
    named = importing.by_class(tree, run).get("place", {})
    if not named:
        return manifest.NO_REPLICA_NAMED
    (name,) = named.values()
    if not isinstance(name, str) or not name.endswith(REPLICA_FILE):
        return manifest.OFF_CLOUD
    place = f"replica:{name.removesuffix(REPLICA_FILE)}"
    if not manifest.is_place(place, imported=True):
        raise ImportRefused(f"the replica name {name!r} cannot be written as a place")
    return place


def step_of(importing, tree, name, run, hashes):
    return {
        "step": name,
        "command": run.command,
        "place": place_of(importing, tree, run),
        "started": run.meta["started"],
        "finished": run.meta["finished"],
        "harness_commit": run.meta["git_commit"]["sha"],
        "hashes": dict(hashes),
    }


def _grains(importing, run):
    """The grains a record names, as a list: one command of the earlier harness takes one
    grain, another a list of them."""
    named = importing.by_class(TREE, run).get("grain", {}).values()
    return [grain for value in named for grain in (value if isinstance(value, list) else [value])]


def _agree(what, found, expected):
    if canon.canonical(found) != canon.canonical(expected):
        raise NotImported(f"{what}: {found!r} where the cell says {expected!r}")


def _listed(arguments):
    """The items of a record's arguments of one class, each list unfolded."""
    return [
        item
        for value in arguments.values()
        for item in (value if isinstance(value, list) else [value])
    ]


def _read_names(given):
    """What a read's record says it read, from its arguments by class: the arms or the probe
    it names, and for a sweep of the TRACE family the probes it ran over."""
    swept = given.get("sweep", {}).get(PROBES, [])
    return _listed(given.get("entry", {})) + _listed({PROBES: swept})


def _cells_cut(cut_arguments):
    """`[(cell, what its cut argument says)]` from a record's `<cell>=<value>` arguments."""
    return {
        key: value
        for key, _, value in (str(item).rpartition("=") for item in _listed(cut_arguments))
        if key
    }


def _cut_of(cut_arguments, cell):
    """The cut a method step applied to one cell, from its `<cell>=<value>` arguments: a
    number, or None where the argument says the algorithm cut by its own rule."""
    values = [
        value
        for key, _, value in (str(item).rpartition("=") for item in _listed(cut_arguments))
        if key == cell
    ]
    if len(values) != 1:
        raise NotImported(f"the test read names the cut of {cell} {len(values)} times")
    return None if values[0] == SHIPPED else float(values[0])


def _number(value):
    return None if value is None else float(value)


# An entry carries its score file except for the fields the import names as deprecated
# (owner's ruling, 2026-12-08, in place of "a score file is carried whole"). Each field taken
# out is listed in the entry's unscored block, by name and with the reason, and the entry
# still states the hash of the file as it landed (`scores.<object>.source`).
DEPRECATED = "deprecated"


def without_deprecated(output, deprecated):
    """`(the score output an entry carries, what its unscored block lists of it)`.
    `deprecated` is `{a field's dotted path into the score file: the reason}`. A field the
    file holds is taken out of a copy and listed as `{"field": <path>, "reason": <reason>}`,
    in the order of the paths; a named field the file does not hold is not listed."""
    carried, listed = copy.deepcopy(output), []
    for path, reason in sorted(deprecated.items()):
        *parents, last = path.split(".")
        holder = carried
        for name in parents:
            holder = holder.get(name) if isinstance(holder, dict) else None
        if isinstance(holder, dict) and last in holder:
            del holder[last]
            listed.append({"field": path, "reason": reason})
    return carried, listed


def _names_file(recorded, path):
    """Whether a record names a tracked file of the earlier repository: by its path there,
    or by an absolute path on the machine that wrote the record, which ends with it."""
    return recorded == path or (
        isinstance(recorded, str) and recorded.startswith("/") and recorded.endswith(f"/{path}")
    )


def _validation_settings(given, grain, probe):
    """The settings a validation read of the TRACE family was given, as a test read
    states them. A sweep records its sample as a list of one value per grain, and the sample
    of the Shapley probe under a name of its own (0: the sweep's sample); a test read
    records one number (owner's ruling, 2026-12-04)."""
    settings = dict(given.get("setting", {}))
    grains = _listed(given.get("grain", {}))

    def at_grain(values):
        values = values if isinstance(values, list) else [values]
        return values[0] if len(values) == 1 else values[grains.index(grain)]

    shapley = settings.pop(SHAPLEY_SAMPLE, None)
    if SAMPLE in settings:
        settings[SAMPLE] = at_grain(settings[SAMPLE])
    if probe == SHAPLEY and shapley is not None and at_grain(shapley) != 0:
        settings[SAMPLE] = at_grain(shapley)
    return dict(sorted(settings.items()))


def _planned(annotate, training, what):
    """The planned budget of an entry that reads a trained model: the training steps the
    earlier harness registered before any run. The score record's budget is the training
    record's own."""
    budget = annotate["budget"]
    if not isinstance(budget, dict) or set(budget) != set(BUDGET_FIELDS):
        raise ImportRefused(f"{what}: a budget that is not {BUDGET_FIELDS}")
    _agree(f"{what}: the budget of the training record", training.results["budget"], budget)
    return {"amount": budget["total_steps"], "unit": BUDGET_UNIT}


def _held(importing, reading, corpus_folder, wrote, scored_object, names):
    """One prediction file of a cell: `(what the entry says of it, its path among the held
    files or None)`. Where a tracked manifest of the earlier harness names the file, the
    entry carries the hash that harness recorded, held or not, and names the manifest among
    its source records. Otherwise a held file is hashed here. A file that is neither, of a
    read that was made again, is the re-run's: the entry carries the hash the re-run's
    manifest states and says that the file is a re-run's. Its receipt is written when the
    entry lands, by the check of the staged copy."""
    name = HELD_FILES[scored_object].format(**names)
    file = importing.held / wrote / name
    file = file if file.is_file() and not file.is_symlink() else None
    stated = importing.named(corpus_folder).get(f"{str(wrote).rstrip('/')}/{name}", {})
    if len(stated) > 1:
        raise NotImported(
            f"{name}: {len(stated)} manifests of the corpus state different content for it"
        )
    if stated:
        (((digest, size), manifest),) = stated.items()
        reading.json(manifest)
        item = {"hash": canon.PREFIX + digest, "bytes": size}
        return {**item, "hashed": inventory.BY_THE_PREDECESSOR}, file
    if file is None:
        again = importing.rerun(corpus_folder, wrote)
        listed = reruns.stated(again[1], name) if again else None
        if listed is None:
            return {"held": False, "reason": "not among the files held at the import"}, None
        file = importing.held / again[1]["wrote"] / name
        file = file if file.is_file() and not file.is_symlink() else None
        item = {"hash": canon.PREFIX + listed[0], "bytes": listed[1]}
        return {**item, "hashed": reruns.FROM_A_RERUN}, file
    content_hash, size = canon.file_hash(file)
    return {"hash": content_hash, "bytes": size, "hashed": inventory.AT_IMPORT}, file


def differing(validation_settings, settings):
    """The settings a validation read was given another value of than the test read, or that
    only one of the two reads was given: `{name: the validation read's value}`, with
    `NOT_GIVEN` for a setting the validation read was not given."""
    return {
        name: validation_settings.get(name, NOT_GIVEN)
        for name in sorted(set(validation_settings) | set(settings))
        if name not in validation_settings
        or name not in settings
        or canon.canonical(validation_settings[name]) != canon.canonical(settings[name])
    }


def _searched(what, chosen, slots):
    """An external method's one searched value, from its test read's chosen arguments; it
    must be the value in each `N` slot the earlier harness recorded it in."""
    values = chosen.get(SEARCHED)
    if list(chosen) != [SEARCHED] or not isinstance(values, list) or len(values) != 1:
        raise NotImported(f"{what}: the test read does not carry one searched value")
    for where, slot in slots.items():
        _agree(f"{what}: the searched value in {where}", slot, values[0])
    return values[0]


def _without_device(facts):
    """A test read's facts without the device each fit resolved to: where a step ran is its
    place, and an entry holds no device."""
    if not isinstance(facts.get("fits"), dict):
        return facts
    fits = {
        setting: {name: value for name, value in fit.items() if name != RESOLVED_DEVICE}
        for setting, fit in facts["fits"].items()
    }
    return {**facts, "fits": fits}


def _pulls(importing, reading, corpus_folder, scoring, validation):
    """The fetches of the corpus that an entry's validation steps read: those recorded beside
    the validation scoring. Where a tracked manifest names the scoring's own record, the
    scoring ran on a machine whose whole output the manifest lists, and a fetch is that
    machine's, or the validation read's machine's, only if one of the two manifests names
    its record too: another machine's fetch into a folder of the same name is not."""
    beside = [
        folder
        for folder in sorted(scoring.folder.parent.parent.glob(f"*/{RUN}"))
        if _json(folder / indexing.ARGUMENTS)["command"] == "pull"
    ]
    manifests = {
        tied[0]
        for run in (scoring, validation)
        if (
            tied := importing.manifest_naming(
                corpus_folder, run.folder, run.arguments.get("output_folder")
            )
        )
    }
    if importing.manifest_naming(
        corpus_folder, scoring.folder, scoring.arguments.get("output_folder")
    ):
        beside = [
            folder
            for folder in beside
            if (
                tied := importing.manifest_naming(
                    corpus_folder,
                    folder,
                    _json(folder / indexing.ARGUMENTS)["arguments"].get("output_folder"),
                )
            )
            and tied[0] in manifests
        ]
    return [reading.run(folder) for folder in beside]


def _unscored(annotate, what):
    unknown = sorted(set(annotate) - set(ANNOTATE_UNSCORED) - set(ANNOTATE_ELSEWHERE))
    if unknown:
        raise ImportRefused(
            f"{what} holds the field(s) {unknown}, which the import does not know; nothing "
            "reaches an entry unnamed"
        )
    return {name: annotate[name] for name in ANNOTATE_UNSCORED if name in annotate}


def entry(importing, cell_folder):
    """The format-0 entry of one landed cell, with what the checks need beside it:
    `(document, facts)`. Raises `NotImported`, with the reason, for a cell that is not
    imported."""
    tree = importing.tree(TREE)
    reading = Reading(importing.exported)
    annotate = reading.json(cell_folder / ANNOTATE)
    what = reading.path(cell_folder / ANNOTATE)
    family = FAMILIES.get(annotate.get("arm_class"))
    if family is None:
        raise NotImported(f"family not imported yet: {annotate.get('arm_class')}")
    cell, grain = annotate["cell"], annotate["grain"]
    name, _, cell_grain = cell.rpartition("/")
    arm, path, cut = name.rsplit("/", 2)
    corpus = f"{annotate['rung']}/{annotate['variant']}/seed={annotate['seed']}"
    results = cell_folder.relative_to(tree).parts[0]  # the main results, or a study family's
    corpus_folder = tree / results / corpus
    _agree(f"{what}: grain", cell_grain, grain)
    _agree(f"{what}: corpus", annotate["corpus_id"], corpus)
    _agree(
        f"{what}: place in the tree", reading.path(cell_folder), reading.path(corpus_folder / cell)
    )
    if annotate["split"] != TEST:
        raise NotImported(f"{what}: scored on the {annotate['split']} split")
    unscored = _unscored(annotate, what)
    if (annotate["budget"] is not None) != (family == TRACE_FAMILY):
        raise NotImported(
            f"{what}: states a budget, which only an entry that reads a trained model does"
            if family != TRACE_FAMILY
            else f"{what}: reads a trained model and states no budget"
        )

    # the score step, and the test read it read
    score_step = reading.run(cell_folder / RUN)
    test = importing.test_read(reading, corpus_folder, score_step, cell, f"{what}: the test read")
    wrote = str(test.arguments["output_folder"]).rstrip("/")
    given = importing.by_class(TREE, test)
    coordinates = given.get("coordinate", {})
    _agree(f"{what}: the test read's split", coordinates.get("split"), TEST)
    _agree(f"{what}: the test read's seed", coordinates.get("seed"), annotate["seed"])
    _agree(f"{what}: the test read's rung", coordinates.get("rung"), annotate["rung"])
    _agree(f"{what}: the test read's grain", _grains(importing, test), [grain])
    # the name the entry's reads know it by: its arm, or the probe the arm reads
    named = annotate["probe"] if family == TRACE_FAMILY else arm
    if named not in _read_names(given):
        raise NotImported(f"{what}: the test read does not name {named}")
    settings = dict(sorted(given.get("setting", {}).items()))
    chosen = dict(sorted(given.get("chosen", {}).items()))
    if family == FLOORS and chosen:
        raise NotImported(f"{what}: a floor's test read carries chosen settings")

    # the freeze the test read names
    (freeze_path,) = given["freeze"].values()
    freeze = reading.json(tree / freeze_path)
    frozen = annotate["frozen"]
    _agree(f"{what}: the freeze's path", frozen["freeze"]["path"], freeze_path)
    _agree(f"{what}: the freeze's corpus", freeze["corpus_id"], corpus)
    if cell not in freeze["cells"]:
        raise NotImported(f"{what}: its freeze has no cell {cell}")
    value = _cut_of(given.get("cut", {}), cell)
    _agree(f"{what}: the kind of cut", SHIPPED if value is None else "frozen", cut)
    _agree(f"{what}: the cut in the freeze", _number(freeze["cells"][cell]["tau"]), value)
    _agree(f"{what}: the cut in annotate.json", _number(frozen["tau"]), value)
    _agree(
        f"{what}: the freeze's commit at the test read", test.results["freeze"], frozen["freeze"]
    )
    if family == EXTERNAL:
        slots = {
            "the freeze": freeze["cells"][cell].get(SEARCHED_SLOT),
            "annotate.json": frozen.get(SEARCHED_SLOT),
        }
        searched = _searched(what, chosen, slots)
    training_steps, planned, model = [], "no budget stated", {}
    if family == TRACE_FAMILY:
        # everything the score record and the read both state must be one thing
        said = {"probe": annotate["probe"], "noise": annotate["noise"]}
        _agree(f"{what}: what the test read names", given.get("entry", {}), said)
        _agree(
            f"{what}: the read the score record names",
            annotate["files"]["discover_run"],
            Path(wrote).name,
        )
        _agree(f"{what}: the chosen values of the test read", sorted(chosen), sorted(CHOSEN_SLOTS))
        for where, slots in (("the freeze", freeze["cells"][cell]), ("annotate.json", frozen)):
            _agree(
                f"{what}: the chosen values in {where}",
                {name: slots.get(slot) for name, slot in sorted(CHOSEN_SLOTS.items())},
                chosen,
            )
            if where == "the freeze":
                _agree(f"{what}: what its freeze cell names", {n: slots.get(n) for n in said}, said)
        model = {MODEL_HASH: annotate[MODEL_HASH]}
        _agree(f"{what}: the model of the test read", test.results[MODEL_HASH], model[MODEL_HASH])
        # the model's training: its arguments are settings of the entry
        prepared, training = importing.training(
            reading, tree, corpus_folder, corpus, model[MODEL_HASH], what
        )
        trained = importing.by_class(TREE, training)
        _agree(f"{what}: the training's seed", trained["coordinate"].get("seed"), annotate["seed"])
        for setting, given_value in sorted(trained.get("setting", {}).items()):
            if setting in settings:
                _agree(f"{what}: {setting} at the training", given_value, settings[setting])
            settings[setting] = given_value
        settings = dict(sorted(settings.items()))
        prepared_with = importing.by_class(TREE, prepared).get("setting", {})
        for setting, given_value in sorted(prepared_with.items()):
            _agree(f"{what}: {setting} at the preparation", given_value, settings.get(setting))
        planned = _planned(annotate, training, what)
        _agree(f"{what}: the planned training steps", planned["amount"], settings.get("steps"))
        training_view = {"ordering": training.arguments["ordering"], **trained[classify.FIXED]}
        training_steps = [
            ("prepare", prepared, {PREPARE_HASH: training.results["prepare_record"][PREPARE_HASH]}),
            ("training", training, model),
        ]

    # the validation steps the freeze names: its own run, then each table's sweep and read
    wrote_it = [
        folder
        for folder, command, _ in importing.records(corpus_folder)
        if command == FREEZE_COMMAND
        and _names_file(_json(folder / indexing.RESULTS).get("freeze"), freeze_path)
    ]
    if len(wrote_it) != 1:
        raise NotImported(f"{what}: {len(wrote_it)} freeze runs of the corpus wrote {freeze_path}")
    freeze_run = reading.run(wrote_it[0])
    tables = importing.by_class(TREE, freeze_run)["provenance"]["val_tables"]
    if len(tables) != len(freeze["val_tables"]):
        raise NotImported(f"{what}: the freeze names {len(tables)} validation tables")
    table_hashes = {
        f"val_tables[{index}]": table["sha256"] for index, table in enumerate(freeze["val_tables"])
    }
    scored = []
    for table, stated in zip(tables, freeze["val_tables"], strict=True):
        sweep, linked = importing.validation_scoring(
            reading, corpus_folder, table, stated["sha256"], f"{what}: the validation scoring"
        )
        if grain not in _grains(importing, sweep):
            continue
        folder = importing.validation_read(
            corpus_folder, sweep, grain, named, f"{what}: the validation read"
        )
        # a study family scored several reads at one grain: the entry's is the one that names it
        record = _json(folder / indexing.ARGUMENTS)
        names_read = _read_names(importing.classed(record["command"], record["arguments"]))
        if family != TRACE_FAMILY or named in names_read:
            scored.append((sweep, linked, folder, stated["sha256"]))
    if not scored:
        raise NotImported(f"{what}: no validation table of its freeze is at the grain {grain}")
    if family == TRACE_FAMILY and len(scored) > 1:
        # two scorings that each read a copy, so that no folder says which read each scored:
        # the cell's table is the one that holds its rows
        scored = [
            found for found in scored if importing.table_holds(found[0], found[3], arm, path, grain)
        ]
        if len(scored) != 1:
            raise NotImported(
                f"{what}: its freeze names several validation tables at the grain {grain} of "
                f"a read that names {named}, and {len(scored)} of them, among the held files, "
                "hold a row of the cell"
            )
    scoring, scoring_hashes, folder, _ = scored[-1]
    validation = reading.run(folder)
    read_on_validation = importing.by_class(TREE, validation)
    _agree(f"{what}: the validation read's split", read_on_validation["coordinate"]["split"], VAL)
    # An entry's grain is the grain of its test read (owner's ruling, 2026-12-04), and its
    # cut was chosen at that grain: the validation read was made at it, as its scoring was.
    if grain not in _grains(importing, validation):
        raise NotImported(
            f"{what}: the validation read's grain: {_grains(importing, validation)!r} where "
            f"the test read was made at {grain!r}"
        )
    validation_settings = dict(sorted(read_on_validation.get("setting", {}).items()))
    read_hashes = {}
    if family == TRACE_FAMILY:
        validation_settings = _validation_settings(read_on_validation, grain, named)
        _agree(
            f"{what}: the model of the validation read",
            validation.results[MODEL_HASH],
            model[MODEL_HASH],
        )
        swept = read_on_validation.get("sweep", {})
        searched_there = {
            "context": chosen["context"] in swept["contexts"],
            # a probe that draws no particles records none
            "particles": chosen["particles"] in [0, *swept["particles_grid"]],
            "guidance": chosen["guidance"] == min(swept["guidance"], chosen["context"]),
            "noise": annotate["noise"] in swept["noises"],
        }
        if not all(searched_there.values()):
            raise NotImported(
                f"{what}: its validation read did not search its "
                f"{', '.join(name for name, found in searched_there.items() if not found)}"
            )
        read_hashes = {TEST: model, VAL: model}
        # the settings compared between the two reads are the reads' own: the model's
        # training is one for both, by the hash both state
        differs = differing(
            validation_settings, {name: settings[name] for name in given.get("setting", {})}
        )
    else:
        differs = differing(validation_settings, settings)
    if family == EXTERNAL:
        # the value frozen is one the validation read searched, with the same method code
        grid = read_on_validation.get("chosen", {}).get(SEARCHED)
        grid = grid if isinstance(grid, list) else []
        if canon.canonical(searched) not in [canon.canonical(value) for value in grid]:
            raise NotImported(
                f"{what}: the searched value {searched!r} is not one its validation read "
                f"searched ({grid!r})"
            )
        read_hashes = {TEST: {METHOD_HASH: test.results[METHOD_HASH]}}
        read_hashes[VAL] = {METHOD_HASH: validation.results[METHOD_HASH]}
    pulls = _pulls(importing, reading, corpus_folder, scoring, validation)
    revisions = sorted({(pull.arguments["repo"], pull.arguments["revision"]) for pull in pulls})

    steps = [step_of(importing, TREE, name, run, hashes) for name, run, hashes in training_steps]
    steps += [step_of(importing, TREE, "validation-read", validation, read_hashes.get(VAL, {}))]
    steps += [step_of(importing, TREE, "validation-pull", pull, {}) for pull in pulls]
    steps += [
        step_of(importing, TREE, "validation-scoring", scoring, scoring_hashes),
        step_of(importing, TREE, "freeze", freeze_run, table_hashes),
        step_of(importing, TREE, "test-read", test, read_hashes.get(TEST, {})),
        step_of(importing, TREE, "score", score_step, {}),
    ]
    names = {"grain": grain, "arm": arm.replace("/", "-"), "path": path, "cut": cut}
    held = {
        scored_object: _held(importing, reading, corpus_folder, wrote, scored_object, names)
        for scored_object in HELD_FILES
    }
    # a file of a read that was made again: the entry says so, and names the re-run
    from_rerun = sorted(
        scored_object
        for scored_object, (item, _) in held.items()
        if item.get("hashed") == reruns.FROM_A_RERUN
    )
    again = importing.rerun(corpus_folder, wrote) if from_rerun else None
    if again is not None:
        steps.append(reruns.step(*again))
    steps.sort(key=lambda step: step["started"])  # stable: equal starts keep the order above
    scores = {}
    for file_name, scored_object in SCORE_FILES[TREE].items():
        if scored_object is None:
            continue
        output = reading.json(cell_folder / file_name)
        scores[scored_object] = {
            "source": {
                "path": reading.path(cell_folder / file_name),
                "sha256": reading.files[reading.path(cell_folder / file_name)],
            },
            "output": output,
        }
    _agree(
        f"{what}: the score in annotate.json",
        annotate["score"],
        scores[structure.TYPE_LEVEL]["output"],
    )
    entry_conditions = {"settings": settings, "grain": grain, "data": conditions.WHOLE}
    if family == TRACE_FAMILY:
        test_read = {
            "cell": test.results["cells"][cell],
            "facts": {name: test.results[name] for name in TRACE_FACTS if name in test.results},
        }
    else:
        test_read = {
            "facts": _without_device(test.results["facts"][arm]),
            "inputs": test.results["inputs"][arm],
        }
    if family == EXTERNAL:
        test_read |= {name: test.results[name] for name in METHOD_FACTS}
    carried = {"annotate": unscored, "freeze_cell": freeze["cells"][cell], "test_read": test_read}
    if family == TRACE_FAMILY:
        carried["training_view"] = training_view
    if again is not None:
        carried["rerun"] = {"name": again[0]["name"], "wrote": again[1]["wrote"]}
    document = {
        "format": 0,
        "coordinates": {
            "scenario": SCENARIO,
            "entry": name,
            "benchmark": annotate["tool_version"],
            "rung": annotate["rung"],
            "variant": annotate["variant"],
            "seed": annotate["seed"],
            "split": TEST,
        },
        "conditions": entry_conditions,
        "conditions_digest": conditions.digest(entry_conditions),
        "imported_from": {
            "repository": importing.source.repository,
            "commit": importing.source.commit,
            "records": [],
        },
        "versions": {
            "adapter_version": 0,
            "harness": {
                "name": test.meta["tool"],
                "version": test.meta["tool_version"],
                "commit": test.meta["git_commit"]["sha"],
                "dirty": test.meta["git_commit"]["dirty"],
            },
            "benchmark_version": annotate["tool_version"],
            "dataset_revision": revisions[0][1] if len(revisions) == 1 else None,
        },
        "freeze": {
            "path": freeze_path,
            "commit": frozen["freeze"]["sha"],
            "time": freeze["frozen_at"],
            "cut": None if value is None else {"rule": CUT_RULE, "value": value},
            "chosen": chosen,
            "validation_settings": differs,
        },
        "test_read_started": test.meta["started"],
        "budget": {
            "planned": planned,
            "actual": {
                "amount": math.fsum(
                    run.meta["wall_clock_s"]
                    for run in (
                        *(run for _, run, _ in training_steps),
                        validation,
                        *pulls,
                        scoring,
                        freeze_run,
                        test,
                        score_step,
                    )
                ),
                "unit": "seconds",
            },
        },
        "compute": {key: test.meta[key] for key in COMPUTE},
        "steps": steps,
        "predictions": {scored_object: item for scored_object, (item, _) in held.items()},
        "scores": scores,
        "unscored": carried,
        "supersedes": None,
    }
    document["imported_from"]["records"] = reading.records()
    facts = {
        "cell": reading.path(cell_folder),
        "family": family,
        "results": results,
        "main_results": results == MAIN,  # a study family's entry sets no benchmarking conditions
        "held": {scored_object: file for scored_object, (_, file) in held.items()},
        "wrote": {
            scored_object: (again[1]["wrote"] if scored_object in from_rerun else wrote)
            + f"/{HELD_FILES[scored_object].format(**names)}"
            for scored_object in HELD_FILES
        },
        "from_rerun": from_rerun,
        "not_ruled_to_differ": sorted(set(differs) - set(importing.table["validation"]["differs"])),
        # the walk itself, for an entry of another scenario that states the same test read
        # (`sequence`): the files read, the read, and the runs whose time the entry spent
        "walk": {
            "reading": reading,
            "corpus_folder": corpus_folder,
            "test": test,
            "score": score_step,
            "spent": [
                *(run for _, run, _ in training_steps),
                validation,
                *pulls,
                scoring,
                freeze_run,
                test,
            ],
        },
    }
    return document, facts
