"""From the earlier harness's per-sequence scores to format-0 entries of `structure-sequence`.

One truth, by the owner's ruling of 2026-12-07: the counterfactual replay. A per-sequence
score file states its truth rule in a field of its own, and only a file that states
`forced-ok-counterfactual` is written here. A file that states no rule was scored under the
earlier harness's first rule (`first-caller-parent`), which is deprecated (owner's ruling,
2026-12-08): no result of it is imported, and no count made under it reaches an entry.

A score file is carried but for the fields the import names as deprecated, each listed by
name in the entry's unscored block with the reason; the entry states the hash of the file as
it landed. Four are named. Three are the counts of candidate pairs, of sequences and of
truth pairs under the first rule that a score run of TRACE's cell copied from its
truth-building run (`truth_counts`, the keys that end in `_landed`). The earlier truth
builder counted them from the first rule's own induction of a sequence's truth, beside the
counts of the replay. The other keys of `truth_counts` are in a list below, so that a count
under a new name stops the import. The fourth is `n_links_lost`, in every per-sequence score
file (owner's ruling, 2026-12-09): the first rule's induction counts it from the view's
parent column, and the replay's code writes a literal 0 in its place, which is no
measurement. `dropped_candidates` stays in the carried score by the same ruling: it is the
replay's own account of what it left unscored.

A per-sequence score has no read of its own. It scores what a test read of its cell stored,
so its entry states the test read of the cell's type-level entry, in the same words, and the
two are tied by that read as it was recorded (owner's ruling, 2026-12-07; the check `shared
reads` of the dry run holds it). The entry is therefore built on the walk of the cell's own
entry: the same training, validation and freeze steps, the same test read, and in place of
the type-level score step the truth-building run and the per-sequence score run.

Two kinds of score are written.

- **TRACE** (`seqscore`): the score run names the read it scored by a folder.
  Where a run of the corpus recorded writing to that folder, the folder is the link;
  otherwise the one test read of the corpus whose cut arguments name the cell is
  (`entries.Import.test_read`). Either way it must be the test read of the cell's own entry.
- **A floor** (`floorseq`): a floor has no per-sequence prediction. Its type-level
  prediction, from its own test read, is laid over the position pairs of a reference arm's
  read ("reference" names the role of the arm a floor is laid over, in the earlier
  harness's words `reference_cell` and `reference_read`; under this rule the arm is TRACE's). The score run names the floor's test read by the tracked path of its record, and the
  reference arm by its per-sequence score file, in the folder the reference's score run
  recorded writing to. The entry states the reference's read as a step of its own. `row`
  says which pairs the floor was laid over and is a setting of the entry in this scenario:
  `broadcast` is the floors' target (owner's ruling, 2026-12-07), and the bigram floor's
  `adjacent` is the same roster entry at other conditions.

The truth file a score run names was written by a truth-building run, found by the folder
it recorded writing to. It is a step of the entry.

The earlier harness saved no per-sequence prediction, so an entry says `held: false` and is
not scored again. Its cut is the one its cell's freeze chose on the type-level validation
scoring, and its unscored block says so.

Nothing reaches an entry unnamed: every argument of every record read is classified, and
every field of a score run's results and of a truth-building run's results is in a list
below.
"""

from __future__ import annotations

import copy
import math
from pathlib import Path

from .. import canon, conditions
from . import entries as writing
from . import index as indexing
from .source import ImportRefused

