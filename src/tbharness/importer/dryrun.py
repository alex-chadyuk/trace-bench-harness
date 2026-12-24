"""The dry run of the import, and the checks on it (plan D7).

The whole import is written to a scratch folder: every entry lands there through the
record's own landing, which reads it with the format-0 reader, checks its prediction files
in a staging store and refuses a private identifier; every landed score file that is in no
entry is listed in `not-imported.json` with its reason. Then the checks run, and each prints
a count that must be zero:

    closure          a landed score file of the tag that is in no entry and not listed, or in
                     more than one place. A per-trace score file that holds the rows of two
                     roster entries of one arm is in both, as `shared scores` holds them to
    not walked       a cell of a family that is written whose records could not be followed
    landing          an entry the record's landing refused
    timing           an entry whose freeze is not earlier than the start of its test read;
                     or, for a cut that the score step applied, not earlier than the start
                     of that score step (owner's ruling, 2026-12-09)
    digest           an entry that does not sit under the digest of its own conditions, or
                     that a second writing of the import does not reproduce byte for byte
    one conditions   a roster entry that sits under more than one conditions digest at one
                     rung and grain of the main results, or of one study family, so that
                     its seeds do not form one cell
    two reads        an entry whose validation read and test read were given different
                     values of a setting that the classification does not list as one that
                     may differ between them
    places           an entry that holds a local path, a device or a host name
    cut parity       an entry whose saved ranking, cut at the imported cut by this harness,
                     is not its saved prediction, edge for edge and score for score. An
                     entry the algorithm cut by its own rule has no cut value and is passed
                     over
    table parity     a number of the earlier harness's own tables that the entries do not
                     give back: a seed's value, or the five-seed mean, spread or a quantile
                     this harness computes from them, compared bit for bit. An entry is
                     compared with every table that holds its row and was written from its
                     result folder, as the table's own run record says; an entry in no
                     table is counted. Every written entry is compared, landed or not
    table parity per sequence
                     a number of the earlier harness's per-sequence tables of the
                     counterfactual truth rule that the per-sequence entries do not give
                     back: a seed's value, its cut, or the five-seed summary, compared bit
                     for bit; and a per-sequence entry whose row no such table holds
    table parity of root cause
                     a number or a file of the earlier harness's root-cause tables that the
                     entries do not give back (`pooled`). A row there is one pooled table
                     over the cases of a rung's corpora; it is made again from the scores
                     the entries of its seeds carry, in the scoring environment, and
                     compared bit for bit, and its pooled table must be a file of the
                     table's folder, by content. A row is matched to entries by what it
                     states. A group of entries that no table reads is reported, not counted
    re-scoring       a held prediction file that, scored again by the benchmark's scorer in
                     the scoring environment, does not give the landed score exactly; it is
                     asked only where the corpus's truth is held. A per-trace ranking gives
                     back the rows of its arm's readings, and those are compared
    benchmarking conditions
                     a roster entry in a block of a table (a rung, variant and grain of the
                     main results) whose imported entries are not at one set of conditions,
                     or whose first declaration the record refused. A control declares
                     conditions like any roster entry. A cell with fewer than five seeds
                     is exploratory and declares none (owner's ruling, 2026-12-17)
    shared reads     an entry that shares its test read with an entry of another scenario
                     (a per-sequence result and its cell's type-level result) and does not
                     have exactly one such entry: of that scenario, of its roster entry,
                     benchmark version, corpus and split, stating the same read as it was
                     recorded, at the same conditions but for the settings its own scenario
                     adds, and with every step but the score in the same words
    deprecated fields
                     an entry that holds, at any depth, a field of a name the import never
                     carries: a count under the earlier harness's first per-sequence truth
                     rule, which is deprecated, that rule's counter `n_links_lost`, or the
                     block that compares that rule's truth with the counterfactual replay's.
                     A score file is carried but for the fields the import names as
                     deprecated, each listed in the entry's unscored block (the check
                     was approved as built by the owner on 2026-12-09). Since the owner's
                     ruling of 2026-12-17 also a root-cause entry at the reading that is
                     not migrated (`upstream-only`), or one whose carried per-trace score
                     holds a row of that reading
    shared scores    an entry whose score file is another roster entry's too (per failed
                     trace, the `source` entry of a sample-graph arm and the arm's first
                     entry: one run scored every reading into one file) and that does not
                     have exactly one such entry: of the roster entry the targets table
                     names, at its coordinates, carrying the same score and the same
                     prediction, stating every step in the same words, at conditions that
                     differ in the reading alone, and naming another row of the file
    controls beside methods
                     a control (a baseline that ranks, shown in a reference block beside
                     the methods' block) whose declared benchmarking conditions are not
                     those of the methods it is shown beside: no method of its table and
                     variant is declared at its grain, or it and a method of its block
                     state different values of `bin_width_s`, `select` or `cap`
    inventory        a prediction file that a tracked manifest of the earlier harness names
                     and that is not in the staging store under the hash the manifest
                     states, or a held file that is not the content its manifest names
    re-runs          a prediction file of a run that was made again (`reruns.toml`) which
                     this dry run did not show to be the landed result's: scored again here
                     it gives the landed score exactly, and its entry's ranking, cut at the
                     imported cut, is its prediction. A host that does not hold the corpus's
                     truth shows neither, and counts the file
    reference rows   what the reference records are checked for before they are written
                     (`referencerows`): a row of a carried per-trace score that nothing
                     accounts for, a row the table names that a file does not hold, copies
                     that differ where they may not, a broadcast row whose ranking is not
                     its roster entry's prediction, a record its reader refuses
    reference re-scoring
                     a row of a per-trace or a service-graph reference record that, computed
                     again by the scoring program from the corpus's truth, does not come
                     back as recorded, byte for byte in canonical form. A per-trace row is
                     computed on the selection of a held ranking at its context length; a
                     broadcast row from the case-level ranking it names
    reference rows not computed again
                     a row of such a record at rung xs that nothing computed here: the
                     corpus's truth is not held, no per-trace ranking is held to take the
                     selection from, or the case-level ranking of a broadcast row is not
                     held. Computing the rows of rung xs again is the test, so the dry run
                     passes only on a host that computes every one of them; a row of
                     another rung that nothing computed is reported (owner's ruling,
                     2026-12-23)

No entry is proposed, and nothing is written under the repository's `record/`, before every
count is zero.

Seven things are reported and are not checks. One is how many entries hold, in their freeze,
a setting whose value at the validation read was another one than the test read's, by
setting: the earlier harness chose a cut on a smaller sample than its test read used, from
the second rung up, and the classification lists the settings that may differ so. Another is
the saved predictions themselves: how many files carry a hash the earlier harness recorded,
how many were hashed at the import and how many are not held, with their size by rung as
they are and compressed. The third is every pair of a control and a method of its block in
which one states `bin_width_s`, `select` or `cap` and the other does not: the program of
the other takes no such argument, so there is nothing to compare, and the pair is shown.
The fourth is every cell of the main results (a roster entry at a rung, variant and grain of
a scenario) that the import gives fewer than five seeds: such a cell is exploratory by the
PRD's rule, declares no benchmarking conditions and has no row in a comparison table
(owner's ruling, 2026-12-17). The service graph's cells have four, since the corpus their
cut was chosen on has no test scoring. The fifth is what the root-cause table parity
found beside its count: how many rows and pooled files the entries gave back, how many are
of the reading that is not migrated, how many wait for the reference records, and the
groups of entries that no earlier table reads. The sixth is the rows of a per-trace or a
service-graph reference record at a rung other than xs that nothing computed again on this
host, by rung: computing the rows of rung xs again is the test, and the other rungs' rows
are trusted by extrapolation (owner's ruling, 2026-12-23). The seventh is the held
prediction files that were not scored again here, by rung: `re-scoring` counts among the
files it scored, and a dry run that passes on a host holding the truth of rungs xs and s
is enough to propose entries, the files of rungs m, l and xl being trusted by extrapolation
(the same ruling). Where a host does score them again, `re-scoring` says what it found.

The import sets each roster entry's first benchmarking conditions (PRD, External Surfaces):
the conditions of its imported main results, one declaration per entry and block, written
through the record's own door (`record.declared`) under `--out`. Results of a study family
declare none. A control declares its own, at most one set per entry and block as for any
entry (owner's ruling, 2026-12-06); its row is kept out of the methods' block by the kind of
entry it is. A cell with fewer than five seeds is exploratory and declares none (owner's
ruling, 2026-12-17): its entries are imported and it is reported, with its count of seeds.

A file a manifest names and the staging store does not hold is listed in `to-fetch.json`,
with the hash and size the manifest states and the place its test read ran, so that it can
be fetched into the folder of held files and the dry run run again.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .. import canon, conditions, coords, summary
from ..errors import Refusal
from ..record import declared, reference, store
from ..record.formats import f0
from ..scenarios import base
from ..scenarios import structure_population as structure
from ..transfer import store as transfer
from . import entries as writing
from . import index as indexing
from . import inventory, pooled, referencerows, reruns, rootcause, sequence
from .source import ImportRefused

NOT_IMPORTED = "not-imported.json"
REPORT = "report.json"
EXAMPLES = 5
VALIDATION_DIFFERS = "validation read given another value of a setting"
SAVED_PREDICTIONS = "saved predictions"
STATED_BY_ONE = "a setting that a control or a method of its block states and the other does not"
FEWER_SEEDS = "cells of the main results with fewer than five seeds, which are exploratory"
PUBLISHED_SEEDS = 5  # what the PRD asks of a number in a comparison table
REFERENCE_RECORDS = "the reference records"
NOT_SCORED_AGAIN = "held prediction files that were not scored again here"
HELD_NOT_SCORED = "held files not scored again"
# The rungs whose held prediction files a host has to score again before the dry run
# passes: one of them that was not scored again here is counted under `HELD_NOT_SCORED`. A
# file of any other rung that was not scored again is reported under `NOT_SCORED_AGAIN`,
# which lists every rung, and is not counted.
SCORED_AGAIN = ("xs", "s")
# The report's block that names, by one hash, everything the dry run wrote (`written_hash`).
WRITTEN = "written"
# Every check the dry run makes, by the name it is reported under. A report that names
# other checks than these is of a dry run of another commit (`proposing`).
CHECKS = (
    "not walked",
    "landing",
    "inventory",
    "closure",
    "shared scores",
    "timing",
    "digest",
    "one conditions",
    "benchmarking conditions",
    "controls beside methods",
    "two reads",
    "places",
    "cut parity",
    "table parity",
    "table parity per sequence",
    referencerows.CHECK,
    pooled.CHECK,
    referencerows.RESCORING,
    referencerows.NOT_COMPUTED,
    "shared reads",
    "deprecated fields",
    "re-scoring",
    HELD_NOT_SCORED,
    "re-runs",
)
SEQUENCE_TABLE_COMMAND = "floorseqtable"  # wrote the earlier per-sequence tables
TABLES = "tables"
TABLE_COMMAND = "report"  # the earlier harness's command that wrote a comparison table
# The axes of an earlier table that the benchmark's scorer computed, and the scored object
# each was read from. The table's other columns are the lab's own diagnostics, which an
# entry carries unscored and which are no column of this harness's tables.
TABLE_AXES = {
    "directed": structure.TYPE_LEVEL,
    "skeleton": structure.TYPE_LEVEL,
    "bidirected": structure.TYPE_LEVEL,
    "orientation": structure.TYPE_LEVEL,
    "shd_mixed": structure.TYPE_LEVEL,
    "auroc": structure.RANKING,
    "average_precision": structure.RANKING,
}
SUMMARY = ("n_seeds", "mean", "std", "p10", "p50", "p90")
# A per-sequence score is scored against one of two truths the earlier harness had, and its
# score file says which: it states `rule` for the second (the counterfactual replay) and
# nothing for the first (the recorded parent). Owner's rulings, 2026-12-07 and 2026-12-08:
# the first rule is deprecated and no result under it is imported; the scenario
# `structure-sequence` is the second rule alone.
SECOND_RULE = sequence.RULE
FIRST_RULE_NOT_IMPORTED = (
    "a per-sequence score under the first truth rule (the score file states no rule): the "
    "rule is deprecated and no result scored under it is imported (owner's rulings, "
    "2026-12-07 and 2026-12-08)"
)
UNKNOWN_KIND = "a per-sequence score that states the rule and that no writer of the import took"
STUDY = "under no landed cell of the study family {folder}"
# A string that reads as a place on a machine, a device or a host. A path of the earlier
# repository is relative and is none of these.
_PLACES = (
    (re.compile(r"^[/~]|[A-Za-z]:\\|/(Users|home|private|tmp|opt|mnt|var|dev)/"), "a local path"),
    (re.compile(r"^(cuda|mps)(:\d+)?$|/dev/"), "a device"),
    (
        re.compile(r"\bip-\d{1,3}(-\d{1,3}){3}\b|\.(internal|compute|local|lan)\b|amazonaws\.com"),
        "a host name",
    ),
)


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _strings(item)


def place_fault(document):
    """What in an entry reads as a local path, a device or a host name, or None."""
    for text in _strings(document):
        for pattern, kind in _PLACES:
            if pattern.search(text):
                return f"{kind} ({text!r})"
    return None


def cut_differs(document, held):
    """Whether cutting the saved ranking at the entry's cut gives something other than the
    saved prediction. None when the two files are not both held, and for an entry the
    algorithm cut by its own rule, which has no cut value to apply."""
    ranking, prediction = held.get(structure.RANKING), held.get(structure.TYPE_LEVEL)
    if ranking is None or prediction is None or document["freeze"]["cut"] is None:
        return None
    with open(ranking, encoding="utf-8") as handle:
        scores = json.load(handle)
    with open(prediction, encoding="utf-8") as handle:
        saved = json.load(handle)
    kept = structure.cut(scores, document["freeze"]["cut"]["value"])
    return any(canon.canonical(kept[name]) != canon.canonical(saved[name]) for name in kept)


def _bits(values):
    """Numbers as the bits of their double, so that 25 and 25.0 are one number here: an
    earlier table holds a count as a float where the scorer wrote an integer."""
    if not isinstance(values, list) or any(
        isinstance(v, bool) or not isinstance(v, int | float) for v in values
    ):
        return None
    return [float(v).hex() for v in values]


def _same(found, stated):
    return _bits(found) is not None and _bits(found) == _bits(stated)


def tables_of(importing):
    """The earlier harness's comparison tables, by what each was written from:
    `{(result folder, "<rung>/<variant>"): [(the table's folder, its rows or None)]}`. A
    table is found by its own run record, which names the result folder it read, the rung
    and the variant; its rows are None where the tag does not hold the file the record
    names."""
    found = {}
    folder = importing.tree(writing.TREE) / TABLES
    for record in sorted(folder.glob(f"*/{writing.RUN}")):
        if not (record / indexing.ARGUMENTS).is_file():
            continue
        with open(record / indexing.ARGUMENTS, encoding="utf-8") as handle:
            document = json.load(handle)
        if document.get("command") != TABLE_COMMAND:
            continue
        given = document["arguments"]
        with open(record / indexing.RESULTS, encoding="utf-8") as handle:
            table_file = record.parent / json.load(handle)[TABLE_COMMAND]
        rows = None
        if table_file.is_file():
            with open(table_file, encoding="utf-8") as handle:
                rows = json.load(handle)["cells"]
        key = (
            _result_folder(importing, given["results_dir"]),
            f"{given['rung']}/{given['variant']}",
        )
        found.setdefault(key, []).append((record.parent.name, rows))
    return found


def _result_folder(importing, recorded):
    """The result folder a table's record names: by its name in the earlier tree, or by an
    absolute path on the machine that wrote the record, which ends with the tree's path and
    that name. Anything else is kept as recorded and is no result folder of the import."""
    recorded = str(recorded).rstrip("/")
    tree = importing.source.trees[writing.TREE]
    for name in writing.result_folders(importing.source):
        if recorded.startswith("/") and recorded.endswith(f"/{tree}/{name}"):
            return name
    return recorded


def table_differences(importing, written):
    """`(differing, compared)`: the numbers of the earlier harness's tables that the written
    entries do not give back, each named, and how many were compared. An entry is compared
    with every table written from its result folder that holds its row. A table row with no
    written entry belongs to a family that is not imported yet and is passed over."""
    by_cell = {}
    for document, facts in written:
        where = document["coordinates"]
        key = (
            facts["results"],
            f"{where['rung']}/{where['variant']}",
            f"{where['entry']}/{document['conditions']['grain']}",
        )
        by_cell.setdefault(key, {})[f"{key[1]}/seed={where['seed']}"] = document
    differing, compared = [], 0
    tables = tables_of(importing)
    for results, corpus_family, cell in sorted(by_cell):
        entries = by_cell[(results, corpus_family, cell)]
        of_folder = tables.get((results, corpus_family), [])
        if not of_folder:
            differing.append(f"{cell}: the tag holds no table of {results} for {corpus_family}")
            continue
        for table_folder, rows in of_folder:
            if rows is None:
                differing.append(f"{table_folder}: {cell}: the tag holds no table {table_folder}")
        holding = [(name, rows[cell]) for name, rows in of_folder if rows and cell in rows]
        if not holding and all(rows is not None for _, rows in of_folder):
            differing.append(f"{cell}: no table of {results} for {corpus_family} holds its row")
        for table_folder, row in holding:
            what = f"{table_folder}: {cell}"
            if sorted(row["corpus_ids"]) != sorted(entries):
                differing.append(f"{what}: the table's seeds are not the entries' seeds")
                continue
            for metric, stated in sorted(row["metrics"].items()):
                axis, _, part = metric.partition(".")
                if axis not in TABLE_AXES:
                    continue
                values = []
                for corpus in row["corpus_ids"]:
                    output = entries[corpus]["scores"][TABLE_AXES[axis]]["output"]
                    values.append(output[axis][part] if part else output[axis])
                compared += 1
                if any(value is None for value in values):
                    if "values" in stated:
                        differing.append(f"{what}: {metric}: a seed has no value")
                    continue
                found = summary.five_seed_summary(values)
                if not _same(values, stated.get("values")) or not _same(
                    [found[field] for field in SUMMARY], [stated.get(field) for field in SUMMARY]
                ):
                    differing.append(f"{what}: {metric}")
    return differing, compared


def sequence_table_differences(importing, written):
    """`(differing, compared)` over the earlier harness's per-sequence tables of the
    scenario's truth rule: one table a rung and variant, a row for each floor, grain and
    row it was laid over, holding the floor's numbers and those of the reference cell it
    was laid over, by seed and summarised. Every number of a row is compared bit for bit
    with what the entries give: a seed's value at the metric's path in its score, and the
    five-seed summary this harness computes. The cut of each seed is compared too. An
    entry in no row is counted. A row's paired test is a number of no entry and is not
    read."""
    by_row = {}
    for document, facts in written:
        where = document["coordinates"]
        if where["scenario"] != sequence.SCENARIO:
            continue
        key = (
            facts["results"].partition(":")[0],
            f"{where['rung']}/{where['variant']}",
            f"{where['entry']}/{document['conditions']['grain']}",
            document["conditions"]["settings"].get(sequence.ROW),
        )
        by_row.setdefault(key, {})[where["seed"]] = document["scores"][sequence.OBJECT]["output"]
    differing, compared, held = [], 0, set()
    for record in sorted((importing.tree(writing.TREE) / TABLES).glob(f"*/{writing.RUN}")):
        if not (record / indexing.ARGUMENTS).is_file():
            continue
        with open(record / indexing.ARGUMENTS, encoding="utf-8") as handle:
            document = json.load(handle)
        given = document["arguments"]
        if document.get("command") != SEQUENCE_TABLE_COMMAND or given.get("rule") != SECOND_RULE:
            continue
        with open(record / indexing.RESULTS, encoding="utf-8") as handle:
            table_file = record.parent / json.load(handle)["tables"]
        if not table_file.is_file():
            differing.append(f"{record.parent.name}: the tag holds no such table")
            continue
        with open(table_file, encoding="utf-8") as handle:
            rows = json.load(handle)["tables"]
        results = _result_folder(importing, given["results_dir"])
        family = f"{given['rung']}/{given['variant']}"
        for row in rows:
            sides = (
                ("floor", (results, family, row["floor_cell"], row[sequence.ROW])),
                ("reference", (results, family, row["reference_cell"], None)),
            )
            for side, key in sides:
                what = f"{record.parent.name}: {key[2]}" + (f" ({key[3]})" if key[3] else "")
                entries = by_row.get(key, {})
                if sorted(entries) != sorted(row["seeds"]):
                    differing.append(f"{what}: the table's seeds are not the entries' seeds")
                    continue
                held.add(key)
                outputs = [entries[seed] for seed in row["seeds"]]
                if side == "floor":
                    compared += 1
                    if not _same([output["tau"] for output in outputs], row["tau"]):
                        differing.append(f"{what}: the cut")
                for metric, stated in sorted(row[side].items()):
                    compared += 1
                    try:
                        values = [base.number_at(output, metric, what) for output in outputs]
                    except KeyError:
                        differing.append(f"{what}: {metric}: a seed has no value")
                        continue
                    found = summary.five_seed_summary(values)
                    if not _same(values, stated.get("values")) or not _same(
                        [found[field] for field in SUMMARY],
                        [stated.get(field) for field in SUMMARY],
                    ):
                        differing.append(f"{what}: {metric}")
    for key in sorted(set(by_row) - held, key=str):
        differing.append(f"{key[2]}: no per-sequence table of {key[0]} for {key[1]} holds its row")
    return differing, compared


def _build(importing):
    """Every landed cell of the structure tree and every landed configuration of the
    root-cause tree: `(written, reasons)`, where `written` is `[(document, facts)]` and
    `reasons` is `{a cell's path: why it is not imported}`."""
    written, reasons = [], {}
    tree = importing.tree(writing.TREE)
    for folder in writing.cells(tree, writing.result_folders(importing.source)):
        try:
            written.append(writing.entry(importing, folder))
        except writing.NotImported as reason:
            reasons[folder.relative_to(importing.exported).as_posix()] = str(reason)
    by_cell = {facts["cell"]: (document, facts) for document, facts in written}
    for file in sequence.score_files(importing):
        try:
            written.append(sequence.entry(importing, file, by_cell))
        except writing.NotImported as reason:
            reasons[file.parent.relative_to(importing.exported).as_posix()] = str(reason)
    # a root-cause entry may be built on one written before it: the configurations come
    # sorted by arm and axis, so a series' case-level entry is there for its service graph
    for row, axis, item, file in rootcause.configurations(importing):
        try:
            document, facts = rootcause.entry(importing, row, axis, item, file, by_cell)
        except writing.NotImported as reason:
            reasons[rootcause.cell_of(importing, row, item, file)] = str(reason)
            continue
        written.append((document, facts))
        by_cell[facts["cell"]] = (document, facts)
    return written, reasons


def per_sequence_reason(score):
    """Why a per-sequence score, given as the score file's own document, is in no entry: it
    states no truth rule, so it was scored under the first one. A score that states a rule
    is the per-sequence writer's to take or to refuse with a reason; nothing else accounts
    for it."""
    if not isinstance(score, dict):
        return None
    return FIRST_RULE_NOT_IMPORTED if "rule" not in score else None


def _reason(path, tree, importing, cell_reasons, imported_cells):
    """Why a landed score file that is in no entry is not imported, or None if nothing
    accounts for it. A root-cause score file is its own configuration's, and of no folder
    above it. A per-sequence score is a result of another scenario than its cell's, and is
    accounted for by the truth rule its own file states."""
    if tree != writing.TREE:
        return cell_reasons.get(Path(path).parent.as_posix())
    if Path(path).name == writing.PER_SEQUENCE_FILE:
        if Path(path).parent.as_posix() in cell_reasons:
            return cell_reasons[Path(path).parent.as_posix()]
        with open(importing.exported / path, encoding="utf-8") as handle:
            return per_sequence_reason(json.load(handle))
    for parent in Path(path).parents:
        cell = parent.as_posix()
        if cell in cell_reasons:
            return cell_reasons[cell]
        if cell in imported_cells:
            return None
    top = Path(path).relative_to(importing.source.trees[tree]).parts[0]
    return STUDY.format(folder=top) if top != writing.MAIN else None


def rescoring_differences(written, rescore):
    """`(differing, compared)` over every held prediction file, each named `<cell>:
    <scored object>`: `rescore(document, scored object, file)` gives the scorer's output
    for it, or None where the corpus's truth is not held, and that output must be the
    entry's landed score as written. A per-trace score file holds rows that are no run of
    its arm; the prediction gives back the arm's own rows, and those are compared."""
    differing, compared = [], []
    for document, facts in written:
        for scored_object, file in sorted(facts["held"].items()):
            if file is None:
                continue
            output = rescore(document, scored_object, file)
            if output is None:
                continue
            compared.append(f"{facts['cell']}: {scored_object}")
            landed = rootcause.landed_score(document, scored_object)
            output = rootcause.scored_again(document, scored_object, output)
            if canon.canonical(output) != canon.canonical(landed):
                differing.append(f"{facts['cell']}: {scored_object}")
    return differing, compared


