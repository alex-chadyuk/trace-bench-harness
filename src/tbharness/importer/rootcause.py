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

Two families are written at the case level (the scenario `rootcause-case`), and the second
of them per failed trace too (`rootcause-trace`).

**The published methods and the rule control,** each with the one configuration it landed,
at values the earlier code fixes. Such a result chose nothing on validation and the earlier
harness wrote no freeze for it: its entry states `freeze: null` (owner's ruling,
2026-12-05).

**The arms that read traces:** the seven sample-graph arms and the earliest-error control,
each with every configuration the targets table names for it (a reading, with or without
the subtraction of the ranking before the fault). A sample-graph arm is two roster entries,
one a reading (owner's ruling, 2026-12-17): `rca/<arm>` reads the services upstream of a
failed position with that position's own (`upstream-closure`, the earlier harness's `hop0`),
and `rca/<arm>/source` the failed positions with no failed parent (`source`). The third
reading, the upstream services alone (`upstream-only`, the earlier `hop1`), is not migrated:
its configurations are listed as not imported with that reason. An entry states its reading
by the name here; a folder of the tag, a row of a carried score file and a field of a
carried record keep the earlier harness's name. A sample-graph arm reads a trained model
through a cell of the structure tree: its rank record names that cell and states the hash
of the freeze file that fixed the cell's values and cut. The entry's freeze is therefore
the freeze of that cell's type-level entry, found by the hash, and the entry states the
cell's training, validation and freeze steps before its own export, rank and score steps.
A subtracted ranking names, by hash, the rank record of the ranking before the fault; that
run is a step of the entry. The earliest-error control reads no model and has no freeze.
An entry's conditions are the settings the targets table gives its configuration; the cell
it reads, and that cell's conditions digest, are in its unscored block.

**The same arms, per failed trace.** One run of an arm ranks every failed trace of a case
under every reading, and one score file holds the readings as rows beside the rows the
scorer computed with no run of the arm. An entry is one roster entry at its target's
conditions, with the score file as its score; its number is the row of its reading, which
the unscored block names (`row`). So the two roster entries of an arm carry one score file
and one prediction, each naming its own row: the targets table says which entry's file it
is and which entry shares it (`shares`), the sharing entry is written from the same records
in the same words, and the check `shared scores` holds the two to that. The block also
names the row of the arm's other migrated reading (`other_readings`), which is that other
entry's number, and the row the landed score record summarised (`score_record_row`). The
rows of the reading that is not migrated (the arm's own, and the two the scorer computed
under that reading with no run of the arm) are taken out of the carried score by name and
listed in the unscored block (`deprecated`); for the first two arms the row the score
record summarised is one of them, and the entry says so by naming it. The links are those
of the case level (the score record
states the hash of the rank record, the rank record that of the export and of the freeze).
The prediction is the per-trace ranking, which the tag does not track: the score record
states its hash and nothing states its size, so the file is read among the held files, in
the folder the rank run recorded writing to, and a configuration whose file is not held is
not walked.

**The service graph of CausalRCA** (`rootcause-servicegraph`). The method learns a graph
over services for every case; the earlier case-level score step collected them in a file
beside the ranking (`graph.json`) and recorded its hash, and a later step scored that file
as a service graph at a cut. So the prediction is tracked, and the test read is the rank
run of the series' case-level entry: the entry is built on that entry, states its export
and its test read in the same words, and the two are tied by the read as it was recorded
(the check `shared reads`). The case-level score step wrote the prediction, so it is a step
here too, under a name of its own.

The cut was chosen once a rung and series, on the corpus of seed 0, over a grid of
candidate values, and written to a freeze file, which the test scorings of seeds 1 to 4
name by path and hash (owner's ruling, 2026-12-05: an entry for each of those; a scoring
of seed 0 is a validation scoring, a step of the freeze, listed as not imported with that
reason). The links are hashes: the score record states the hash of the case-level score
record of its series, which states the hash of the graph file; the score file states the
hash of the freeze file; the freeze run's record states that hash too; and the freeze file
states the hash of the validation scoring's record. The freeze file states no time: the
freeze's time is the end of the freeze run. That run came after the method's run on the
test corpus and before the scoring that applied the cut, so the entry's cut says that the
score step applied it, and its freeze is held to be earlier than that step (owner's
ruling, 2026-12-09). The steps of the validation corpus, from its export to the freeze,
are steps of the entry under `validation-` names, and the unscored block names the corpus
the cut was chosen on. That corpus has no test scoring, so a cell has four seeds: it is
exploratory by the PRD's rule, and the entry says so.

A configuration of another family is listed as not imported, with that as its reason.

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