TREE = writing.TREE
SCENARIO = writing.SEQUENCE
HOME = writing.SCENARIO  # the scenario whose entries state the same test reads
OBJECT = "per-sequence"
RULE = "forced-ok-counterfactual"
SEQSCORE, FLOORSEQ, TRUTHBUILD = "seqscore", "floorseq", "truthbuild"
ROW = "row"
TARGET_ROW = "broadcast"  # the floors' target row (owner's ruling, 2026-12-07)
NO_MODEL = "none"  # what a floor's score file states for the model it read
NOT_HELD = "the earlier harness saved no per-sequence prediction"
TYPE_LEVEL_SCORES = tuple(name for name, scored in writing.SCORE_FILES[TREE].items() if scored)
# What becomes of each field of a score run's results: all of it is in the score file.
SCORE_ELSEWHERE = {
    SEQSCORE: ("cell", "n_scoreable", "pooled_directed_f1", "scoreable_fraction", "seqscore"),
    FLOORSEQ: ("cell", "n_scoreable", "pooled_directed_f1", "reference_cell", ROW, "seqscore"),
}
STATUS = "status"
# ... and of a truth-building run's results.
TRUTH_UNSCORED = (
    "c",
    "directed_pairs",
    "dropped_candidates",
    "mapping",
    "max_lag",
    "max_len",
    "ordering",
    "read",
    "rerun_pairs_not_scored",
    "reruns",
    "rule",
    "schema",
)
TRUTH_ELSEWHERE = (
    "corpus_id",
    "counts",  # counts under the deprecated first rule beside the replay's: not carried
    "grain",
    "old_against_new",  # the deprecated first rule's truth against the replay's: not carried
    "split",
    STATUS,
    "truth_file",
)
# The counts a score run copied from its truth-building run, by what becomes of each (owner's
# ruling, 2026-12-08). A count of the replay is carried; a count under the deprecated first
# rule is taken out of the carried score and listed in the entry's unscored block.
TRUTH_COUNTS = "truth_counts"
TRUTH_COUNTS_CARRIED = (
    "candidates",
    "sequences",
    "sequences_with_candidates",
    "sequences_with_truth",
    "sequences_without_candidates_fully_healthy",
    "sequences_without_candidates_other",
    "truth_directed",
)
FIRST_RULE_COUNTS = (
    "candidates_landed",
    "sequences_with_candidates_landed",
    "truth_directed_landed",
)
FIRST_RULE_DEPRECATED = (
    "a count under the earlier harness's first per-sequence truth rule "
    "(first-caller-parent), which is deprecated: nothing of that rule is imported (owner's "
    "ruling, 2026-12-08)"
)
# A top-level counter of every per-sequence score file (owner's ruling, 2026-12-09).
LINKS_LOST = "n_links_lost"
LINKS_LOST_DEPRECATED = (
    "a counter of the earlier harness's first per-sequence truth rule (first-caller-parent), "
    "which is deprecated: that rule's induction counts it from the view's parent column, and "
    "under the counterfactual replay the earlier code writes a literal 0, which is no "
    "measurement (owner's ruling, 2026-12-09)"
)
DEPRECATED = {f"{TRUTH_COUNTS}.{name}": FIRST_RULE_DEPRECATED for name in FIRST_RULE_COUNTS}
DEPRECATED |= {LINKS_LOST: LINKS_LOST_DEPRECATED}
# A field of this name is in no entry, at any depth (the check `deprecated fields`).
NEVER_CARRIED = (*FIRST_RULE_COUNTS, "old_against_new", LINKS_LOST)


def _carried(found, unscored, elsewhere, what):
    unknown = sorted(set(found) - set(unscored) - set(elsewhere))
    if unknown:
        raise ImportRefused(
            f"{what} holds the field(s) {unknown}, which the import does not know; nothing "
            "reaches an entry unnamed"
        )
    return {field: found[field] for field in unscored if field in found}


def score_files(importing):
    """Every per-sequence score file of the structure tree that states the scenario's truth
    rule, sorted."""
    return [
        path
        for path in sorted(importing.tree(TREE).rglob(writing.PER_SEQUENCE_FILE))
        if isinstance(found := writing._json(path), dict) and found.get("rule") == RULE
    ]


def read_of(facts):
    """The test read an entry states, as it was recorded: `(the path of its run record's
    results in the earlier repository, the hash of that file)`. None for an entry that was
    not written from a walk of the structure tree."""
    walk = facts.get("walk")
    if walk is None:
        return None
    path = walk["reading"].path(walk["test"].folder / indexing.RESULTS)
    return path, walk["reading"].files[path]


