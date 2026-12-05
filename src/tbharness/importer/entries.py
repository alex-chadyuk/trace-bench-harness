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

Two families are written so far: the floors, in the main results and in every study family
that holds them, and the three external methods. A cell of another family is listed as not
imported, with that as its reason.

An external method searched one value on validation (the argument `settings`: a grid at the
validation read, the one frozen value at the test read). That value is the entry's chosen
value, in its freeze; the entry's unscored block says what the number means
(`setting_name`), and carries the fit's own record without the device it resolved to.

A freeze names each validation table it read by its folder and by the hash of its bytes.
Where the folder is the one a validation scoring recorded, that is the link. Where the
freeze ran on another machine over a copy, the folder is one no run wrote to, and the link
is the hash: the one validation scoring of the corpus whose table, among the held files,
has the bytes the freeze states. Such a step carries the hash (`val_table`).

The earlier harness kept its main results in one folder of its tree and each study family
in a folder beside it (`results`, `results-start`, ...). An entry of a study family is
written like any other: it sits at the same coordinates as the main result of its roster
entry and at other conditions, so neither supersedes the other. It sets no benchmarking
conditions.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .. import canon, conditions, manifest, select
from ..scenarios import structure
from . import classify, inventory
from . import index as indexing
from .source import ImportRefused

SCENARIO = structure.NAME
MAIN = "results"  # the folder of a tree that holds the main results
ANNOTATE = "annotate.json"
RUN = "run"
TEST, VAL = "test", "val"
# A landed score file's name, and the scored object it is the score of. A name with no
# object is a landed score that no entry carries yet.
SCORE_FILES = {
    "structure": {
        "score.json": structure.TYPE_LEVEL,
        "score-ranking.json": structure.RANKING,
        "seqscore.json": None,
    },
    "rootcause": {"score-rca.json": None, "score-trace.json": None},
}
# The earlier harness's file names for a cell's two prediction files, in the folder of its
# test read (`constants.PREDICTION_JSON_FMT`, `RANKING_JSON_FMT` there).
HELD_FILES = {
    structure.TYPE_LEVEL: "prediction-{grain}-{arm}-{path}-{cut}.json",
    structure.RANKING: "ranking-{grain}-{arm}-{path}.json",
}
REPLICA_FILE = ".tfvars"
FLOORS, EXTERNAL = "floors", "external"
FAMILIES = {"floor": FLOORS, "external": EXTERNAL}  # annotate's arm_class -> a written family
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
    """One import: its source, its classification, the exported tag, and the folder that
    holds prediction files of the earlier harness's runs, laid out as its work folders
    were."""

    def __init__(self, source, table, exported, held):
        self.source = source
        self.table = table
        self.exported = Path(exported)
        self.held = Path(held)
        self._runs = {}
        self._named = {}
        self._hashes = {}

    def tree(self, scenario):
        return self.exported / self.source.trees[scenario]

    def by_class(self, scenario, run):
        """A record's arguments by class. An argument the table does not name stops the
        import; so does a kept value that reads as a path or holds a private identifier."""
        found = {}
        for name, value in run.arguments.items():
            kind = classify.class_of(self.table, scenario, run.command, name)
            if kind is None:
                raise ImportRefused(
                    f"argument {name!r} of the {scenario} command {run.command!r} is not "
                    "classified; the import stops at an argument its table does not name"
                )
            if kind in classify.KEPT:
                fault = classify.value_fault(value)
                if fault:
                    raise ImportRefused(
                        f"argument {name!r} of the {scenario} command {run.command!r} is "
                        f"classified {kind!r} and its value {fault}"
                    )
            found.setdefault(kind, {})[name] = value
        return found

    def runs_writing(self, corpus_folder):
        """`{the folder a run wrote to, as it recorded it: [its record's folder]}` for every
        run record under one corpus's results."""
        if corpus_folder not in self._runs:
            found = {}
            for arguments in sorted(Path(corpus_folder).rglob(indexing.ARGUMENTS)):
                wrote = _json(arguments)["arguments"].get("output_folder")
                if isinstance(wrote, str):
                    found.setdefault(wrote.rstrip("/"), []).append(arguments.parent)
            self._runs[corpus_folder] = found
        return self._runs[corpus_folder]

    def named(self, corpus_folder):
        """The files the tracked manifests under one corpus's results name (`inventory.named`)."""
        if corpus_folder not in self._named:
            self._named[corpus_folder] = inventory.named(corpus_folder)
        return self._named[corpus_folder]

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
        wrote to its folder; otherwise the hash is, over the held tables of the corpus's
        validation scorings."""
        runs = self.runs_writing(corpus_folder)
        if str(Path(table).parent).rstrip("/") in runs:
            return self.run_writing(reading, corpus_folder, Path(table).parent, what), {}
        found = [
            folder
            for wrote, folders in sorted(runs.items())
            for folder in folders
            if isinstance(name := _json(folder / indexing.RESULTS).get(VAL_TABLE), str)
            and self.held_hash(wrote, name) == stated
        ]
        if len(found) != 1:
            raise NotImported(
                f"{what}: its freeze names a table in a folder no run of the corpus wrote to, "
                f"and {len(found)} validation scorings of the corpus hold a table with the hash "
                "the freeze states"
            )
        return reading.run(found[0]), {VAL_TABLE: stated}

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
    (scenario, the scored object it is the score of, or None)}`."""
    found = {}
    for scenario in sorted(importing.source.trees):
        names = SCORE_FILES.get(scenario, {})
        for path in sorted(importing.tree(scenario).rglob("*.json")):
            if path.name in names:
                found[path.relative_to(importing.exported).as_posix()] = (
                    scenario,
                    names[path.name],
                )
    return found