def files_not_scored_again(written, rescored):
    """`{rung: how many}` of the held prediction files that `rescoring_differences` did not
    score again, for want of the corpus's truth. `re-scoring` counts among the files it
    scored, so a host that holds the truth of some rungs says nothing of the others: they
    are reported, by rung. `rescored` is that function's list of what it compared."""
    scored, found = set(rescored), {}
    for document, facts in written:
        for scored_object, file in facts["held"].items():
            if file is not None and f"{facts['cell']}: {scored_object}" not in scored:
                rung = document["coordinates"]["rung"]
                found[rung] = found.get(rung, 0) + 1
    return dict(sorted(found.items()))


def held_files_not_scored(written, rescored):
    """`(not scored, files)`: the held prediction files of a rung in `SCORED_AGAIN` that
    `rescoring_differences` did not score again, each named as that function names a file,
    and how many held files those rungs have. `re-scoring` counts among the files it
    scored, so without this count a host that holds no truth of those rungs would compare
    nothing of them and pass. `rescored` is that function's list of what it compared."""
    scored, not_scored, files = set(rescored), [], 0
    for document, facts in written:
        if document["coordinates"]["rung"] not in SCORED_AGAIN:
            continue
        for scored_object, file in sorted(facts["held"].items()):
            if file is None:
                continue
            files += 1
            if f"{facts['cell']}: {scored_object}" not in scored:
                not_scored.append(f"{facts['cell']}: {scored_object}")
    return not_scored, files