def entry(importing, score_file, by_cell):
    """The format-0 entry of one per-sequence score, with what the checks need beside it:
    `(document, facts)`. `by_cell` holds the written type-level entries, `{a cell's path:
    (document, facts)}`. Raises `NotImported`, with the reason, for a score that is not
    imported."""
    tree = importing.tree(TREE)
    folder = score_file.parent
    cell_path = folder.parent.relative_to(importing.exported).as_posix()
    what = score_file.relative_to(importing.exported).as_posix()
    if cell_path not in by_cell:
        raise writing.NotImported(f"{what}: its cell {cell_path} is in no entry")
    home, home_facts = by_cell[cell_path]
    walk = home_facts["walk"]
    corpus_folder = walk["corpus_folder"]
    reading = writing.Reading(importing.exported)
    dropped = {f"{cell_path}/{name}" for name in TYPE_LEVEL_SCORES}
    reading.files = {p: d for p, d in walk["reading"].files.items() if p not in dropped}
    output = reading.json(score_file)
    step = reading.run(folder / writing.RUN)
    if step.command not in SCORE_ELSEWHERE:
        raise writing.NotImported(f"{what}: its score record is of {step.command!r}")
    is_floor = step.command == FLOORSEQ
    given = importing.by_class(TREE, step)
    where = home["coordinates"]
    grain = home["conditions"]["grain"]
    corpus = f"{where['rung']}/{where['variant']}/seed={where['seed']}"
    cell = f"{where['entry']}/{grain}"
    results = folder.relative_to(tree).parts[0]

    # what the score file and its record state of themselves
    for field, expected in (
        ("rule", RULE),
        ("axis", OBJECT),
        ("cell", cell),
        ("corpus_id", corpus),
        ("grain", grain),
        ("split", writing.TEST),
    ):
        writing._agree(f"{what}: {field}", output.get(field), expected)
    writing._agree(f"{what}: the rule of its record", given.get("scoring", {}).get("rule"), RULE)
    _carried(step.results, (), (*SCORE_ELSEWHERE[step.command], STATUS), f"{what}: its record")
    for field in ("cell", "n_scoreable"):
        writing._agree(f"{what}: {field} in its record", step.results[field], output[field])
    writing._agree(f"{what}: the file its record names", step.results["seqscore"], score_file.name)
    cut = home["freeze"]["cut"]
    writing._agree(
        f"{what}: its cut",
        writing._number(output["tau"]),
        None if cut is None else cut["value"],
    )

    # the score file, but for the fields the import names as deprecated
    if TRUTH_COUNTS in output:
        _carried(
            output[TRUTH_COUNTS],
            TRUTH_COUNTS_CARRIED,
            FIRST_RULE_COUNTS,
            f"{what}: its truth counts",
        )
    carried_output, taken_out = writing.without_deprecated(output, DEPRECATED)

    settings = dict(home["conditions"]["settings"])
    steps = [copy.deepcopy(s) for s in home["steps"] if s["step"] != "score"]
    carried = {"cut_chosen_in": HOME}
    if taken_out:
        carried[writing.DEPRECATED] = {OBJECT: taken_out}
    row = None
    if not is_floor:
        writing._agree(f"{what}: the cell of its record", given.get("entry"), {"cell": cell})
        test = importing.test_read(reading, corpus_folder, step, cell, f"{what}: the test read")
        if test.folder != walk["test"].folder:
            raise writing.NotImported(
                f"{what}: the read it scored is not the test read of its cell's entry"
            )
        writing._agree(
            f"{what}: the model",
            output["model_sha256"],
            walk["test"].results[writing.MODEL_HASH],
        )
    else:
        row = given.get("setting", {}).get(ROW)
        reference_cell = output["reference_cell"]
        writing._agree(
            f"{what}: what its record names",
            given.get("entry"),
            {"floor_cell": cell, "reference_cell": reference_cell},
        )
        for field in (ROW, "reference_cell"):
            writing._agree(f"{what}: {field} in its record", step.results[field], output[field])
        writing._agree(f"{what}: its row", output[ROW], row)
        writing._agree(f"{what}: the model of a floor", output["model_sha256"], NO_MODEL)
        named = given["provenance"]
        # the floor's own test read, by the tracked path of its record
        own = walk["test"].folder.parent.relative_to(tree).as_posix()
        if not writing._names_file(named["floor_read"], own):
            raise writing.NotImported(
                f"{what}: the floor read it names is not the test read of its cell's entry"
            )
        # the reference arm, by the folder its per-sequence score run recorded writing to
        scored = importing.run_writing(
            reading,
            corpus_folder,
            Path(named["reference_seqscore"]).parent,
            f"{what}: the reference's score",
        )
        reference_file = scored.folder.parent / Path(named["reference_seqscore"]).name
        _, reference_facts = entry(importing, reference_file, by_cell)
        reference = reading.json(reference_file)
        reference_read = reading.run(reference_facts["walk"]["test"].folder)
        writing._agree(f"{what}: the reference's cell", reference["cell"], reference_cell)
        writing._agree(
            f"{what}: the reference's truth",
            scored.arguments["truth_file"],
            named["truth_file"],
        )
        for field in ("n_scoreable", "n_unscoreable", "n_sequences", "c", "max_lag"):
            writing._agree(f"{what}: {field} of the reference", output[field], reference[field])
        writing._agree(
            f"{what}: the reference's model",
            output["reference_model_sha256"],
            reference["model_sha256"],
        )
        writing._agree(
            f"{what}: the reference's read",
            output["reference_read"],
            Path(str(reference_read.arguments["output_folder"]).rstrip("/")).name,
        )
        settings[ROW] = row
        settings = dict(sorted(settings.items()))
        steps.append(
            writing.step_of(
                importing,
                TREE,
                "reference-read",
                reference_read,
                {writing.MODEL_HASH: reference["model_sha256"]},
            )
        )
        carried["laid_over"] = {"cell": reference_cell, "read": output["reference_read"]}

    # the truth the score run names: the run that recorded writing to its folder
    truth_file = given["provenance"]["truth_file"]
    truth = importing.run_writing(
        reading, corpus_folder, Path(truth_file).parent, f"{what}: the truth"
    )
    if truth.command != TRUTHBUILD:
        raise writing.NotImported(f"{what}: its truth file was written by {truth.command!r}")
    importing.by_class(TREE, truth)
    built = truth.results
    for field, expected in (
        ("truth_file", Path(truth_file).name),
        ("rule", RULE),
        ("corpus_id", corpus),
        ("grain", grain),
        ("split", writing.TEST),
        ("c", output["c"]),
        ("max_lag", output["max_lag"]),
    ):
        writing._agree(f"{what}: {field} of its truth", built.get(field), expected)
    carried["truth"] = _carried(built, TRUTH_UNSCORED, TRUTH_ELSEWHERE, f"{what}: its truth")
    for name in ("freeze_cell", "test_read", "training_view"):
        if name in home["unscored"]:
            carried[name] = copy.deepcopy(home["unscored"][name])

    steps.append(writing.step_of(importing, TREE, "truth", truth, {}))
    steps.append(writing.step_of(importing, TREE, "score", step, {}))
    steps.sort(key=lambda found: found["started"])  # stable: equal starts keep the order above
    entry_conditions = {"settings": settings, "grain": grain, "data": conditions.WHOLE}
    document = {
        "format": 0,
        "coordinates": {**where, "scenario": SCENARIO},
        "conditions": entry_conditions,
        "conditions_digest": conditions.digest(entry_conditions),
        "imported_from": {**home["imported_from"], "records": []},
        "versions": copy.deepcopy(home["versions"]),
        "freeze": copy.deepcopy(home["freeze"]),
        "test_read_started": home["test_read_started"],
        "budget": {
            "planned": copy.deepcopy(home["budget"]["planned"]),
            "actual": {
                "amount": math.fsum(
                    run.meta["wall_clock_s"] for run in (*walk["spent"], truth, step)
                ),
                "unit": "seconds",
            },
        },
        "compute": copy.deepcopy(home["compute"]),
        "steps": steps,
        "predictions": {OBJECT: {"held": False, "reason": NOT_HELD}},
        "scores": {
            OBJECT: {
                "source": {"path": what, "sha256": reading.files[what]},
                "output": carried_output,
            }
        },
        "unscored": carried,
        "supersedes": None,
    }
    document["imported_from"]["records"] = reading.records()
    is_target = row in (None, TARGET_ROW)
    facts = {
        "cell": reading.path(folder),
        "family": home_facts["family"],
        "results": results if is_target else f"{results}: {row}",
        "main_results": home_facts["main_results"] and is_target,
        "held": {OBJECT: None},
        "wrote": {OBJECT: None},
        "from_rerun": [],
        "not_ruled_to_differ": list(home_facts["not_ruled_to_differ"]),
        "walk": {**walk, "reading": reading},
        # the entry it shares its test read with: of which scenario, and the settings this
        # scenario adds to that entry's conditions
        "shares": {"scenario": HOME, "adds": [ROW] if is_floor else []},
    }
    return document, facts