def place_of(importing, run):
    """Where a step ran, as format 0 says it: the replica its record names, off the cloud
    where the name is not a replica's file (the earlier harness's word for a local run), or
    that no replica was named."""
    named = importing.by_class(SCENARIO, run).get("place", {})
    if not named:
        return manifest.NO_REPLICA_NAMED
    (name,) = named.values()
    if not isinstance(name, str) or not name.endswith(REPLICA_FILE):
        return manifest.OFF_CLOUD
    place = f"replica:{name.removesuffix(REPLICA_FILE)}"
    if not manifest.is_place(place, imported=True):
        raise ImportRefused(f"the replica name {name!r} cannot be written as a place")
    return place


def step_of(importing, name, run, hashes):
    return {
        "step": name,
        "command": run.command,
        "place": place_of(importing, run),
        "started": run.meta["started"],
        "finished": run.meta["finished"],
        "harness_commit": run.meta["git_commit"]["sha"],
        "hashes": dict(hashes),
    }


def _grains(importing, run):
    """The grains a record names, as a list: one command of the earlier harness takes one
    grain, another a list of them."""
    named = importing.by_class(SCENARIO, run).get("grain", {}).values()
    return [grain for value in named for grain in (value if isinstance(value, list) else [value])]


def _agree(what, found, expected):
    if canon.canonical(found) != canon.canonical(expected):
        raise NotImported(f"{what}: {found!r} where the cell says {expected!r}")


def _cut_of(cut_arguments, cell):
    """The cut a method step applied to one cell, from its `<cell>=<value>` arguments."""
    values = []
    for items in cut_arguments.values():
        for item in items if isinstance(items, list) else [items]:
            key, _, value = str(item).rpartition("=")
            if key == cell:
                values.append(float(value))
    if len(values) != 1:
        raise NotImported(f"the test read names the cut of {cell} {len(values)} times")
    return values[0]