def rerun_files_not_shown(written, cut_compared, rescored, rescored_differing):
    """`(not shown, files)`: the prediction files of runs that were made again which the
    checks did not show to be the landed result's, each named, and how many such files the
    entries carry. A file is shown when it was scored again and gave the landed score, and
    when its entry's ranking, cut at the imported cut, was compared with its prediction and
    is it. `cut_compared` is `{cell: whether the cut differs}` for the entries compared, and
    the other two are `rescoring_differences`' lists."""
    not_shown, files = [], 0
    for document, facts in written:
        for scored_object in facts["from_rerun"]:
            files += 1
            what = f"{facts['cell']}: {scored_object}"
            if what not in rescored:
                not_shown.append(f"{what}: not scored again here")
            elif what in rescored_differing:
                not_shown.append(f"{what}: does not give the landed score")
            elif document["freeze"]["cut"] is not None and facts["cell"] not in cut_compared:
                not_shown.append(f"{what}: its ranking was not cut and compared here")
            elif cut_compared.get(facts["cell"]):
                not_shown.append(f"{what}: its ranking, cut, is not its prediction")
    return not_shown, files


def control_differences(declarations):
    """`(differing, controls, stated by one)` over the declared benchmarking conditions,
    given as `{declared.Block: conditions}`. A control is shown in a reference block beside
    the methods' block of its table (a scenario, benchmark version and rung), variant and
    grain, so it is compared with every method declared there. It is counted, and named,
    when no method of its table and variant is declared at its grain, and when it and a
    method of its block state different values of a setting of
    `rootcause.SHARED_WITH_METHODS`. A setting one of the two states and the other does not
    is no difference of value (the other's program takes no such argument); each such pair
    is returned, to be reported."""
    tables = {}
    for block, stated in declarations.items():
        table = (block.scenario, block.benchmark, block.rung, block.variant)
        tables.setdefault(table, []).append((block, stated))
    differing, controls, by_one = [], 0, []
    for _, members in sorted(tables.items()):
        members.sort(key=lambda member: member[0].named())
        methods = [(b, c) for b, c in members if not rootcause.is_control(b.entry)]
        for block, own in members:
            if not rootcause.is_control(block.entry):
                continue
            controls += 1
            beside = [(b, c) for b, c in methods if b.grain == block.grain]
            if not beside:
                differing.append(
                    f"{block.named()}: no method of its table and variant is declared at its grain"
                )
                continue
            for other, theirs in beside:
                for name in rootcause.SHARED_WITH_METHODS:
                    in_own, in_theirs = name in own["settings"], name in theirs["settings"]
                    if in_own != in_theirs:
                        by_one.append(
                            f"{block.named()}: {name}, beside {other.entry} "
                            f"(stated by {block.entry if in_own else other.entry} alone)"
                        )
                    elif in_own and canon.canonical(own["settings"][name]) != canon.canonical(
                        theirs["settings"][name]
                    ):
                        differing.append(
                            f"{block.named()}: {name} is {own['settings'][name]!r}, and "
                            f"{theirs['settings'][name]!r} for {other.entry} beside it"
                        )
    return differing, controls, by_one