import copy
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
PER_TRACE = OBJECTS["trace"]
RANKING = "ranking.json"  # the ranking keyed by case, tracked beside a case-level score file
TEST = "test"
EXPORT, PULL = "export", "pull"
# By axis: the score command and the rank command, and how a score record names the hash of
# its score file and of the prediction it scored.
SCORE = {"case": "score-rca", "trace": "score-trace", "graph": "graph-axis"}
RANK = {"case": "rank", "trace": "rank-trace"}
SCORE_FILE_HASH = {"case": "score_rca_sha256", "trace": "score_trace_sha256"}
PREDICTION_HASH = {"case": "ranking_sha256", "trace": "ranking_trace_sha256"}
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
TRACE_CASE = "arms that read traces"  # the family, at the case level
TRACE_AXIS = "arms that read traces, per failed trace"  # the same roster entries, per trace
NOT_HELD = (
    "its per-trace ranking is not among the held files: the earlier harness recorded the "
    "file's hash and not its size, so the file itself has to be held"
)
SERVICE_GRAPH = "the service graph"  # the family of CausalRCA's graph axis
GRAPH = OBJECTS["graph"]
GRAPH_FILE = "graph.json"  # each case's learned graph, tracked beside the case-level score
GRAPH_FREEZE = "graph-freeze"  # the command that wrote a freeze of the graph axis
# A scoring of the graph axis on the validation split: a step of the freeze that the test
# scorings of its rung and series name, and no result (owner's ruling, 2026-12-05).
VALIDATION_SCORING = (
    "a validation scoring of the service graph: a step of the freeze its rung's test "
    "scorings name, and no result (owner's ruling, 2026-12-05)"
)
# The reading that is not migrated, by its name here (owner's ruling, 2026-12-17): no entry
# is written at it, and no carried score holds a row of it.
NOT_MIGRATED_READING = "upstream-only"
NOT_MIGRATED = (
    "a configuration under the reading upstream-only (the earlier harness's hop1), which "
    "is not migrated (owner's ruling, 2026-12-17)"
)
ROW_NOT_MIGRATED = (
    "a row under the reading upstream-only (the earlier harness's hop1), which is not "
    "migrated: the arm's own row under it, or one the scorer computed under it with no run "
    "of the arm (owner's ruling, 2026-12-17)"
)
# A reason that is no fault of the writer: such a score file is listed and not counted.
NO_RESULT = (VALIDATION_SCORING, NOT_MIGRATED)
READING = targets.READING
SHARES = targets.SHARES
# What a cell of the service graph says of its seeds: the PRD asks five of a published number.
EXPLORATORY = (
    "the cut was chosen on one of the rung's five corpora, which has no test scoring: the "
    "cell has four seeds at most, fewer than the five a published number needs"
)
# What becomes of each field of a graph-axis score record's results: all of it is the score
# file's, or a hash on the step.
GRAPH_SCORE_UNSCORED = ()
GRAPH_SCORE_ELSEWHERE = (
    "arm",
    "corpus_id",
    "floor_topology",  # the score file's: a reference row, which the scorer computed
    "mean_over_cases",  # the score file's
    "rung",
    "score_record_sha256",  # the link to the case-level score record, on the step
    "score_service_sha256",  # the score file's hash
    "series",
    "split",
    "stage",
    "status",
)
# ... of the freeze file of the graph axis.
GRAPH_FREEZE_UNSCORED = (
    "at_grid_edge",
    "grid",
    "mean_f1_by_tau",
    "schema",
    "val_mean_f1",
    "validation_corpus",
)
GRAPH_FREEZE_ELSEWHERE = (
    "arm",
    "rule",  # the cut's rule, in the freeze
    "rung",
    "series",
    "tau",  # the cut's value, in the freeze
    "val_read_sha256",  # the link to the validation scoring, on the step
)
# ... and of the freeze run's results: all of it is the freeze file's, or its hash.
GRAPH_FREEZE_RUN_ELSEWHERE = (
    "freeze",
    "freeze_sha256",
    "rung",
    "series",
    "stage",
    "status",
    "tau",
    "val_mean_f1",
)
# How a step of the validation corpus's case-level entry is named in a service-graph entry.
VALIDATION_STEPS = {
    "export": "validation-export",
    "test-read": "validation-read",
    "score": "validation-case-level-score",
}
CASE_LEVEL_SCORE = "case-level-score"  # the step that wrote the graph file
ARM_ROW = "arm"  # the mode of a row of a per-trace score file that is a reading of its arm
# The reading whose row an earlier per-trace score record summarised (its random level and its
# counts) where the record names no primary reading, by the earlier harness's name: the
# earlier scoring step of that time took the `hop1` row. The entry's number is the row of
# its own reading all the same, and the entry says which row the record summarised. That
# row is of the reading that is not migrated, and is not carried.
SUMMARISED_BEFORE_PRIMARY = "hop1"
PRE = "pre_record"  # how a subtracted ranking names the ranking before the fault
CHOSEN_IN = "structure-population"  # where a sample-graph arm's values and cut were chosen
# The steps of a structure cell's entry that an arm reading that cell's model states too.
CELL_STEPS = ("prepare", "training", "validation-read", "validation-pull", "validation-scoring")
CELL_STEPS += ("freeze",)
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
    # ... and of an arm that reads traces
    "layout",  # the values of the cell it reads, where the record restates them
    "max_len",
    "n_cases_no_pre",
    "n_rows_read",
    "n_traces_probed",
    "n_traces_window",
    "nonok_outcomes",
    "pre_starts",
    "runner_reused",  # whether the probe's work files were another configuration's
    "work_files_sha256",
    # ... and of a per-trace ranking
    "n_nonok_folded",
    "n_skipped_short",
    "n_traces_candidates",
    "readings",  # the readings the ranking file holds for every trace
)
RANK_ELSEWHERE = (
    "axis",  # the scenario
    "cap",  # a setting
    "freeze",  # the entry's freeze, by the hash on the step; its path is a local one
    "model_dir",  # a local path: the model is named by its hash, on the step
    "phase",  # names the step
    PRE,  # the link to the ranking before the fault, on the step
    "probe_arms",  # the arms one probe served: names entries
    "reading",  # a setting
    "runner",  # carried by its plain fields, below
    "seed",
    "select",  # a setting
    "subtract",  # a setting
    "arm",  # the entry's name
    "cases",  # per-case diagnostics: in the tracked record, named among the sources
    "corpus_id",
    "device",  # where it ran: never in an entry
    "export_record_sha256",  # the link to the export, on the step
    "pinned_environment",  # a package listing with build paths: in the tracked record
    "ranking_sha256",  # on the step
    "rung",
    "series",  # names the entry
    "services",  # the export's service names: in the tracked record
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
# ... of a per-trace score record's results. Its `metrics`, `random` and `counts` are the
# score file's: every row's metrics, and the other two of the record's primary row.
SCORE_TRACE_UNSCORED = (
    "c",  # the context positions before the window the scorer read a trace through
    "max_len",
    "n_cases",
    "n_traces",
    "primary_reading",
    "readings",
    "rows_mode",  # whether the scorer wrote every row of the axis or the arm's alone
    "score_trace_traces_file",  # the per-trace rows, which the tag does not track
)
SCORE_TRACE_ELSEWHERE = (
    "arm",
    "axis",
    "cap",  # a setting
    "corpus_id",
    "counts",  # the score file's
    "device",  # where the rank step ran: never in an entry
    "metrics",  # the score file's
    "random",  # the score file's
    "rank_record_sha256",  # the link to the rank record, on the step
    "ranking_trace_sha256",  # the prediction's hash
    "rows",  # the score file's row names
    "rung",
    "score_trace_sha256",  # the score file's hash
    "score_trace_traces_sha256",  # on the step
    "seed",
    "select",  # a setting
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
# What a sample-graph arm's probe says of itself, in its rank record.
RUNNER_UNSCORED = (
    "N",
    "c",
    "cell",
    "cells",
    "column",
    "g",
    "max_len",
    "n_rows_read",
    "n_traces_candidates",
    "n_traces_probed",
    "n_traces_window",
    "noise",
    "path",
    "probe",
    "seed_stream",
    "seq2cause_version",
    "tau",
    "taus",
    "tok_pos",
    "vocab_size",
)
RUNNER_ELSEWHERE = (
    "arm",
    "cap",
    "corpus_id",
    "device",  # where it ran: never in an entry
    "freeze_corpus_id",
    "freeze_sha256",  # on the step
    "machine",
    "model_sha256",  # on the step
    "numpy",
    "phase",
    "probe_wall_clock_s",
    "python",
    "seed",
    "select",
    "seq2cause_file",  # a local path
    "seq2causebench_commit",
    "seq2causebench_file",  # a local path
    "torch",
    "wall_clock_s",
)
STAGING_ELSEWHERE = ("entry",)
STEP_HASHES = {
    "case": {
        "test-read": ("export_record_sha256", "ranking_sha256"),
        "score": ("rank_record_sha256", "ranking_sha256", "score_rca_sha256", "graph_sha256"),
    },
    "trace": {
        "test-read": ("export_record_sha256", "ranking_sha256"),
        "score": ("rank_record_sha256", "ranking_trace_sha256", "score_trace_sha256")
        + ("score_trace_traces_sha256",),
    },
}
SCORE_FIELDS = {
    "case": (SCORE_UNSCORED, SCORE_ELSEWHERE),
    "trace": (SCORE_TRACE_UNSCORED, SCORE_TRACE_ELSEWHERE),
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
    if axis == "case":
        return PUBLISHED if not item["settings"] and "trace" not in row else TRACE_CASE
    if axis == "trace":
        return TRACE_AXIS
    return SERVICE_GRAPH


def _target_row(what, scored, output, item, table):
    """The row of a per-trace score file that is its entry's number, with what the entry
    says of the file's other rows: `(the row, {another migrated reading of the arm: its
    row}, the row the score record summarised, the rows that are not carried)`. The entry's
    row is that of the reading the targets table gives the configuration, or, for an arm
    with no reading (the earliest-error control), the one its score record calls primary.
    A row is named by the earlier harness's name of its reading, which the targets table
    gives. The score record's own numbers must be the file's: every row's metrics, the row
    names where it lists them, and its `random` and `counts`, which are those of the row it
    summarised: the reading it calls primary, or `hop1` where it names none
    (`SUMMARISED_BEFORE_PRIMARY`). The rows that are not carried are those of the reading
    that is not migrated, whatever computed them."""
    rows = output.get("rows")
    if set(output) != {"rows"} or not isinstance(rows, dict):
        raise writing.NotImported(f"{what}: not a per-trace score file of rows")
    writing._agree(
        f"{what}: metrics in its score record",
        scored["metrics"],
        {name: found["metrics"] for name, found in rows.items()},
    )
    if "rows" in scored:
        writing._agree(f"{what}: the rows its score record lists", scored["rows"], sorted(rows))
    own = {
        name: found
        for name, found in rows.items()
        if found.get("mode") == ARM_ROW and name.startswith(f"{scored['arm']}/")
    }
    reading = scored.get("primary_reading")
    if READING in item["settings"]:
        reading = targets.reading_earlier(table, item["settings"][READING])
    name = f"{scored['arm']}/{reading}"
    if name not in own:
        raise writing.NotImported(f"{what}: holds no row {name} of its arm")
    summarised = f"{scored['arm']}/{scored.get('primary_reading', SUMMARISED_BEFORE_PRIMARY)}"
    if summarised not in own or canon.canonical(
        [scored["random"], scored["counts"]]
    ) != canon.canonical([own[summarised]["random"], own[summarised]["counts"]]):
        raise writing.NotImported(
            f"{what}: the random level and the counts of its score record are not those of "
            f"the row it summarised, {summarised}"
        )
    for setting in ("select", "cap"):
        for stated in (scored[setting], own[name][setting]):
            writing._agree(f"{what}: {setting} of {name}", stated, item["settings"].get(setting))
    not_migrated = targets.reading_earlier(table, NOT_MIGRATED_READING)
    dropped = sorted(found for found in rows if found.rpartition("/")[2] == not_migrated)
    if name in dropped:
        raise ImportRefused(
            f"{what}: the targets table gives an entry the reading {NOT_MIGRATED_READING}, "
            "which is not migrated"
        )
    others = {
        targets.reading_here(table, found.removeprefix(f"{scored['arm']}/")): found
        for found in sorted(own)
        if found != name and found not in dropped
    }
    return name, others, summarised, dropped


def _held_ranking(importing, rank, what):
    """The per-trace ranking a rank run wrote, among the held files: `(the file, the path
    the run recorded writing it to)`. The run names the folder it wrote to and the file's
    name; a folder given as a path of the machine it ran on is no held folder."""
    wrote = str(rank.arguments.get("output_folder", "")).rstrip("/")
    name = str(rank.results["ranking_file"])
    if not wrote or wrote.startswith(("/", "~")) or ".." in Path(wrote).parts or "/" in name:
        raise writing.NotImported(f"{what}: {NOT_HELD}")
    file = importing.held / wrote / name
    if not file.is_file() or file.is_symlink():
        raise writing.NotImported(f"{what}: {NOT_HELD}")
    return file, f"{wrote}/{name}"


def _cell_read(importing, ranked, by_cell, where, what):
    """The type-level entry of the structure cell a sample-graph arm reads: `(document,
    facts)`. The rank record names the cell and states the hash of the freeze file; the
    cell's entry is the one of the corpus, among the written ones, whose freeze file has
    that hash. A path is no link here: the record states the freeze's as a local one."""
    cell, stated = ranked["code"]["cell"], ranked["freeze"]["sha256"]
    name, _, grain = cell.rpartition("/")
    tree = importing.tree(writing.TREE)
    found = []
    for document, facts in by_cell.values():
        coordinates = document["coordinates"]
        if (
            coordinates["scenario"] == CHOSEN_IN
            and coordinates["entry"] == name
            and document["conditions"]["grain"] == grain
            and all(coordinates[field] == where[field] for field in ("rung", "variant", "seed"))
            and _sha(tree / document["freeze"]["path"]) == stated
        ):
            found.append((document, facts))
    if len(found) != 1:
        raise writing.NotImported(
            f"{what}: {len(found)} entries of {cell} on its corpus have a freeze file with "
            "the hash its rank record states"
        )
    return found[0]


def configurations(importing):
    """Every landed configuration of the exported root-cause tree, by the targets table:
    `[(the roster entry's row, its axis, the configuration, its score file)]`, sorted. The
    table is held against the tree first (`targets.check`), so a landed score file it does
    not name, or a folder it names that is landed nowhere, stops the import."""
    tree = importing.tree(TREE)
    targets.check(importing.targets_table, importing.table, tree)
    listed, landed = targets.configurations(importing.targets_table), targets.landed(tree)
    return [
        (row, key[1], item, file)
        for key in sorted(listed)
        for row, item in listed[key]  # the entry whose score file it is, then one sharing it
        for file in sorted(landed[key])
    ]


def cell_of(importing, row, item, score_file):
    """What a configuration of a roster entry is called in the dry run: the folder of its
    score file in the earlier repository, and, for an entry that shares that file with the
    entry whose file it is, the roster entry's name after it."""
    folder = score_file.parent.relative_to(importing.exported).as_posix()
    return f"{folder}: {row['name']}" if SHARES in item else folder


def _record(importing, reading, corpus_folder, command, digest, what, wrote=None):
    """The one record of a corpus, of one command, whose `results.json` has the SHA-256 that
    another record states for it. Two runs of a deterministic step write the same bytes, so
    the hash may be that of several records: the one meant is then the one that recorded
    writing to the folder `wrote`, which the record that states the hash also names."""
    found = [
        (folder, arguments)
        for folder, recorded, arguments in importing.records(corpus_folder)
        if recorded == command and importing.results_hash(folder) == digest
    ]
    if len(found) > 1 and isinstance(wrote, str):
        found = [
            (folder, arguments)
            for folder, arguments in found
            if str(arguments.get("output_folder")).rstrip("/") == wrote.rstrip("/")
        ]
    found = [folder for folder, _ in found]
    if len(found) != 1:
        raise writing.NotImported(
            f"{what}: {len(found)} {command} records of the corpus have the hash it states"
        )
    return reading.run(found[0])


def entry(importing, row, axis, item, score_file, by_cell):
    """The format-0 entry of one landed configuration, with what the checks need beside it:
    `(document, facts)`. `by_cell` holds the written type-level entries of the structure
    tree, `{a cell's path: (document, facts)}`, for an arm that reads a cell's model. Raises
    `NotImported`, with the reason, for a configuration that is not imported."""
    table = importing.targets_table
    if (item["is"] == targets.NOT_MIGRATED) != (
        item["settings"].get(READING) == NOT_MIGRATED_READING
    ):
        raise ImportRefused(
            f"{cell_of(importing, row, item, score_file)}: the targets table calls it "
            f"{item['is']} at the reading {item['settings'].get(READING)!r}; a configuration "
            f"is {targets.NOT_MIGRATED} exactly where its reading is {NOT_MIGRATED_READING}"
        )
    if item["is"] == targets.NOT_MIGRATED:
        raise writing.NotImported(NOT_MIGRATED)
    if axis == "graph":
        return _graph_entry(importing, row, item, score_file, by_cell)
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
    if score_step.command != SCORE[axis]:
        raise writing.NotImported(f"{what}: its score record is of {score_step.command!r}")
    scored = score_step.results
    output = reading.json(score_file)
    writing._agree(f"{what}: the corpus of its score record", scored["corpus_id"], corpus)
    writing._agree(
        f"{what}: the hash its score record states",
        scored[SCORE_FILE_HASH[axis]],
        _sha(score_file),
    )
    target_row, taken_out = None, []
    if axis == "trace":
        target_row, other_rows, summarised_row, dropped = _target_row(
            what, scored, output, item, table
        )
        if any("." in name for name in dropped):
            raise ImportRefused(f"{what}: a row's name holds a dot, which a field's path cannot")
        # the score file, but for the rows of the reading that is not migrated
        output, taken_out = writing.without_deprecated(
            output, {f"rows.{name}": ROW_NOT_MIGRATED for name in dropped}
        )
    else:
        for field in ("metrics", "bootstrap", "random"):
            writing._agree(f"{what}: {field} in its score record", scored[field], output[field])

    # the rank record the score step states the hash of: the entry's test read
    rank = _record(
        importing,
        reading,
        corpus_folder,
        RANK[axis],
        scored["rank_record_sha256"],
        f"{what}: the rank record",
    )
    ranked = rank.results
    # the prediction: at the case level the ranking keyed by case, tracked beside the score;
    # per trace the ranking the rank run wrote, which the tag does not track
    if axis == "trace":
        writing._agree(
            f"{what}: the ranking its rank record hashed",
            ranked["ranking_sha256"],
            scored[PREDICTION_HASH[axis]],
        )
        ranking, wrote = _held_ranking(importing, rank, what)
    else:
        ranking = folder / RANKING
        if not ranking.is_file():
            raise writing.NotImported(
                f"{what}: no {RANKING} beside it among the tag's tracked files"
            )
        writing._agree(
            f"{what}: the hash of the ranking beside it", _sha(ranking), scored["ranking_sha256"]
        )
        wrote = reading.path(ranking)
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
    reads_model = isinstance(ranked.get("runner"), dict)
    if family == PUBLISHED:
        writing._agree(
            f"{what}: the settings of its rank record", given.get("setting", {}), item["settings"]
        )
    else:
        # a record may be silent on a setting the targets table states (the first arms
        # landed before the arguments existed); what it states must be the table's value.
        # A reading is stated by the earlier name. Where the entry shares the score file of
        # another, the record's reading is the one the run called primary, which is that
        # other entry's: this one's must be among the readings the run wrote
        for name, value in sorted(given.get("setting", {}).items()):
            if name == READING and SHARES in item:
                wrote_readings = [targets.reading_here(table, r) for r in ranked["readings"]]
                if item["settings"][READING] not in wrote_readings:
                    raise writing.NotImported(
                        f"{what}: its rank run wrote no reading {item['settings'][READING]}"
                    )
                continue
            if name == READING:
                value = targets.reading_here(table, value)
            writing._agree(f"{what}: {name} at its rank record", value, item["settings"].get(name))
    for kind in ("chosen", "cut", "freeze", "sweep"):
        if given.get(kind) and not (kind == "freeze" and reads_model):
            raise writing.NotImported(
                f"{what}: its rank record carries {sorted(given[kind])}, which an entry that "
                "chose nothing on validation does not"
            )
    if (family == PUBLISHED or is_control(row["name"])) and reads_model:
        raise writing.NotImported(f"{what}: its rank record states a probe of a model")

    # the structure cell a sample-graph arm reads: its freeze, its training and validation
    freeze, cell_steps, cell_spent, planned, reads = None, [], [], "no budget stated", None
    read_hashes = {name: ranked[name] for name in STEP_HASHES[axis]["test-read"]}
    if reads_model:
        runner = ranked["runner"]
        where = {"rung": rung, "variant": variant, "seed": seed}
        home, home_facts = _cell_read(importing, ranked, by_cell, where, what)
        walk = home_facts["walk"]
        model = walk["test"].results[writing.MODEL_HASH]
        writing._agree(f"{what}: the model its probe read", runner["model_sha256"], model)
        writing._agree(
            f"{what}: the freeze its probe read",
            runner["freeze_sha256"],
            ranked["freeze"]["sha256"],
        )
        writing._agree(
            f"{what}: the chosen values of its probe",
            {"context": runner["c"], "particles": runner["N"], "guidance": runner["g"]},
            home["freeze"]["chosen"],
        )
        cut = home["freeze"]["cut"]
        # one probe may serve several arms: it then states a cut for each cell it read
        cell = ranked["code"]["cell"]
        if "taus" in runner:
            if cell not in runner["taus"]:
                raise writing.NotImported(f"{what}: its probe states no cut for {cell}")
            stated_cut = runner["taus"][cell]
        else:
            writing._agree(f"{what}: the cell of its probe", runner["cell"], cell)
            stated_cut = runner["tau"]
        writing._agree(
            f"{what}: the cut of its probe",
            writing._number(stated_cut),
            None if cut is None else cut["value"],
        )
        if axis == "trace":
            writing._agree(f"{what}: the context its scorer read", scored["c"], runner["c"])
        freeze = copy.deepcopy(home["freeze"])
        cell_steps = [copy.deepcopy(s) for s in home["steps"] if s["step"] in CELL_STEPS]
        cell_spent = walk["spent"][:-1]  # every run of the cell's walk but its own test read
        planned = copy.deepcopy(home["budget"]["planned"])
        dropped = {f"{home_facts['cell']}/{name}" for name in writing.SCORE_FILES[writing.TREE]}
        reading.files |= {p: d for p, d in walk["reading"].files.items() if p not in dropped}
        read_hashes |= {writing.MODEL_HASH: model, "freeze_sha256": ranked["freeze"]["sha256"]}
        reads = {
            "scenario": CHOSEN_IN,
            "cell": ranked["code"]["cell"],
            "conditions_digest": home["conditions_digest"],
            "probe": _carried(runner, RUNNER_UNSCORED, RUNNER_ELSEWHERE, f"{what}: its probe"),
        }
    # the ranking before the fault, which a subtracted ranking names by hash
    before = None
    if ranked.get(PRE) is not None:
        before = _record(
            importing,
            reading,
            corpus_folder,
            RANK[axis],
            ranked[PRE]["sha256"],
            f"{what}: the ranking before the fault",
        )
        importing.by_class(TREE, before)
        writing._agree(f"{what}: the arm of that ranking", before.results["arm"], ranked["arm"])
        read_hashes |= {"pre_record_sha256": ranked[PRE]["sha256"]}
    writing._agree(
        f"{what}: whether it subtracts",
        before is not None,
        item["settings"].get("subtract", "none") != "none",
    )

    # the export the rank record states the hash of
    export = _record(
        importing,
        reading,
        corpus_folder,
        EXPORT,
        ranked["export_record_sha256"],
        f"{what}: the export",
        given.get("provenance", {}).get("export_record"),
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
            read_hashes,
        ),
        writing.step_of(
            importing,
            TREE,
            "score",
            score_step,
            {name: scored[name] for name in STEP_HASHES[axis]["score"] if name in scored},
        ),
    ]
    if before is not None:
        steps.append(
            writing.step_of(
                importing,
                TREE,
                "pre-read",
                before,
                {"ranking_sha256": before.results["ranking_sha256"]},
            )
        )
    steps = cell_steps + steps
    steps.sort(key=lambda step: step["started"])  # stable: equal starts keep the order above
    spent = [*cell_spent, export, rank, *([before] if before is not None else []), score_step]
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
        "freeze": freeze,
        "test_read_started": rank.meta["started"],
        "budget": {
            "planned": planned,
            "actual": {
                "amount": math.fsum(run.meta["wall_clock_s"] for run in spent),
                "unit": "seconds",
            },
        },
        "compute": {key: rank.meta[key] for key in writing.COMPUTE},
        "steps": steps,
        "predictions": {
            scored_object: {
                "hash": canon.PREFIX + scored[PREDICTION_HASH[axis]],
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
            "score": _carried(scored, *SCORE_FIELDS[axis], f"{what}: its score record"),
            "export": exported,
        },
        "supersedes": None,
    }
    if reads is not None:
        document["unscored"]["reads"] = reads
    if target_row is not None:
        # the row of the carried score file that is the entry's number in a table; the
        # arm's rows under its other readings, which are no entry's number; and the row the
        # landed score record summarised, which for the first two arms is not the entry's
        document["unscored"]["row"] = target_row
        if other_rows:
            document["unscored"]["other_readings"] = other_rows
        document["unscored"]["score_record_row"] = summarised_row
    if taken_out:
        document["unscored"][writing.DEPRECATED] = {scored_object: taken_out}
    document["imported_from"]["records"] = reading.records()
    is_target = item["is"] == targets.TARGET
    facts = {
        "cell": cell_of(importing, row, item, score_file),
        "family": family,
        "results": results if is_target else f"{results}: {item['folder']}",
        # a control declares benchmarking conditions like any roster entry; what keeps its
        # row out of the methods' block is the kind of entry it is, not a missing declaration
        "main_results": is_target,
        "held": {scored_object: ranking},
        "wrote": {scored_object: wrote},
        "from_rerun": [],
        "not_ruled_to_differ": [],
        # what an entry built on this one's read takes from it (the service graph)
        "walk": {"reading": reading, "test": rank, "score": score_step, "spent": spent},
    }
    if SHARES in item:
        # the roster entry whose score file and prediction this entry's are too, and the
        # one setting the two differ in
        facts["shares_score"] = {"entry": item[SHARES], "differs": [READING]}
    return document, facts


def _on_the_tree(tree, stated, what):
    """A tracked file a record names by its path in the earlier tree."""
    path = Path(str(stated))
    if path.is_absolute() or ".." in path.parts or not (tree / path).is_file():
        raise writing.NotImported(f"{what}: {stated!r} is no tracked file of the earlier tree")
    return tree / path


def _case_level(importing, reading, corpus_folder, digest, by_cell, name, what):
    """The case-level entry whose score record has the hash a graph-axis record states:
    `(its score run, document, facts)`. It is the entry of the same roster entry, among the
    written ones, in the folder that score record sits in."""
    scored = _record(importing, reading, corpus_folder, SCORE["case"], digest, what)
    cell = reading.path(scored.folder.parent)
    if cell not in by_cell:
        raise writing.NotImported(f"{what}: the case-level entry of {cell} is not written")
    document, facts = by_cell[cell]
    where = document["coordinates"]
    if (where["scenario"], where["entry"]) != (SCENARIOS["case"], name) or "walk" not in facts:
        raise writing.NotImported(f"{what}: {cell} is not a case-level entry of {name}")
    return scored, document, facts


def _chosen_cut(grid, mean_f1):
    """The cut the freeze's rule picks: the largest mean F1, ties to the larger cut."""
    scored = [(mean_f1[repr(float(value))], float(value)) for value in grid]
    if any(found is None for found, _ in scored):
        return None
    best = max(found for found, _ in scored)
    return max(value for found, value in scored if found == best)


def _graph_entry(importing, row, item, score_file, by_cell):
    """The format-0 entry of one test scoring of the service graph, built on the case-level
    entry of its series: `(document, facts)`. `by_cell` holds the written entries, the
    case-level ones of the root-cause tree among them. A validation scoring is not
    imported, with that as its reason."""
    tree = importing.tree(TREE)
    reading = writing.Reading(importing.exported)
    folder = score_file.parent
    what = reading.path(score_file)
    results, rung, variant, seed_folder = score_file.relative_to(tree).parts[:4]
    corpus = f"{rung}/{variant}/{seed_folder}"
    corpus_folder = tree / results / corpus
    seed = int(seed_folder.removeprefix("seed="))

    # the score step, and what it states of its file
    score_step = reading.run(folder / writing.RUN)
    if score_step.command != SCORE["graph"]:
        raise writing.NotImported(f"{what}: its score record is of {score_step.command!r}")
    scored = score_step.results
    output = reading.json(score_file)
    given = importing.by_class(TREE, score_step)
    _carried(scored, GRAPH_SCORE_UNSCORED, GRAPH_SCORE_ELSEWHERE, f"{what}: its score record")
    writing._agree(f"{what}: the corpus of its score record", scored["corpus_id"], corpus)
    writing._agree(
        f"{what}: the hash its score record states",
        scored["score_service_sha256"],
        _sha(score_file),
    )
    for field in ("mean_over_cases", "floor_topology", "split", "series", "rung", "arm"):
        writing._agree(f"{what}: {field} in its score record", scored[field], output[field])
    writing._agree(f"{what}: the arm's folder", scored["arm"].replace("/", "-"), row["arm"])
    for name, value in sorted(row.get("names", {}).items()):
        writing._agree(f"{what}: {name} of its score record", scored.get(name), value)
    writing._agree(f"{what}: its seed", output["seed"], seed)
    if item["is"] == targets.VALIDATION:
        if (output["split"], output["freeze"]) != ("val", None):
            raise writing.NotImported(f"{what}: listed as a validation scoring, and is none")
        raise writing.NotImported(VALIDATION_SCORING)
    writing._agree(f"{what}: its split", output["split"], TEST)

    # the case-level entry of its series: the same rank run, and the step that wrote the graph
    home_score, home, home_facts = _case_level(
        importing,
        reading,
        corpus_folder,
        scored["score_record_sha256"],
        by_cell,
        row["name"],
        f"{what}: the case-level score record",
    )
    walk = home_facts["walk"]
    graph = home_score.folder.parent / GRAPH_FILE
    if not graph.is_file():
        raise writing.NotImported(f"{what}: no {GRAPH_FILE} among the tag's tracked files")
    stated_graph = home_score.results.get("graph_sha256")
    writing._agree(f"{what}: the hash of the graph file", _sha(graph), stated_graph)
    writing._agree(
        f"{what}: its settings",
        {k: v for k, v in home["conditions"]["settings"].items() if k != BIN_WIDTH},
        item["settings"],
    )

    # the freeze file the score file names, by path and hash
    named = output["freeze"]
    if not isinstance(named, dict) or set(named) != {"path", "sha256", "tau"}:
        raise writing.NotImported(f"{what}: a test scoring that names no freeze")
    freeze_file = _on_the_tree(tree, named["path"], f"{what}: its freeze")
    writing._agree(f"{what}: the hash of its freeze file", _sha(freeze_file), named["sha256"])
    if not writing._names_file(given.get("freeze", {}).get("freeze"), named["path"]):
        raise writing.NotImported(f"{what}: its score record names another freeze")
    frozen = reading.json(freeze_file)
    unscored_freeze = _carried(
        frozen, GRAPH_FREEZE_UNSCORED, GRAPH_FREEZE_ELSEWHERE, f"{what}: its freeze file"
    )
    cut = writing._number(frozen["tau"])
    for field in ("arm", "rung", "series"):
        writing._agree(f"{what}: {field} of its freeze", frozen[field], scored[field])
    writing._agree(f"{what}: the cut its score file states", named["tau"], frozen["tau"])
    for stated_cuts, where in (
        (output["taus"], "the cut it was scored at"),
        (given.get("cut", {}).get("taus"), "the cut of its record"),
    ):
        if not isinstance(stated_cuts, list) or [writing._number(v) for v in stated_cuts] != [cut]:
            raise writing.NotImported(f"{what}: {where} is {stated_cuts!r}, and its freeze's {cut}")
    writing._agree(f"{what}: the cuts it holds", list(output["mean_over_cases"]), [repr(cut)])

    # the corpus the cut was chosen on: the validation scoring the freeze file names by hash,
    # and the freeze run, whose record states the hash of the freeze file
    chosen_on = str(frozen["validation_corpus"])
    if chosen_on == corpus or chosen_on.split("/")[:2] != [rung, variant]:
        raise writing.NotImported(f"{what}: its cut was chosen on {chosen_on}")
    val_folder = tree / results / chosen_on
    val_scoring = _record(
        importing,
        reading,
        val_folder,
        SCORE["graph"],
        frozen["val_read_sha256"],
        f"{what}: the validation scoring",
    )
    importing.by_class(TREE, val_scoring)
    val_scored = val_scoring.results
    _carried(
        val_scored, GRAPH_SCORE_UNSCORED, GRAPH_SCORE_ELSEWHERE, f"{what}: the validation record"
    )
    val_file = val_scoring.folder.parent / score_file.name
    val_output = reading.json(val_file)
    writing._agree(
        f"{what}: the hash of the validation score",
        _sha(val_file),
        val_scored["score_service_sha256"],
    )
    for field, expected in (
        ("corpus_id", chosen_on),
        ("split", "val"),
        ("series", scored["series"]),
        ("arm", scored["arm"]),
        ("freeze", None),
        ("taus", frozen["grid"]),
    ):
        writing._agree(f"{what}: {field} of the validation scoring", val_output[field], expected)
    writing._agree(
        f"{what}: the validation numbers its freeze states",
        frozen["mean_f1_by_tau"],
        {key: found["f1"] for key, found in val_output["mean_over_cases"].items()},
    )
    writing._agree(
        f"{what}: the cut its freeze's rule picks",
        _chosen_cut(frozen["grid"], frozen["mean_f1_by_tau"]),
        cut,
    )
    writing._agree(
        f"{what}: the validation number of its cut",
        frozen["val_mean_f1"],
        frozen["mean_f1_by_tau"][repr(cut)],
    )
    _, val_home, val_facts = _case_level(
        importing,
        reading,
        val_folder,
        val_scored["score_record_sha256"],
        by_cell,
        row["name"],
        f"{what}: the case-level score record of the validation corpus",
    )
    stated = named["sha256"]
    found = [
        record
        for record, command, _ in importing.records(val_folder)
        if command == GRAPH_FREEZE
        and writing._json(record / indexing.RESULTS).get("freeze_sha256") == stated
    ]
    if len(found) != 1:
        raise writing.NotImported(
            f"{what}: {len(found)} {GRAPH_FREEZE} records of {chosen_on} state the hash of "
            "its freeze file"
        )
    freeze_run = reading.run(found[0])
    importing.by_class(TREE, freeze_run)
    _carried(freeze_run.results, (), GRAPH_FREEZE_RUN_ELSEWHERE, f"{what}: its freeze run")
    for field in ("rung", "series", "tau", "val_mean_f1"):
        writing._agree(
            f"{what}: {field} of its freeze run", freeze_run.results[field], frozen[field]
        )
    if not writing._names_file(freeze_run.results["freeze"], named["path"]):
        raise writing.NotImported(f"{what}: its freeze run wrote another file")

    # the steps: the validation corpus's, the freeze, then this corpus's own. The export and
    # the test read are the case-level entry's, in its words
    unknown = sorted({step["step"] for step in val_home["steps"]} - set(VALIDATION_STEPS))
    if unknown:
        raise writing.NotImported(
            f"{what}: the case-level entry of {chosen_on} has the step(s) {unknown}, which a "
            "service-graph entry has no name for"
        )
    steps = [
        {**copy.deepcopy(step), "step": VALIDATION_STEPS[step["step"]]}
        for step in val_home["steps"]
    ]
    steps += [
        writing.step_of(
            importing,
            TREE,
            "validation-scoring",
            val_scoring,
            {name: val_scored[name] for name in ("score_record_sha256", "score_service_sha256")},
        ),
        writing.step_of(
            importing,
            TREE,
            "freeze",
            freeze_run,
            {"freeze_sha256": stated, "val_read_sha256": frozen["val_read_sha256"]},
        ),
    ]
    for step in home["steps"]:
        step = copy.deepcopy(step)
        if step["step"] == "score":
            step["step"] = CASE_LEVEL_SCORE
        steps.append(step)
    steps.append(
        writing.step_of(
            importing,
            TREE,
            "score",
            score_step,
            {name: scored[name] for name in ("score_record_sha256", "score_service_sha256")}
            | {"freeze_sha256": stated},
        )
    )
    steps.sort(key=lambda step: step["started"])  # stable: equal starts keep the order above
    spent = [*val_facts["walk"]["spent"], val_scoring, freeze_run, *walk["spent"], score_step]
    # the files this entry is built from: those of the two case-level entries but their
    # score files, which are scores of another scenario
    for other, other_facts in ((home, home_facts), (val_home, val_facts)):
        dropped = other["scores"][CASE_LEVEL]["source"]["path"]
        files = other_facts["walk"]["reading"].files
        reading.files |= {path: digest for path, digest in files.items() if path != dropped}

    document = {
        "format": 0,
        "coordinates": {**home["coordinates"], "scenario": SCENARIOS["graph"]},
        "conditions": copy.deepcopy(home["conditions"]),
        "conditions_digest": home["conditions_digest"],
        "imported_from": {**home["imported_from"], "records": []},
        "versions": copy.deepcopy(home["versions"]),
        "freeze": {
            "path": named["path"],
            "commit": freeze_run.meta["git_commit"]["sha"],
            "time": freeze_run.meta["finished"],
            # the method's run was given no cut: the score step applied this one
            "cut": {"rule": frozen["rule"], "value": cut, "applied_by": "score"},
            "chosen": {},
            "validation_settings": {},
        },
        "test_read_started": home["test_read_started"],
        "budget": {
            "planned": copy.deepcopy(home["budget"]["planned"]),
            "actual": {
                "amount": math.fsum(run.meta["wall_clock_s"] for run in spent),
                "unit": "seconds",
            },
        },
        "compute": copy.deepcopy(home["compute"]),
        "steps": steps,
        "predictions": {
            GRAPH: {
                "hash": canon.PREFIX + stated_graph,
                "bytes": graph.stat().st_size,
                "hashed": inventory.BY_THE_PREDECESSOR,
            }
        },
        "scores": {
            GRAPH: {"source": {"path": what, "sha256": reading.files[what]}, "output": output}
        },
        "unscored": {
            "rank": copy.deepcopy(home["unscored"]["rank"]),
            "export": copy.deepcopy(home["unscored"]["export"]),
            "freeze": unscored_freeze,
            # format 0's freeze has no field for a validation step on another corpus
            "cut_chosen_on": {"corpus": chosen_on, "split": "val"},
            "exploratory": EXPLORATORY,
        },
        "supersedes": None,
    }
    document["imported_from"]["records"] = reading.records()
    facts = {
        "cell": reading.path(folder),
        "family": SERVICE_GRAPH,
        "results": results,
        "main_results": item["is"] == targets.TARGET,
        "held": {GRAPH: graph},
        "wrote": {GRAPH: reading.path(graph)},
        "from_rerun": [],
        "not_ruled_to_differ": [],
        "walk": {"reading": reading, "test": walk["test"], "score": score_step, "spent": spent},
        # the entry it shares its test read with: of which scenario; this scenario adds no
        # setting to that entry's conditions
        "shares": {"scenario": SCENARIOS["case"], "adds": []},
    }
    return document, facts


# What a corpus folder must hold for a prediction to be scored again there: the labelled
# cases; per trace also the labels of each trace and the request view the scorer reads; for
# a service graph the service view, its alphabet and the deployed services.
TRUTH_READ = {
    CASE_LEVEL: ("labels/cases.json",),
    PER_TRACE: ("labels/cases.json", "labels/sequence-labels.parquet", "views"),
    GRAPH: ("labels/cases.json", "instantiation.json", "graphs/alphabet.json")
    + ("graphs/views/service.json",),
}
# The part of a service-graph score file that the graphs, scored again, give back. The rest
# names the scoring (its corpus, its series, its freeze and cut) or is the deployment
# topology's row, which the scorer computed with no prediction.
GRAPH_SCORED = ("cases", "mean_over_cases", "n_cases", "n_cases_without_graph")


def truth_held(corpus, scored_object):
    """Whether a corpus folder holds what the scorer of a scored object reads. An object no
    call scores again yet is held nowhere."""
    if scored_object not in TRUTH_READ:
        return False
    return all((Path(corpus) / name).exists() for name in TRUTH_READ[scored_object])


def landed_score(document, scored_object):
    """The part of an entry's landed score that its prediction, scored again, gives back.
    At the case level, all of it. Per trace, the rows that are readings of the arm: the
    file's other rows are no run of the arm (the scorer computed them with no prediction,
    or from another entry's ranking). Of a service graph, each case's numbers and their
    mean over the cases at the cut (`GRAPH_SCORED`)."""
    output = document["scores"][scored_object]["output"]
    if scored_object == GRAPH:
        return {name: output[name] for name in GRAPH_SCORED}
    if scored_object != PER_TRACE:
        return output
    return {
        "rows": {name: row for name, row in output["rows"].items() if row.get("mode") == ARM_ROW}
    }


def scored_again(document, scored_object, output):
    """What a prediction, scored again, gives of the score its entry carries: the scorer's
    output, but for the rows the entry names as taken out of its carried score (the rows of
    the reading that is not migrated, which a per-trace ranking still holds)."""
    taken_out = document["unscored"].get(writing.DEPRECATED, {}).get(scored_object, [])
    dropped = {found["field"].removeprefix("rows.") for found in taken_out}
    if scored_object != PER_TRACE or not dropped:
        return output
    return {**output, "rows": {n: row for n, row in output["rows"].items() if n not in dropped}}


def not_migrated_faults(written, table):
    """The written entries, each named by its cell, that hold something of the reading
    that is not migrated: it as their own reading, or a row of it in a carried per-trace
    score (a row named, as the earlier harness named it, after that reading)."""
    earlier = targets.reading_earlier(table, NOT_MIGRATED_READING)
    faults = []
    for document, facts in written:
        if document["coordinates"]["scenario"] not in SCENARIOS.values():
            continue
        if document["conditions"]["settings"].get(READING) in (NOT_MIGRATED_READING, earlier):
            faults.append(f"{facts['cell']}: is at the reading {NOT_MIGRATED_READING}")
        rows = document["scores"].get(PER_TRACE, {}).get("output", {}).get("rows", {})
        held = sorted(name for name in rows if name.rpartition("/")[2] == earlier)
        if held:
            faults.append(f"{facts['cell']}: carries the row(s) {', '.join(held)}")
    return faults


def shared_score_faults(written):
    """`(faults, sharing, shared)` over the written entries, each `(document, facts)`: the
    entries that share their score file with another roster entry and do not bear it out,
    each named; how many share; and the score files that are rightly in two entries, as
    `{the file's path: the two cells}`, which `closure` then does not count. A sharing entry
    must have exactly one entry it shares with: of the roster entry the targets table
    names, of its scenario, benchmark version, corpus and split, scored by the same file of
    the earlier repository, and sharing with no one itself. The two must carry the same
    score (the file as landed and what is carried of it) and the same prediction, state
    every step in the same words, sit at conditions that differ in the named setting and in
    nothing else, and name different rows of the file."""

    def files(document):
        return sorted(score["source"]["path"] for score in document["scores"].values())

    homes = {}
    for document, facts in written:
        if "shares_score" not in facts:
            where = document["coordinates"]
            key = tuple(where[name] for name in sorted(where))
            homes.setdefault(key, []).append((document, facts))
    faults, sharing, shared = [], 0, {}
    for document, facts in written:
        shares = facts.get("shares_score")
        if shares is None:
            continue
        sharing += 1
        where = {**document["coordinates"], "entry": shares["entry"]}
        found = [
            pair
            for pair in homes.get(tuple(where[name] for name in sorted(where)), [])
            if files(pair[0]) == files(document)
        ]
        if len(found) != 1:
            faults.append(
                f"{facts['cell']}: {len(found)} entries of {shares['entry']} at its "
                "coordinates are scored by its score file"
            )
            continue
        other, other_facts = found[0]
        own, theirs = (copy.deepcopy(d["conditions"]) for d in (document, other))
        differing = [
            name
            for name in shares["differs"]
            if canon.canonical(own["settings"].pop(name, None))
            != canon.canonical(theirs["settings"].pop(name, None))
        ]
        if differing != shares["differs"] or canon.canonical(own) != canon.canonical(theirs):
            faults.append(
                f"{facts['cell']}: its conditions and those of {shares['entry']} do not "
                f"differ in {', '.join(shares['differs'])} alone"
            )
        elif canon.canonical(document["scores"]) != canon.canonical(other["scores"]):
            faults.append(f"{facts['cell']}: its score is not the score of {shares['entry']}")
        elif canon.canonical(document["predictions"]) != canon.canonical(other["predictions"]):
            faults.append(
                f"{facts['cell']}: its prediction is not the prediction of {shares['entry']}"
            )
        elif canon.canonical(document["steps"]) != canon.canonical(other["steps"]):
            faults.append(f"{facts['cell']}: does not state its steps as {shares['entry']} does")
        elif document["unscored"].get("row") == other["unscored"].get("row"):
            faults.append(f"{facts['cell']}: names the row that {shares['entry']} names")
        else:
            for score in document["scores"].values():
                shared[score["source"]["path"]] = sorted([facts["cell"], other_facts["cell"]])
    return faults, sharing, shared


def call(document, scored_object, file):
    """`(the scoring program's call, its arguments)` that scores one landed prediction again:
    the benchmark's own ranking scorer, or the run-averaged one where the score record
    states an aggregation over a case's runs; per trace, the benchmark's per-trace scorer on
    every reading of the ranking, with the bootstrap the entry's own row states; for a
    service graph, the benchmark's service-graph scorer on each case's graph at the cut the
    score file states."""
    if scored_object == GRAPH:
        output = document["scores"][scored_object]["output"]
        return "score_service_graphs", {"prediction": Path(file).name, "cuts": output["taus"]}
    if scored_object == PER_TRACE:
        row = document["scores"][scored_object]["output"]["rows"][document["unscored"]["row"]]
        return "score_rca_trace", {
            "prediction": Path(file).name,
            "bootstrap_b": row["bootstrap"]["b"],
            "bootstrap_seed": row["bootstrap"]["seed"],
        }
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