def shared_read_faults(written):
    """`(faults, shared)` over the written entries, each `(document, facts)`. An entry that
    shares its test read with an entry of another scenario must have exactly one such entry:
    of that scenario, of its roster entry, benchmark version, corpus and split, stating the
    same test read as it was recorded (the path of the read's record and its hash). The two
    must sit at one set of conditions but for the settings the sharing entry's scenario
    adds, and the sharing entry must state every step of the other, but its score, in the
    same words."""
    homes = {}
    for document, facts in written:
        if "shares" in facts or read_of(facts) is None:
            continue
        homes.setdefault(_key(document, facts, document["coordinates"]["scenario"]), []).append(
            document
        )
    faults, shared = [], 0
    for document, facts in written:
        shares = facts.get("shares")
        if shares is None:
            continue
        shared += 1
        if shares["scenario"] == document["coordinates"]["scenario"]:
            faults.append(f"{facts['cell']}: shares a read within its own scenario")
            continue
        found = homes.get(_key(document, facts, shares["scenario"]), [])
        if len(found) != 1:
            faults.append(
                f"{facts['cell']}: {len(found)} entries of {shares['scenario']} state its "
                "test read at its coordinates"
            )
            continue
        other = found[0]
        own = copy.deepcopy(document["conditions"])
        for name in shares["adds"]:
            own["settings"].pop(name, None)
        if canon.canonical(own) != canon.canonical(other["conditions"]):
            faults.append(
                f"{facts['cell']}: its conditions are not those of the entry of "
                f"{shares['scenario']} it shares its read with"
            )
            continue
        stated = [canon.canonical(step) for step in document["steps"]]
        missing = [
            step["step"]
            for step in other["steps"]
            if step["step"] != "score" and canon.canonical(step) not in stated
        ]
        if missing:
            faults.append(
                f"{facts['cell']}: does not state the step(s) {missing} as the entry of "
                f"{shares['scenario']} does"
            )
    return faults, shared


def deprecated_faults(written):
    """The written entries, each named by its cell, that hold at any depth a field of a name
    the import never carries (`NEVER_CARRIED`): a count or a counter of the deprecated
    first per-sequence truth rule, or the block that compares that rule's truth with the
    replay's."""

    def keys(value):
        if isinstance(value, dict):
            for key, item in value.items():
                yield key
                yield from keys(item)
        elif isinstance(value, list):
            for item in value:
                yield from keys(item)

    faults = []
    for document, facts in written:
        found = sorted(set(keys(document)) & set(NEVER_CARRIED))
        if found:
            faults.append(f"{facts['cell']}: holds {', '.join(found)}")
    return faults


def _key(document, facts, scenario):
    where = document["coordinates"]
    return (
        scenario,
        where["entry"],
        where["benchmark"],
        where["rung"],
        where["variant"],
        where["seed"],
        where["split"],
        read_of(facts),
    )