def _stage(document, facts, staging, faults, to_fetch):
    """Put an entry's held prediction files in the staging store, and look there for the
    ones a manifest names and the import does not hold. A file found in the store joins the
    held ones, so that the later checks read it; a fault is appended for a file that is not
    there, and for a held file that is not the content its manifest names."""
    places = {s["step"]: s["place"] for s in document["steps"]}
    for scored_object, item in sorted(document["predictions"].items()):
        if "hash" not in item:
            continue
        # where the file was written: by the test read, or by the run made again of it
        again = item["hashed"] == reruns.FROM_A_RERUN
        place = places[reruns.STEP if again else "test-read"]
        what = f"{facts['cell']}: {scored_object}"
        file = facts["held"][scored_object]
        if file is not None:
            content_hash, _ = staging.put(file)
            if content_hash != item["hash"]:
                faults.append(f"{what}: the held file is not the content its manifest names")
                facts["held"][scored_object] = None
            continue
        facts["held"][scored_object] = staging.fetch(item["hash"])
        if facts["held"][scored_object] is None:
            faults.append(f"{what}: named by a manifest and not staged")
            to_fetch.append(
                {
                    "file": facts["wrote"][scored_object],
                    "hash": item["hash"],
                    "bytes": item["bytes"],
                    "place": place,
                }
            )


