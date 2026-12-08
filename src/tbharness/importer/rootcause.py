"""From the earlier harness's landed root-cause configurations to format-0 entries (plan D7).

A landed configuration is a folder that holds a score file: one roster entry on one axis at
one set of settings, on one corpus. An axis of the earlier tree is a scenario here
(`rootcause-case`, `rootcause-trace`, `rootcause-servicegraph`): an entry's scenario comes
from its score command, and the tree only says where its records were found. The targets table (`targets`) names every one of them
and says which roster entry it is, on which axis, with which settings, and whether it is the
entry's target. `entry` walks from a configuration's score file to the records it came from
and writes one format-0 entry.

Every link is a hash a tracked file states. A score record states the SHA-256 of the rank
record it scored, of the ranking it wrote beside its score, and of the score file; a rank
record states the SHA-256 of the export record it read. Each record also names the folder of
the one before it, but as a path on the machine that ran it, absolute in half of the tree,
so the folder is not the link here: the one record of the corpus with the stated hash is.

One family is written: **the published methods and the rule control at the case level**, each
with the one configuration it landed, at values the earlier code fixes. Such a result chose
nothing on validation and the earlier harness wrote no freeze for it: its entry states
`freeze: null` (owner's ruling, 2026-12-05). A configuration of another family is listed as
not imported, with that as its reason.

The grain of a root-cause entry is the targets table's (owner's ruling, 2026-12-05):
`time-series` for an entry that reads the series the export bins requests into, `request`
for one that reads traces. The export's bin width is a setting of every `time-series` entry
(`bin_width_s`): the earlier harness fixed one width a rung, by a rule it registered before
its first run, and the result depends on it.

A root-cause prediction is tracked: the earlier score step wrote `ranking.json`, the ranking
keyed by case, beside the score file, and recorded its hash. So an entry's prediction carries
a hash the earlier harness recorded, and the file is in the exported tag.

Nothing reaches an entry unnamed. Every argument of every record read is looked up in the
classification, and every field of a rank record, a score record and an export record is in
one of the lists below: carried in the entry's unscored block, or accounted for elsewhere. A
field in neither stops the import.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

from .. import canon, conditions
from . import entries as writing
from . import index as indexing
from . import inventory, targets
from .source import ImportRefused

TREE = targets.TREE  # the earlier tree: where a record is found, and its classification's key
# The scenario of an entry, and its one scored object (plan D6), by the axis of the targets
# table: the axis is the score command, which says what a result is scored against.
SCENARIOS = targets.SCENARIOS
OBJECTS = targets.OBJECTS
CASE_LEVEL = OBJECTS["case"]
RANKING = "ranking.json"  # the ranking keyed by case, tracked beside a case-level score file
TEST = "test"
SCORE, RANK, EXPORT, PULL = "score-rca", "rank", "export", "pull"
PUBLISHED = "published"
BIN_WIDTH = "bin_width_s"  # the setting; the export record calls it `width_s`
# A control that ranks: a roster entry like any other, with benchmarking conditions of its
# own, whose row stands in a reference block beside the methods' block by what kind of entry
# it is (owner's ruling, 2026-12-06).
CONTROL = "control/"
# The settings a control must share with the methods it is shown beside, where both state
# them: the export's bin, and which traces of a case are read and how many.
SHARED_WITH_METHODS = (BIN_WIDTH, "select", "cap")
AGGREGATION = "aggregation"  # a score record states one where a case has several rankings
NOT_WRITTEN = "family not imported yet: "
GRAPH_AXIS = f"{NOT_WRITTEN}the graph axis"
TRACE_READERS = (
    f"{NOT_WRITTEN}the arms that read traces at the settings of an axis (the sample-graph "
    "arms and the earliest-error control)"
)
# What becomes of each field of a rank record's results.
RANK_UNSCORED = (
    "code",
    "failures_by_reason",
    "misses_by_reason",
    "n_cases",
    "n_empty_rankings",
    "n_failed_runs",
    "n_filled_cells",
    "n_metrics_lt_min_pre",
    "n_runs_per_case",
    "n_unranked_cases",
    "ranking_file",
)
RANK_ELSEWHERE = (
    "arm",  # the entry's name
    "cases",  # per-case diagnostics: in the tracked record, named among the sources
    "corpus_id",
    "device",  # where it ran: never in an entry
    "export_record_sha256",  # the link to the export, on the step
    "pinned_environment",  # a package listing with build paths: in the tracked record
    "ranking_sha256",  # on the step
    "rung",
    "series",  # names the entry
    "stage",
    "staging",  # carried by its plain fields, below
    "status",
    "training_wall_clock_s",
    "wall_clock_s",
    "workers",
)
# ... of a score record's results.
SCORE_UNSCORED = (
    AGGREGATION,
    "change_points",
    "n_cases_root_in_tie_group",
    "n_failed_runs",
    "n_missing",
    "n_unranked_cases",
    "root_tie_groups",
)
SCORE_ELSEWHERE = (
    "arm",
    "bootstrap",  # the score file's
    "corpus_id",
    "graph_sha256",  # on the step
    "metrics",  # the score file's
    "random",  # the score file's
    "rank_record_sha256",  # the link to the rank record, on the step
    "ranking_sha256",  # the prediction's hash
    "rung",
    "score_rca_sha256",  # the score file's hash
    "series",
    "stage",
    "status",
)
# ... and of what an export record says of the export.
EXPORT_UNSCORED = (
    "config_hash",
    "extras",
    "labels_fields_read",
    "labels_not_read",
    "metrics",
    "rule",
    "shard_s",
    "window_s",
)
EXPORT_ELSEWHERE = (
    "cases",  # per case, with the label fields the export read: in the tracked record
    "corpus_dir_name",
    "corpus_start_unix",
    "corpus_tool_version",  # the benchmark version
    "inputs",
    "instance",
    "n_5xx",
    "n_access_lines",
    "n_bins",
    "n_healthz_dropped",
    "n_lines",
    "n_rows_binned",
    "n_rows_outside_window",
    "n_status_0",
    "rung",
    "services",
    "spans",
    "topology",
    "width_s",  # the bin width: a setting of an entry that reads the series
)
# How a rank record says its rung followed the one below. The ledger's own entry, where the
# record embeds it, is a note of the earlier harness and stays in the tracked record.
STAGING_UNSCORED = ("form", "path", "previous_rung", "results_sha256", "rung")
STAGING_ELSEWHERE = ("entry",)
STEP_HASHES = {
    "test-read": ("export_record_sha256", "ranking_sha256"),
    "score": ("rank_record_sha256", "ranking_sha256", "score_rca_sha256", "graph_sha256"),
}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _carried(found, unscored, elsewhere, what):
    unknown = sorted(set(found) - set(unscored) - set(elsewhere))
    if unknown:
        raise ImportRefused(
            f"{what} holds the field(s) {unknown}, which the import does not know; nothing "
            "reaches an entry unnamed"
        )
    return {field: found[field] for field in unscored if field in found}


def is_control(name):
    """Whether a roster entry is a control: a baseline that ranks, shown in the reference
    block of a table and not among the benchmarked methods."""
    return name.startswith(CONTROL)


def family_of(row, axis, item):
    """The family a landed configuration belongs to, or why none is written for it yet."""
    if axis == "case" and not item["settings"] and "trace" not in row:
        return PUBLISHED
    raise writing.NotImported(GRAPH_AXIS if axis == "graph" else TRACE_READERS)


def configurations(importing):
    """Every landed configuration of the exported root-cause tree, by the targets table:
    `[(the roster entry's row, its axis, the configuration, its score file)]`, sorted. The
    table is held against the tree first (`targets.check`), so a landed score file it does
    not name, or a folder it names that is landed nowhere, stops the import."""
    tree = importing.tree(TREE)
    targets.check(importing.targets_table, importing.table, tree)
    listed, landed = targets.configurations(importing.targets_table), targets.landed(tree)
    return [
        (row, axis, item, file)
        for (_, axis, _), (row, item) in sorted(listed.items(), key=lambda found: found[0])
        for file in sorted(landed[(row["arm"], axis, item["folder"])])
    ]


def _record(importing, reading, corpus_folder, command, digest, what):
    """The one record of a corpus, of one command, whose `results.json` has the SHA-256 that
    another record states for it."""
    found = [
        folder
        for folder, recorded, _ in importing.records(corpus_folder)
        if recorded == command and importing.results_hash(folder) == digest
    ]
    if len(found) != 1:
        raise writing.NotImported(
            f"{what}: {len(found)} {command} records of the corpus have the hash it states"
        )
    return reading.run(found[0])


def entry(importing, row, axis, item, score_file):
    """The format-0 entry of one landed configuration, with what the checks need beside it:
    `(document, facts)`. Raises `NotImported`, with the reason, for a configuration that is
    not imported."""
    tree = importing.tree(TREE)
    reading = writing.Reading(importing.exported)
    folder = score_file.parent
    what = reading.path(score_file)
    family = family_of(row, axis, item)
    scored_object = OBJECTS[axis]
    results, rung, variant, seed_folder = score_file.relative_to(tree).parts[:4]
    corpus = f"{rung}/{variant}/{seed_folder}"
    corpus_folder = tree / results / corpus
    seed = int(seed_folder.removeprefix("seed="))

    # the score step, and what it states of its files
    score_step = reading.run(folder / writing.RUN)
    if score_step.command != SCORE:
        raise writing.NotImported(f"{what}: its score record is of {score_step.command!r}")
    scored = score_step.results
    output = reading.json(score_file)
    writing._agree(f"{what}: the corpus of its score record", scored["corpus_id"], corpus)
    writing._agree(
        f"{what}: the hash its score record states", scored["score_rca_sha256"], _sha(score_file)
    )
    for field in ("metrics", "bootstrap", "random"):
        writing._agree(f"{what}: {field} in its score record", scored[field], output[field])
    ranking = folder / RANKING
    if not ranking.is_file():
        raise writing.NotImported(f"{what}: no {RANKING} beside it among the tag's tracked files")
    writing._agree(
        f"{what}: the hash of the ranking beside it", _sha(ranking), scored["ranking_sha256"]
    )

    # the rank record the score step states the hash of: the entry's test read
    rank = _record(
        importing,
        reading,
        corpus_folder,
        RANK,
        scored["rank_record_sha256"],
        f"{what}: the rank record",
    )
    ranked = rank.results
    given = importing.by_class(TREE, rank)
    writing._agree(f"{what}: the corpus of its rank record", ranked["corpus_id"], corpus)
    writing._agree(f"{what}: the arm of its rank record", ranked["arm"], scored["arm"])
    writing._agree(f"{what}: the arm's folder", ranked["arm"].replace("/", "-"), row["arm"])
    coordinates = given.get("coordinate", {})
    writing._agree(f"{what}: the rank record's rung", coordinates.get("rung"), rung)
    for name, value in sorted(row.get("names", {}).items()):
        writing._agree(
            f"{what}: {name} at the rank record", given.get("entry", {}).get(name), value
        )
    writing._agree(
        f"{what}: the settings of its rank record", given.get("setting", {}), item["settings"]
    )
    for kind in ("chosen", "cut", "freeze", "sweep"):
        if given.get(kind):
            raise writing.NotImported(
                f"{what}: its rank record carries {sorted(given[kind])}, which an entry that "
                "chose nothing on validation does not"
            )

    # the export the rank record states the hash of
    export = _record(
        importing,
        reading,
        corpus_folder,
        EXPORT,
        ranked["export_record_sha256"],
        f"{what}: the export",
    )
    exporter = export.results["exporter"]
    writing._agree(f"{what}: the corpus of its export", export.results["corpus_id"], corpus)
    writing._agree(f"{what}: the rung of its export", exporter["rung"], rung)
    exported = _carried(exporter, EXPORT_UNSCORED, EXPORT_ELSEWHERE, f"{what}: its export record")
    settings = dict(item["settings"])
    if row["grain"] == targets.TIME_SERIES:
        settings[BIN_WIDTH] = exporter["width_s"]
    settings = dict(sorted(settings.items()))

    # every fetch of the corpus the tag records states one dataset revision, or none is given
    revisions = set()
    for record, command, _ in importing.records(corpus_folder):
        if command == PULL:
            fetched = reading.json(record / indexing.ARGUMENTS)["arguments"]
            revisions.add((fetched["repo"], fetched["revision"]))
    revisions = sorted(revisions)
    steps = [
        writing.step_of(importing, TREE, "export", export, {}),
        writing.step_of(
            importing,
            TREE,
            "test-read",
            rank,
            {name: ranked[name] for name in STEP_HASHES["test-read"]},
        ),
        writing.step_of(
            importing,
            TREE,
            "score",
            score_step,
            {name: scored[name] for name in STEP_HASHES["score"] if name in scored},
        ),
    ]
    steps.sort(key=lambda step: step["started"])  # stable: equal starts keep the order above
    entry_conditions = {"settings": settings, "grain": row["grain"], "data": conditions.WHOLE}
    document = {
        "format": 0,
        "coordinates": {
            "scenario": SCENARIOS[axis],
            "entry": row["name"],
            "benchmark": exporter["corpus_tool_version"],
            "rung": rung,
            "variant": variant,
            "seed": seed,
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
                "name": rank.meta["tool"],
                "version": rank.meta["tool_version"],
                "commit": rank.meta["git_commit"]["sha"],
                "dirty": rank.meta["git_commit"]["dirty"],
            },
            "benchmark_version": exporter["corpus_tool_version"],
            "dataset_revision": revisions[0][1] if len(revisions) == 1 else None,
        },
        "freeze": None,
        "test_read_started": rank.meta["started"],
        "budget": {
            "planned": "no budget stated",
            "actual": {
                "amount": math.fsum(run.meta["wall_clock_s"] for run in (export, rank, score_step)),
                "unit": "seconds",
            },
        },
        "compute": {key: rank.meta[key] for key in writing.COMPUTE},
        "steps": steps,
        "predictions": {
            scored_object: {
                "hash": canon.PREFIX + scored["ranking_sha256"],
                "bytes": ranking.stat().st_size,
                "hashed": inventory.BY_THE_PREDECESSOR,
            }
        },
        "scores": {
            scored_object: {
                "source": {"path": what, "sha256": reading.files[what]},
                "output": output,
            }
        },
        "unscored": {
            "rank": _carried(ranked, RANK_UNSCORED, RANK_ELSEWHERE, f"{what}: its rank record")
            | {
                "staging": _carried(
                    ranked["staging"],
                    STAGING_UNSCORED,
                    STAGING_ELSEWHERE,
                    f"{what}: the staging of its rank record",
                )
            },
            "score": _carried(scored, SCORE_UNSCORED, SCORE_ELSEWHERE, f"{what}: its score record"),
            "export": exported,
        },
        "supersedes": None,
    }
    document["imported_from"]["records"] = reading.records()
    is_target = item["is"] == targets.TARGET
    facts = {
        "cell": reading.path(folder),
        "family": family,
        "results": results if is_target else f"{results}: {item['folder']}",
        # a control declares benchmarking conditions like any roster entry; what keeps its
        # row out of the methods' block is the kind of entry it is, not a missing declaration
        "main_results": is_target,
        "held": {scored_object: ranking},
        "wrote": {scored_object: reading.path(ranking)},
        "from_rerun": [],
        "not_ruled_to_differ": [],
    }
    return document, facts


def call(document, scored_object, file):
    """`(the scoring program's call, its arguments)` that scores one landed prediction again:
    the benchmark's own ranking scorer, or the run-averaged one where the score record
    states an aggregation over a case's runs."""
    if scored_object != CASE_LEVEL:
        raise ImportRefused(f"no call scores a {scored_object} prediction of root cause again yet")
    output = document["scores"][scored_object]["output"]
    averaged = AGGREGATION in document["unscored"]["score"]
    return "run_averaged" if averaged else "score_rca", {
        "prediction": Path(file).name,
        "keys": "case_id",
        "bootstrap_b": output["bootstrap"]["b"],
        "bootstrap_seed": output["bootstrap"]["seed"],
    }