def _held(importing, reading, corpus_folder, wrote, scored_object, names):
    """One prediction file of a cell: `(what the entry says of it, its path among the held
    files or None)`. Where a tracked manifest of the earlier harness names the file, the
    entry carries the hash that harness recorded, held or not, and names the manifest among
    its source records. Otherwise a held file is hashed here. Its receipt is written when
    the entry lands, by the check of the staged copy."""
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
        return {"held": False, "reason": "not among the files held at the import"}, None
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
    tree = importing.tree(SCENARIO)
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
    if annotate["budget"] is not None:
        raise NotImported(f"{what}: states a budget, which the import does not write yet")

    # the score step, and the test read it says it read
    score_step = reading.run(cell_folder / RUN)
    wrote = score_step.arguments["run_dir"]
    test = importing.run_writing(reading, corpus_folder, wrote, f"{what}: the test read")
    given = importing.by_class(SCENARIO, test)
    coordinates = given.get("coordinate", {})
    _agree(f"{what}: the test read's split", coordinates.get("split"), TEST)
    _agree(f"{what}: the test read's seed", coordinates.get("seed"), annotate["seed"])
    _agree(f"{what}: the test read's rung", coordinates.get("rung"), annotate["rung"])
    _agree(f"{what}: the test read's grain", _grains(importing, test), [grain])
    if arm not in given.get("entry", {}).get("arms", []):
        raise NotImported(f"{what}: the test read does not name the arm {arm}")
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
    _agree(f"{what}: the cut in the freeze", float(freeze["cells"][cell]["tau"]), value)
    _agree(f"{what}: the cut in annotate.json", float(frozen["tau"]), value)
    _agree(
        f"{what}: the freeze's commit at the test read", test.results["freeze"], frozen["freeze"]
    )
    if family == EXTERNAL:
        slots = {
            "the freeze": freeze["cells"][cell].get(SEARCHED_SLOT),
            "annotate.json": frozen.get(SEARCHED_SLOT),
        }
        searched = _searched(what, chosen, slots)

    # the validation steps the freeze names: its own run, then each table's sweep and read
    wrote_it = [
        folder
        for folders in importing.runs_writing(corpus_folder).values()
        for folder in folders
        if _json(folder / indexing.ARGUMENTS)["command"] == "freeze"
        and _json(folder / indexing.RESULTS).get("freeze") == freeze_path
    ]
    if len(wrote_it) != 1:
        raise NotImported(f"{what}: {len(wrote_it)} freeze runs of the corpus wrote {freeze_path}")
    freeze_run = reading.run(wrote_it[0])
    tables = importing.by_class(SCENARIO, freeze_run)["provenance"]["val_tables"]
    if len(tables) != len(freeze["val_tables"]):
        raise NotImported(f"{what}: the freeze names {len(tables)} validation tables")
    table_hashes = {
        f"val_tables[{index}]": table["sha256"] for index, table in enumerate(freeze["val_tables"])
    }
    scoring, scoring_hashes, validation = None, {}, None
    for table, stated in zip(tables, freeze["val_tables"], strict=True):
        sweep, linked = importing.validation_scoring(
            reading, corpus_folder, table, stated["sha256"], f"{what}: the validation scoring"
        )
        if grain in _grains(importing, sweep):
            scoring, scoring_hashes = sweep, linked
            validation = importing.run_writing(
                reading,
                corpus_folder,
                sweep.arguments["sweep_dir"],
                f"{what}: the validation read",
            )
    if scoring is None:
        raise NotImported(f"{what}: no validation table of its freeze is at the grain {grain}")
    read_on_validation = importing.by_class(SCENARIO, validation)
    _agree(f"{what}: the validation read's split", read_on_validation["coordinate"]["split"], VAL)
    # An entry's grain is the grain of its test read (owner's ruling, 2026-12-04), and its
    # cut was chosen at that grain: the validation read was made at it, as its scoring was.
    if grain not in _grains(importing, validation):
        raise NotImported(
            f"{what}: the validation read's grain: {_grains(importing, validation)!r} where "
            f"the test read was made at {grain!r}"
        )
    validation_settings = dict(sorted(read_on_validation.get("setting", {}).items()))
    differs = differing(validation_settings, settings)
    read_hashes = {}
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
    # the truth the validation scoring read: the pulls recorded beside it
    pulls = [
        reading.run(folder)
        for folder in sorted(scoring.folder.parent.parent.glob(f"*/{RUN}"))
        if _json(folder / indexing.ARGUMENTS)["command"] == "pull"
    ]
    revisions = sorted({(pull.arguments["repo"], pull.arguments["revision"]) for pull in pulls})

    steps = [step_of(importing, "validation-read", validation, read_hashes.get(VAL, {}))]
    steps += [step_of(importing, "validation-pull", pull, {}) for pull in pulls]
    steps += [
        step_of(importing, "validation-scoring", scoring, scoring_hashes),
        step_of(importing, "freeze", freeze_run, table_hashes),
        step_of(importing, "test-read", test, read_hashes.get(TEST, {})),
        step_of(importing, "score", score_step, {}),
    ]
    steps.sort(key=lambda step: step["started"])  # stable: equal starts keep the order above
    names = {"grain": grain, "arm": arm.replace("/", "-"), "path": path, "cut": cut}
    held = {
        scored_object: _held(importing, reading, corpus_folder, wrote, scored_object, names)
        for scored_object in HELD_FILES
    }
    scores = {}
    for file_name, scored_object in SCORE_FILES[SCENARIO].items():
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
    test_read = {
        "facts": _without_device(test.results["facts"][arm]),
        "inputs": test.results["inputs"][arm],
    }
    if family == EXTERNAL:
        test_read |= {name: test.results[name] for name in METHOD_FACTS}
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
            "cut": {"rule": CUT_RULE, "value": value},
            "chosen": chosen,
            "validation_settings": differs,
        },
        "test_read_started": test.meta["started"],
        "budget": {
            "planned": "no budget stated",
            "actual": {
                "amount": math.fsum(
                    run.meta["wall_clock_s"]
                    for run in (validation, *pulls, scoring, freeze_run, test, score_step)
                ),
                "unit": "seconds",
            },
        },
        "compute": {key: test.meta[key] for key in COMPUTE},
        "steps": steps,
        "predictions": {scored_object: item for scored_object, (item, _) in held.items()},
        "scores": scores,
        "unscored": {
            "annotate": unscored,
            "freeze_cell": freeze["cells"][cell],
            "test_read": test_read,
        },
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
            scored_object: f"{str(wrote).rstrip('/')}/{HELD_FILES[scored_object].format(**names)}"
            for scored_object in HELD_FILES
        },
        "not_ruled_to_differ": sorted(set(differs) - set(importing.table["validation"]["differs"])),
    }
    return document, facts