def _block(document):
    """The block of a table an entry of the main results stands in."""
    where = document["coordinates"]
    return declared.Block(
        where["scenario"],
        where["benchmark"],
        where["rung"],
        where["variant"],
        document["conditions"]["grain"],
        where["entry"],
    )


def exploratory_blocks(written):
    """The cells of the main results with fewer than five seeds, over the written entries
    `[(document, facts)]`: `{the cell's block: its count of seeds}`. Every written entry
    counts, landed or not, so that a file missing from the staging store does not make a
    cell exploratory."""
    seeds = {}
    for document, facts in written:
        if facts["main_results"]:
            seeds.setdefault(_block(document), set()).add(document["coordinates"]["seed"])
    return {block: len(found) for block, found in seeds.items() if len(found) < PUBLISHED_SEEDS}


def fewer_seeds(written):
    """The cells of the main results with fewer than five seeds, each named with its count,
    over the written entries `[(document, facts)]`."""
    return sorted(
        f"{block.scenario}: {block.rung}/{block.variant}: {block.entry}/{block.grain}: "
        f"{count} seeds"
        for block, count in exploratory_blocks(written).items()
    )


def _saved(written):
    """What the import holds of the entries' prediction files, for the report."""
    found = {
        "files": 0,
        inventory.BY_THE_PREDECESSOR: 0,
        inventory.AT_IMPORT: 0,
        reruns.FROM_A_RERUN: 0,
        "not held": 0,
        "by_rung": {},
    }
    for document, facts in written:
        if "shares_score" in facts:
            continue  # its prediction is the file of the entry it shares its score with
        rung = found["by_rung"].setdefault(
            document["coordinates"]["rung"], {"files": 0, "bytes": 0, "bytes_compressed": 0}
        )
        for scored_object, item in document["predictions"].items():
            found["files"] += 1
            found[item.get("hashed", "not held")] += 1
            file = facts["held"][scored_object]
            if file is not None:
                rung["files"] += 1
                rung["bytes"] += Path(file).stat().st_size
                rung["bytes_compressed"] += inventory.compressed_bytes(file)
    found["by_rung"] = dict(sorted(found["by_rung"].items()))
    return found


def score_sources(entries):
    """`{a landed score file of the tag: [the cells of the entries that carry it]}`, over
    `[(document, facts)]`."""
    sources = {}
    for document, facts in entries:
        for score in document["scores"].values():
            sources.setdefault(score["source"]["path"], []).append(facts["cell"])
    return sources


def accounted(importing, sources, cell_reasons, imported_cells):
    """`(listed, unaccounted, scores)` over every landed score file of the tag that is in
    no entry: `listed` is `{reason: [files]}` for those something accounts for, and
    `unaccounted` the rest. `scores` is every landed score file of the tag."""
    listed, unaccounted = {}, []
    scores = writing.score_files(importing)
    for path, (tree, _) in scores.items():
        if path in sources:
            continue
        reason = _reason(path, tree, importing, cell_reasons, imported_cells)
        if reason is None:
            unaccounted.append(path)
        else:
            listed.setdefault(reason, []).append(path)
    return listed, unaccounted, scores


def not_imported_document(importing, listed):
    """The list of what is not imported, by reason: the document of `not-imported.json`."""
    return {
        "import": importing.source.name,
        "commit": importing.source.commit,
        "not_imported": [
            {"reason": reason, "count": len(files), "files": sorted(files)}
            for reason, files in sorted(listed.items())
        ],
    }


def first_conditions(written, entries):
    """`{block: {conditions digest: conditions}}` over the main results among `entries`:
    what each roster entry's block of a table would declare. A cell that `written` gives
    fewer than five seeds is exploratory and declares none."""
    blocks = {}
    too_few_seeds = exploratory_blocks(written)
    for document, facts in entries:
        if not facts["main_results"] or _block(document) in too_few_seeds:
            continue
        found = blocks.setdefault(_block(document), {})
        found[document["conditions_digest"]] = document["conditions"]
    return blocks


def declared_by(importing):
    """What a declaration of the import's says declared it."""
    return {
        "import": {
            "name": importing.source.name,
            "repository": importing.source.repository,
            "commit": importing.source.commit,
        }
    }


def written_hash(importing, entries, records, declared_conditions, not_imported):
    """Everything the import writes, named by one hash: the report's `written` block.

    The entries (`[(document, facts)]`), the reference records, the first benchmarking
    conditions (`{block: conditions}`) and the list of what is not imported. An entry is
    taken without its staging receipts, so the hash does not depend on when its files were
    checked, and is named by its cell of the tag, since its file name carries the hash of
    its content, receipts and all. Two hosts that state one hash wrote the same import."""
    items = [["import", importing.source.name, canon.hash_of(declared_by(importing))]]
    for document, facts in entries:
        data = transfer.without_receipts(document)
        items.append(["entry", facts["cell"], canon.content_hash(data)])
    for record in records:
        items.append(["reference record", reference.named(record), canon.hash_of(record)])
    for block, entry_conditions in declared_conditions.items():
        items.append(["benchmarking conditions", block.named(), canon.hash_of(entry_conditions)])
    items.append(["not imported", NOT_IMPORTED, canon.hash_of(not_imported)])
    if len({(kind, name) for kind, name, _ in items}) != len(items):
        raise ImportRefused("two things the import writes have one name")
    return {
        "entries": len(entries),
        "reference_records": len(records),
        "benchmarking_conditions": len(declared_conditions),
        "files_not_imported": sum(item["count"] for item in not_imported["not_imported"]),
        "hash": canon.hash_of(sorted(items)),
    }


def run(importing, out, staging, now, rescore, pool, score_reference):
    """Write the whole import under the new folder `out` and check it. Returns the report.
    `rescore` scores a held prediction file again (see `rescoring_differences`), `pool`
    pools carried scores as the earlier root-cause tables did (see `pooled.differences`),
    and `score_reference` runs a scoring call against a corpus's truth for a reference row
    (see `referencerows.computed_again`)."""
    out = Path(out)
    if out.exists():
        raise ImportRefused(f"{out} already exists; a dry run writes to a new folder")
    out.mkdir(parents=True)
    written, cell_reasons = _build(importing)
    imported_cells = {facts["cell"] for _, facts in written}
    checks = {}

    def check(name, faults, of):
        if name not in CHECKS:
            raise ValueError(f"{name!r} is not among the checks the dry run names (CHECKS)")
        checks[name] = {"count": len(faults), "of": of, "examples": sorted(faults)[:EXAMPLES]}

    # a cell of a family that is written, and could not be followed. A cell of a family not
    # written yet, and a scoring that is a step of a freeze and no result, are no faults
    def no_fault(reason):
        return reason.startswith(rootcause.NOT_WRITTEN) or reason in rootcause.NO_RESULT

    check(
        "not walked",
        [f"{c}: {r}" for c, r in cell_reasons.items() if not no_fault(r)],
        len(written) + sum(not no_fault(r) for r in cell_reasons.values()),
    )

    # landing, through the record's own door
    landed, refused = [], []
    not_staged, to_fetch = [], []
    for document, facts in written:
        _stage(document, facts, staging, not_staged, to_fetch)
        try:
            path, _ = store.land(out, document, staging, now)
        except Refusal as fault:
            refused.append(f"{facts['cell']}: {fault}")
            continue
        landed.append((path, document, facts))
    landed_entries = [(document, facts) for _, document, facts in landed]
    sources = score_sources(landed_entries)
    check("landing", refused, len(written))
    check("inventory", not_staged, sum(len(d["predictions"]) for d, _ in written))

    # closure over every landed score file of the tag
    listed, unaccounted, scores = accounted(importing, sources, cell_reasons, imported_cells)
    # a score file is in one entry, or in the two that `shared scores` bears out
    faults, sharing, shared = rootcause.shared_score_faults(written)
    twice = [
        path
        for path, cells in sources.items()
        if len(cells) > 1 and shared.get(path) != sorted(cells)
    ]
    stray = [path for path in sources if path not in scores]
    check("closure", unaccounted + twice + stray, len(scores))
    check("shared scores", faults, sharing)

    check(
        "timing",
        [
            facts["cell"]
            for document, facts in written
            if document["freeze"] is not None
            and not document["freeze"]["time"] < f0.freeze_precedes(document, facts["cell"])[0]
        ],
        len(written),
    )

    # digests: where an entry sits, and whether a second writing gives the same bytes
    again = {facts["cell"]: canon.canonical(document) for document, facts in _build(importing)[0]}
    unstable, groups = [], {}
    for path, document, facts in landed:
        with open(out / path, "rb") as handle:
            on_disk = json.loads(handle.read())
        _, folder_digest, _, _ = coords.parse(path)
        if conditions.digest(on_disk["conditions"]) != folder_digest:
            unstable.append(facts["cell"])
        elif again.get(facts["cell"]) != canon.canonical(document):
            unstable.append(facts["cell"])
        where = document["coordinates"]
        grain = document["conditions"]["grain"]
        key = (
            where["scenario"],
            facts["results"],
            where["rung"],
            where["variant"],
            where["entry"],
            grain,
        )
        groups.setdefault(key, set()).add(folder_digest)
    check("digest", unstable, len(landed))
    check(
        "one conditions",
        ["/".join(key) for key, digests in groups.items() if len(digests) != 1],
        len(groups),
    )
    # the first benchmarking conditions: one declaration per roster entry and block
    # a cell with fewer than five seeds is exploratory and declares none
    undeclared, declarations, declared_conditions = [], [], {}
    blocks = first_conditions(written, landed_entries)
    source = declared_by(importing)
    for block, found in sorted(blocks.items(), key=lambda item: item[0].named()):
        if len(found) != 1:
            undeclared.append(f"{block.named()}: its entries are at {len(found)} conditions")
            continue
        (entry_conditions,) = found.values()
        try:
            declarations.append(
                declared.declare(out, block, entry_conditions, source, None).as_posix()
            )
            declared_conditions[block] = entry_conditions
        except Refusal as fault:
            undeclared.append(f"{block.named()}: {fault}")
    check("benchmarking conditions", undeclared, len(blocks))
    # a control's declared conditions against those of the methods it is shown beside
    differing, controls, stated_by_one = control_differences(declared_conditions)
    check("controls beside methods", differing, controls)
    check(
        "two reads",
        [
            f"{facts['cell']}: {', '.join(facts['not_ruled_to_differ'])}"
            for document, facts in written
            if facts["not_ruled_to_differ"]
        ],
        len(written),
    )
    by_setting = {}
    for document, _ in written:
        for name in (document["freeze"] or {}).get("validation_settings", {}):
            by_setting[name] = by_setting.get(name, 0) + 1
    validation_differs = {
        "entries": sum(bool((d["freeze"] or {}).get("validation_settings")) for d, _ in written),
        "of": len(written),
        "by_setting": dict(sorted(by_setting.items())),
    }
    check(
        "places",
        [
            f"{facts['cell']}: {fault}"
            for document, facts in written
            if (fault := place_fault(document)) is not None
        ],
        len(written),
    )
    compared = [
        (facts["cell"], differs)
        for document, facts in written
        if (differs := cut_differs(document, facts["held"])) is not None
    ]
    check("cut parity", [cell for cell, differs in compared if differs], len(compared))
    # the earlier tables of the structure tree
    of_structure = [
        (document, facts)
        for document, facts in written
        if document["coordinates"]["scenario"] == writing.SCENARIO
    ]
    differing, numbers = table_differences(importing, of_structure)
    check("table parity", differing, numbers)
    differing, numbers = sequence_table_differences(importing, written)
    check("table parity per sequence", differing, numbers)
    # the reference records: one per corpus and scenario, from the scores the entries carry
    # and from the validation scorings of the service graph, which are no entry
    validation_scorings = listed.get(rootcause.VALIDATION_SCORING, [])
    records, faults, examined, reference_counts = referencerows.build(
        importing, importing.reference_table, written, validation_scorings
    )
    again = referencerows.build(importing, importing.reference_table, written, validation_scorings)
    second = {reference.named(record): canon.canonical(record) for record in again[0]}
    reference_files, landed_records = [], []
    for record in records:
        what = reference.named(record)
        try:
            reference_files.append(reference.land(out, record)[0].as_posix())
        except Refusal as fault:
            faults.append(f"{what}: {fault}")
            continue
        landed_records.append(record)
        if second.get(what) != canon.canonical(record):
            faults.append(f"{what}: a second writing does not give the same record")
    faults += reference.problems(out)
    check(referencerows.CHECK, faults, examined + len(records))
    reference_counts["records written"] = len(reference_files)
    # the earlier root-cause tables: pooled tables, made again from the entries' scores and
    # from the reference records
    differing, numbers, root_cause_tables = pooled.differences(
        importing, written, pool, referencerows.by_corpus(records)
    )
    check(pooled.CHECK, differing, numbers)
    # the recorded rows, computed again from truth where it is held
    differing, numbers, not_computed, held_rows, trusted = referencerows.computed_again(
        records, importing.reference_table, importing.targets_table, written, score_reference
    )
    check(referencerows.RESCORING, differing, numbers)
    check(referencerows.NOT_COMPUTED, not_computed, held_rows)
    trusted_rows = sorted(name for names in trusted.values() for name in names)
    not_run_yet = []  # nothing of a written family is left unchecked
    # a landed cell is the structure tree's; a landed configuration the root-cause tree's;
    # a per-sequence score is a file of its own under a cell
    of_root_cause = f"{importing.source.trees[rootcause.TREE]}/"
    per_sequence = len(sequence.score_files(importing))
    configurations = sum(
        d["coordinates"]["scenario"] in rootcause.SCENARIOS.values() for d, _ in written
    )
    configurations += sum(cell.startswith(of_root_cause) for cell in cell_reasons)
    faults, shared = sequence.shared_read_faults(written)
    check("shared reads", faults, shared)
    check(
        "deprecated fields",
        sequence.deprecated_faults(written)
        + rootcause.not_migrated_faults(written, importing.targets_table),
        len(written),
    )
    differing, rescored = rescoring_differences(written, rescore)
    check("re-scoring", differing, len(rescored))
    check(HELD_NOT_SCORED, *held_files_not_scored(written, rescored))
    not_scored_again = files_not_scored_again(written, rescored)
    not_shown, files = rerun_files_not_shown(written, dict(compared), rescored, differing)
    check("re-runs", not_shown, files)

    exploratory = fewer_seeds(written)
    not_imported = not_imported_document(importing, listed)
    fetch = {
        "import": importing.source.name,
        "commit": importing.source.commit,
        "to_fetch": sorted(to_fetch, key=lambda item: item["file"]),
    }
    (out / inventory.TO_FETCH).write_text(
        json.dumps(fetch, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / NOT_IMPORTED).write_text(
        json.dumps(not_imported, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    report = {
        "import": importing.source.name,
        "commit": importing.source.commit,
        "cells": len(written) + len(cell_reasons) - configurations - per_sequence,
        "configurations": configurations,
        "per_sequence_scores": per_sequence,
        "entries": len(landed),
        "benchmarking_conditions_declared": len(declarations),
        "score_files": {
            "in the tag": len(scores),
            "in an entry": len(sources),
            "listed as not imported": sum(len(files) for files in listed.values()),
        },
        "held": {
            "entries with both prediction files": len(compared),
            "entries with neither or one": len(written) - len(compared),
        },
        "checks": checks,
        "reported": {
            VALIDATION_DIFFERS: validation_differs,
            SAVED_PREDICTIONS: _saved(written),
            STATED_BY_ONE: {"pairs": len(stated_by_one), "examples": stated_by_one[:EXAMPLES]},
            FEWER_SEEDS: {"cells": len(exploratory), "examples": exploratory[:EXAMPLES]},
            pooled.REPORTED: root_cause_tables,
            REFERENCE_RECORDS: reference_counts,
            NOT_SCORED_AGAIN: {
                "files": sum(not_scored_again.values()),
                "by_rung": not_scored_again,
            },
            referencerows.TRUSTED: {
                "rows": len(trusted_rows),
                "by_rung": {rung: len(names) for rung, names in sorted(trusted.items())},
                "examples": trusted_rows[:EXAMPLES],
            },
        },
        WRITTEN: written_hash(
            importing, landed_entries, landed_records, declared_conditions, not_imported
        ),
        "not_run_yet": not_run_yet,
        "passes": all(c["count"] == 0 for c in checks.values()) and not not_run_yet,
    }
    if set(checks) != set(CHECKS):
        raise ValueError(f"the dry run did not make {sorted(set(CHECKS) - set(checks))}")
    (out / REPORT).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return report
