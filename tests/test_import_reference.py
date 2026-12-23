"""The reference rows of the import, and the reference records it writes of them
(`docs/reference-records.md`; the form was approved by the owner on 2026-12-18).

A landed root-cause score file holds, beside its own numbers, copies of numbers the scorer
computed with no prediction, and per trace the rows it computed from another roster entry's
case ranking. The import records each once per corpus and scenario. Each test here breaks
one thing and reads what the check `reference rows`, or the table check, says."""

import copy
import json

import pytest
from test_import_entries import NAME, SEEDS, Earlier, _counts, _edit, _sha, pooled_again
from test_import_pooled import _restate, _table
from test_import_servicegraph import service_graph
from test_import_tracearms import ARM, FOLDER, held_ranking, per_trace

from tbharness import canon
from tbharness.importer import dryrun, entries, pooled, referencerows, rootcause
from tbharness.importer.source import ImportRefused
from tbharness.record import reference

CHECK = referencerows.CHECK
TRACE, CASE, GRAPH = "rootcause-trace", "rootcause-case", "rootcause-servicegraph"


@pytest.fixture
def earlier(tmp_path):
    return Earlier(tmp_path)


def _built(earlier, change=None):
    """`referencerows.build` over the fixture's entries, after `change(written)`."""
    importing = earlier.importing()
    written, reasons = dryrun._build(importing)
    validation = [
        path
        for path in entries.score_files(importing)
        if reasons.get(path.rpartition("/")[0]) == rootcause.VALIDATION_SCORING
    ]
    if change is not None:
        change(written)
    return referencerows.build(importing, importing.reference_table, written, validation)


def _per_trace(written, seed=1, entry=ARM):
    """The per-trace entry of a roster entry on one corpus, of the written entries."""
    (found,) = [
        document
        for document, _ in written
        if document["coordinates"]["scenario"] == TRACE
        and document["coordinates"]["entry"] == entry
        and document["coordinates"]["seed"] == seed
    ]
    return found


def _rows(document):
    return document["scores"]["per-trace"]["output"]["rows"]


# ---- the tracked table ----------------------------------------------------------------------


def test_the_table_of_this_repository_names_the_rows_the_document_gives(tmp_path):
    table = referencerows.load(entries.Path(__file__).parents[1], "predecessor-2026-11-14")
    assert [(row["scenario"], row["name"], row["landed_as"]) for row in table["rows"]] == [
        (CASE, "control/random", "random"),
        (TRACE, "control/trace-random", "control/trace-random"),
        (TRACE, "control/trace-callees", "control/trace-callees/hop0"),
        (TRACE, "floor/trace-topology", "floor/trace-topology/hop0"),
        (GRAPH, "floor/topology", "floor_topology"),
    ]
    # no row of the reading that is not migrated is named
    assert not any(row["landed_as"].endswith("/hop1") for row in table["rows"])
    (spread,) = table["broadcast"]
    assert spread["prefix"] == "broadcast/" and spread["ranking"] == "source_ranking_sha256"


@pytest.mark.parametrize(
    "old, new, fault",
    [
        ('held_as = "block"\nmode = "random"', 'held_as = "file"\nmode = "random"', "held_as is"),
        ('name = "control/random"', 'name = "Control Random"', "is not a reference row's name"),
        ('name = "control/trace-callees"', 'name = "control/trace-random"', "is given twice"),
        ('mode = "callees"\n', "", "does not hold exactly the fields"),
        ('scenario = "rootcause-case"', 'scenario = "structure-population"', "no root-cause"),
        ('follows_the_window = ["c"]\n\n[[rows]]', 'follows_the_window = "c"\n\n[[rows]]', "list"),
        (
            'reading = "none"\nfollows_the_window = []',
            'reading = "x"\nfollows_the_window = []',
            "a block has",
        ),
        ("[[broadcast]]", "[[broadcast]]\nmore = 1", "does not hold exactly the fields"),
    ],
)
def test_a_table_that_is_not_one_is_refused_naming_the_fault(earlier, old, new, fault):
    where = earlier.root / "imports" / NAME / referencerows.FILE
    text = where.read_text()
    assert old in text
    where.write_text(text.replace(old, new, 1))
    with pytest.raises(ImportRefused, match=fault):
        referencerows.load(earlier.root, NAME)
    where.unlink()
    with pytest.raises(ImportRefused, match="does not exist"):
        referencerows.load(earlier.root, NAME)


# ---- the records ----------------------------------------------------------------------------


def test_the_dry_run_writes_a_reference_record_for_each_corpus_and_scenario(earlier):
    per_trace(earlier)
    report = earlier.dry_run("a")
    assert _counts(report)[CHECK] == 0
    # per corpus: three copies of the case-level block (the arm's three migrated
    # configurations), and of the per-trace file three rows that are no run of the arm
    of = len(SEEDS) * (3 + 3) + 2 * len(SEEDS)
    assert report["checks"][CHECK]["of"] == of
    found = report["reported"][dryrun.REFERENCE_RECORDS]
    assert found["records"] == {CASE: len(SEEDS), TRACE: len(SEEDS)}
    assert found["records written"] == 2 * len(SEEDS)
    assert (found["rows"], found["broadcast rows"]) == (3 * len(SEEDS), len(SEEDS))

    out = earlier.tmp / "out-a"
    (path,) = (out / "record/_reference" / TRACE / "0.3.0/xs/latent/seed=1").glob("*.json")
    record = json.loads(path.read_bytes())
    assert path.name == reference.file_name(record) and reference.problems(out) == []
    assert [(row["name"], row["reading"], row["landed_as"]) for row in record["rows"]] == [
        ("control/trace-callees", "upstream-closure", "control/trace-callees/hop0"),
        ("control/trace-random", None, "control/trace-random"),
    ]
    callees = record["rows"][0]
    assert callees["computed"] == {
        "mode": "callees",
        "select": "post-nonok",
        "cap": 0,
        "max_len": 64,
        "bootstrap": {"b": 2000, "seed": 0, "level": 0.95},
    }
    # held whole at the context length of the file it was read from, which is two entries'
    score = (
        f"bench/rootcause/results/xs/latent/seed=1/{ARM.replace('/', '-')}/trace/score-trace.json"
    )
    assert list(callees["by_context"]) == ["1"] and callees["by_context"]["1"]["c"] == 1
    assert [(c["path"], c["context"]) for c in callees["copies"]] == [(score, "1")]
    (spread,) = record["broadcast"]
    ranking = earlier.rc_corpus(1) / ARM.replace("/", "-") / "ranking.json"
    assert (spread["entry"], spread["ranking"]) == (ARM, canon.PREFIX + _sha(ranking))
    # nothing of the reading that is not migrated is a record's number
    assert "hop1" not in path.read_text()
    # the case-level record: one block, read from every case-level score file of the corpus
    (path,) = (out / "record/_reference" / CASE / "0.3.0/xs/latent/seed=1").glob("*.json")
    (row,) = json.loads(path.read_bytes())["rows"]
    assert (row["name"], row["computed"], list(row["by_context"])) == (
        "control/random",
        {"mode": "random"},
        ["none"],
    )
    assert len(row["copies"]) == 3 and row["by_context"]["none"] == {"ac@1": 0.2, "n_candidates": 5}


def test_the_topology_row_of_a_validation_scoring_is_recorded_too(earlier):
    """Owner's ruling, 2026-12-18: the corpus a cut was chosen on has a service-graph
    reference record, whose copy names the score file the import lists as not imported."""
    service_graph(earlier)
    report = earlier.dry_run("a")
    assert _counts(report)[CHECK] == 0
    assert report["reported"][dryrun.REFERENCE_RECORDS]["records"][GRAPH] == len(SEEDS)
    out = earlier.tmp / "out-a"
    (path,) = (out / "record/_reference" / GRAPH / "0.3.0/xs/latent/seed=0").glob("*.json")
    (row,) = json.loads(path.read_bytes())["rows"]
    (copied,) = row["copies"]
    assert (row["name"], row["landed_as"]) == ("floor/topology", "floor_topology")
    assert copied["path"].endswith("graph-val/score-service.json")
    not_imported = json.loads((out / dryrun.NOT_IMPORTED).read_text())["not_imported"]
    (listed,) = [f for f in not_imported if f["reason"] == rootcause.VALIDATION_SCORING]
    assert copied["path"] in listed["files"]
    # a test scoring's corpus names the entry's score file
    (path,) = (out / "record/_reference" / GRAPH / "0.3.0/xs/latent/seed=1").glob("*.json")
    ((copied,),) = [row["copies"] for row in json.loads(path.read_bytes())["rows"]]
    assert copied["path"].endswith("graph-test/score-service.json")


def test_a_case_level_family_alone_leaves_nothing_not_run(earlier):
    """A case-level ranking, scored again, gives the `random` block back with its own
    numbers, so the reference rows of the case level are computed again already."""
    earlier.rootcause()
    report = earlier.dry_run("a")
    assert _counts(report)[CHECK] == 0
    assert report["not_run_yet"] == [] and report["passes"] is True


# ---- what the check counts ------------------------------------------------------------------


def test_a_row_that_is_nothing_the_import_knows_is_counted(earlier):
    per_trace(earlier)

    def unknown(written):
        rows = _rows(_per_trace(written))
        rows["control/trace-other"] = copy.deepcopy(rows["control/trace-random"])

    (fault,) = _built(earlier, unknown)[1]
    assert "the row control/trace-other is no reading of its arm, no broadcast row" in fault


def test_a_score_file_without_a_row_the_table_names_is_counted(earlier):
    per_trace(earlier)
    (fault,) = _built(earlier, lambda w: _rows(_per_trace(w)).pop("control/trace-random"))[1]
    assert "holds no row control/trace-random (control/trace-random)" in fault
    # at the case level, a block
    earlier.rootcause()

    def no_block(written):
        for document, _ in written:
            if document["coordinates"] | {"seed": 1} == document["coordinates"]:
                document["scores"].get("case-level", {}).get("output", {}).pop("random", None)

    faults = _built(earlier, no_block)[1]
    assert faults and all("holds no block random (control/random)" in f for f in faults)


def test_a_file_scored_for_its_arm_alone_is_not_asked_for_the_rows(earlier):
    """The earliest-error control's per-trace file holds its own rows only."""
    per_trace(earlier)

    def alone(written):
        rows = _rows(_per_trace(written))
        for name in [name for name in rows if not name.startswith(f"{ARM}/")]:
            del rows[name]

    records, faults, _, _ = _built(earlier, alone)
    assert faults == []
    assert not any(r["scenario"] == TRACE and r["corpus"]["seed"] == 1 for r in records)


def test_a_row_of_another_mode_than_the_table_gives_it_is_counted(earlier):
    per_trace(earlier)
    (fault,) = _built(
        earlier, lambda w: _rows(_per_trace(w))["control/trace-random"].update(mode="callees")
    )[1]
    assert "the row control/trace-random is of mode 'callees'" in fault
    (fault,) = _built(earlier, lambda w: _rows(_per_trace(w))[f"{ARM}/hop0"].update(mode="random"))[
        1
    ]
    assert f"its arm's row {ARM}/hop0 is not of mode arm" in fault


def _another_file(written, context, change):
    """A second score file on seed 1's corpus: another arm's, with the same rows that are no
    run of an arm, computed at a context length and changed by `change(rows)`."""
    document = copy.deepcopy(_per_trace(written))
    document["coordinates"]["entry"] = "rca/other"
    document["scores"]["per-trace"]["source"]["path"] += ".other"
    rows = _rows(document)
    for name in [name for name in rows if name.startswith(f"{ARM}/")]:
        del rows[name]
    for row in rows.values():
        row["c"] = context
    change(rows)
    document["unscored"] |= {"row": None, "other_readings": {}}
    written.append((document, {}))


def test_two_copies_at_one_context_length_may_not_differ_at_all(earlier):
    per_trace(earlier)
    records, faults, _, _ = _built(earlier, lambda w: _another_file(w, 1, lambda rows: None))
    assert faults == []
    (record,) = [r for r in records if r["scenario"] == TRACE and r["corpus"]["seed"] == 1]
    assert [len(row["copies"]) for row in record["rows"]] == [2, 2]

    def differing(rows):
        rows["control/trace-random"]["metrics"]["s@1"] = 0.21

    (fault,) = _built(earlier, lambda w: _another_file(w, 1, differing))[1]
    assert "control/trace-random: its 2 copies at context 1 have 2 contents" in fault


def test_two_copies_at_two_context_lengths_differ_only_in_what_follows_the_window(earlier):
    per_trace(earlier)
    records, faults, _, counts = _built(earlier, lambda w: _another_file(w, 2, lambda rows: None))
    assert faults == []
    (record,) = [r for r in records if r["scenario"] == TRACE and r["corpus"]["seed"] == 1]
    # the row is held whole at each context length, as the scorer wrote it
    callees = record["rows"][0]
    assert list(callees["by_context"]) == ["1", "2"]
    assert [callees["by_context"][c]["c"] for c in ("1", "2")] == [1, 2]
    assert [c["context"] for c in callees["copies"]] == ["1", "2"]
    assert counts["per-trace rows by how many context lengths hold them"] == {"1": 8, "2": 2}

    def differing(rows):
        rows["control/trace-callees/hop0"]["counts"]["n_candidates"] = 8

    (fault,) = _built(earlier, lambda w: _another_file(w, 2, differing))[1]
    assert (
        "control/trace-callees: its copies at contexts 1 and 2 differ in counts, which the "
        "table does not list as following the window" in fault
    )


def test_a_broadcast_row_names_the_case_level_prediction_of_its_roster_entry(earlier):
    per_trace(earlier)

    def another_ranking(written):
        _rows(_per_trace(written))[f"broadcast/{ARM}"]["source_ranking_sha256"] = "c" * 64

    (fault,) = _built(earlier, another_ranking)[1]
    assert (
        f"broadcast/{ARM}: the ranking it names is not the case-level prediction of {ARM}" in fault
    )

    def no_such_entry(written):
        rows = _rows(_per_trace(written))
        rows["broadcast/rca/nobody"] = rows.pop(f"broadcast/{ARM}")

    (fault,) = _built(earlier, no_such_entry)[1]
    assert "is not the case-level prediction of rca/nobody on that corpus" in fault


def test_a_row_named_after_another_reading_than_the_table_gives_it_is_counted(earlier):
    per_trace(earlier)
    where = earlier.root / "imports" / NAME / referencerows.FILE
    where.write_text(
        where.read_text().replace('reading = "upstream-closure"', 'reading = "source"')
    )
    faults = _built(earlier)[1]
    assert len(faults) == len(SEEDS)
    assert "the row control/trace-callees/hop0 is not named after the reading source" in faults[0]


# ---- the earlier tables, made again from the records ----------------------------------------


def _differing(earlier):
    importing = earlier.importing()
    written, _ = dryrun._build(importing)
    records = referencerows.build(importing, importing.reference_table, written, [])[0]
    return pooled.differences(importing, written, pooled_again, referencerows.by_corpus(records))[0]


def _number(table, name):
    summary = json.loads((table / "summary.json").read_text())
    (number,) = [n for n, row in enumerate(summary["rows"]) if row["row"] == name]
    return number


def test_a_reference_row_of_a_table_comes_back_from_the_records_or_is_counted(earlier):
    per_trace(earlier)
    earlier.rootcause_tables()
    assert _differing(earlier) == []
    table = _table(earlier, "rca-trace-x")
    number = _number(table, "control/trace-random")
    _edit(table / "summary.json", lambda d: d["rows"][number]["metrics"].update(of="other"))
    _restate(table)
    assert _differing(earlier) == [
        f"rca-trace-x: row {number + 1} (control/trace-random, xs): its numbers are not "
        "those its reference records give"
    ]


def test_the_counts_of_a_per_trace_row_are_the_sums_over_its_seeds(earlier):
    per_trace(earlier)
    earlier.rootcause_tables()
    table = _table(earlier, "rca-trace-x")
    for name, source in ((f"broadcast/{ARM}", "reference records"), (f"{ARM}/hop0", "entries")):
        number = _number(table, name)
        _edit(
            table / "summary.json",
            lambda d, n=number: d["rows"][n]["counts"].update(n_candidates=7),
        )
        _restate(table)
        assert _differing(earlier) == [
            f"rca-trace-x: row {number + 1} ({name}, xs): its counts are not the sums its "
            f"{source} give"
        ]
        _edit(
            table / "summary.json",
            lambda d, n=number: d["rows"][n]["counts"].update(n_candidates=7 * len(SEEDS)),
        )
        _restate(table)
    assert _differing(earlier) == []


def test_a_shared_row_is_read_from_the_first_arm_the_table_names_that_carries_it(earlier):
    """The earlier report read every row that is no run of an arm from one arm's score
    files. A table that names no such arm has rows nothing can give back."""
    per_trace(earlier)
    earlier.rootcause_tables()
    table = _table(earlier, "rca-trace-x")
    _edit(table / "run" / "arguments.json", lambda d: d["arguments"].update(arms=["rca/nobody"]))
    differing = _differing(earlier)
    carried = [found for found in differing if "no arm the table names carries the row" in found]
    # the two reference rows, the broadcast row, and the row of the reading not migrated
    assert len(carried) == 4
    # and their pooled files are files no row gives back
    assert sum("no row of the table gives it back" in found for found in differing) == 4


def test_a_pooled_file_of_a_per_trace_table_that_no_row_gives_back_is_counted(earlier):
    per_trace(earlier)
    earlier.rootcause_tables()
    table = _table(earlier, "rca-trace-x")
    (table / "pooled-xs-stray.json").write_text(json.dumps({"metrics": {"of": "nothing"}}))
    _edit(table / "run" / "results.json", lambda d: d["files"].update({"pooled-xs-stray.json": ""}))
    _restate(table)
    assert _differing(earlier) == [
        "rca-trace-x: pooled-xs-stray.json: no row of the table gives it back"
    ]


def test_the_topology_row_beside_a_service_graph_comes_back_or_is_counted(earlier):
    service_graph(earlier)
    earlier.rootcause_tables()
    importing = earlier.importing()
    written, reasons = dryrun._build(importing)
    records = _built(earlier)[0]
    found = pooled.differences(importing, written, pooled_again, referencerows.by_corpus(records))
    assert found[0] == []
    _edit(
        _table(earlier) / "summary.json",
        lambda d: d["graph_rows"][0]["floor_topology"].update(of="other"),
    )
    _restate(_table(earlier))
    found = pooled.differences(importing, written, pooled_again, referencerows.by_corpus(records))
    assert len(found[0]) == 1
    assert "its floor_topology is not what the reference records give" in found[0][0]
    # without the records of the test seeds' corpora the row cannot be made
    without = [r for r in records if r["scenario"] != GRAPH]
    found = pooled.differences(importing, written, pooled_again, referencerows.by_corpus(without))
    assert any("has no reference record of floor_topology" in f for f in found[0])


# ---- computed again from truth --------------------------------------------------------------


def _again(earlier, change=None, table=None, score=None, records_change=None):
    """`referencerows.computed_again` over the fixture's records, after `change(written)`
    and `records_change(records)`, with the fixture's stand-in for the scoring calls or
    `score`."""
    importing = earlier.importing()
    written, reasons = dryrun._build(importing)
    validation = [
        path
        for path in entries.score_files(importing)
        if reasons.get(path.rpartition("/")[0]) == rootcause.VALIDATION_SCORING
    ]
    records = referencerows.build(importing, importing.reference_table, written, validation)[0]
    if change is not None:
        change(written)
    if records_change is not None:
        records_change(records)
    return referencerows.computed_again(
        records,
        table or importing.reference_table,
        importing.targets_table,
        written,
        score or earlier.reference_again,
    )


def _why(not_computed):
    return sorted({name.rpartition(": ")[2] for name in not_computed})


def test_a_per_trace_row_is_computed_on_the_selection_of_a_held_ranking(earlier):
    """One call a corpus and context length. It is given the held per-trace ranking, for
    its selection, and the case-level prediction of each broadcast row's roster entry; it
    is asked each row in the mode the table gives it, with the scorer's flag set for the
    reading `upstream-closure` and for no other row."""
    per_trace(earlier)
    asked = []

    def recording(benchmark, scenario, corpus, scored_object, call, files, arguments):
        asked.append((benchmark, scenario, corpus["seed"], scored_object, call, files, arguments))
        return earlier.reference_again(
            benchmark, scenario, corpus, scored_object, call, files, arguments
        )

    differing, compared, not_computed, held, _ = _again(earlier, score=recording)
    # two rows and a broadcast row a corpus; seed 4's truth is not held
    assert (differing, compared, held) == ([], 12, 15)
    assert len(not_computed) == 3 and _why(not_computed) == ["the corpus's truth is not held"]
    assert all("seed 4" in name for name in not_computed)
    # the case-level record asks nothing: its block comes back with every ranking
    assert [found[:5] for found in asked] == [
        ("0.3.0", TRACE, seed, "per-trace", "reference_rows_trace") for seed in SEEDS
    ]
    files, arguments = asked[1][5:]
    assert arguments == {
        "selection_of": "selection-of.json",
        "rows": {
            "control/trace-callees/hop0": {"mode": "callees", "hop0": True},
            "control/trace-random": {"mode": "random", "hop0": False},
        },
        "broadcast": {f"broadcast/{ARM}": "broadcast-0.json"},
        "bootstrap_b": 2000,
        "bootstrap_seed": 0,
    }
    assert {name: entries.Path(file) for name, file in files.items()} == {
        "selection-of.json": held_ranking(earlier, 1),
        "broadcast-0.json": earlier.rc_corpus(1) / FOLDER / "ranking.json",
    }


def test_a_row_that_does_not_come_back_as_recorded_is_counted_and_named(earlier):
    per_trace(earlier)

    def one_differs(benchmark, scenario, corpus, scored_object, call, files, arguments):
        output = earlier.reference_again(
            benchmark, scenario, corpus, scored_object, call, files, arguments
        )
        if output is not None and corpus["seed"] == 2:
            output["rows"]["control/trace-callees/hop0"]["metrics"]["s@1"] += 1e-15
        return output

    differing, compared, *_ = _again(earlier, score=one_differs)
    assert compared == 12 and differing == [
        f"{TRACE} · 0.3.0 · xs · latent · seed 2: control/trace-callees/hop0 at context 1"
    ]

    def one_missing(benchmark, scenario, corpus, scored_object, call, files, arguments):
        output = earlier.reference_again(
            benchmark, scenario, corpus, scored_object, call, files, arguments
        )
        if output is not None and corpus["seed"] == 3:
            del output["rows"]["control/trace-random"]
        return output

    (missing,) = _again(earlier, score=one_missing)[0]
    assert missing.endswith("seed 3: control/trace-random at context 1")
    # and the dry run counts it under its own check
    report = earlier.dry_run("a", score_reference=one_differs)
    assert report["checks"][referencerows.RESCORING]["count"] == 1


def test_a_broadcast_row_is_compared_without_the_field_added_after_scoring(earlier):
    """The earlier harness named the ranking in a broadcast row after the scorer had
    returned it, so the scorer's own output holds no such field: one that did would not be
    the row the scorer computes."""
    per_trace(earlier)

    def with_the_field(benchmark, scenario, corpus, scored_object, call, files, arguments):
        output = earlier.reference_again(
            benchmark, scenario, corpus, scored_object, call, files, arguments
        )
        for name in arguments["broadcast"] if output is not None else ():
            output["rows"][name]["source_ranking_sha256"] = "c" * 64
        return output

    differing, compared, *_ = _again(earlier, score=with_the_field)
    assert compared == 12 and len(differing) == 4
    assert all(f"broadcast/{ARM} at context 1" in name for name in differing)


def test_a_row_is_computed_at_each_context_length_it_is_held_at(earlier):
    """A corpus two arms read at two context lengths has its rows computed twice, each on
    the selection of a ranking held for a score file that gave the row at that length."""
    per_trace(earlier)
    importing = earlier.importing()
    written, _ = dryrun._build(importing)

    def other_arm(written):
        document = copy.deepcopy(_per_trace(written))
        document["coordinates"]["entry"] = "rca/other"
        document["scores"]["per-trace"]["source"]["path"] += ".other"
        rows = _rows(document)
        for name in [name for name in rows if name.startswith(f"{ARM}/")]:
            del rows[name]
        for row in rows.values():
            row["c"] = 2
        document["unscored"] |= {"row": None, "other_readings": {}}
        ranking = earlier.tmp / "other-ranking.json"
        ranking.write_text(json.dumps({"c": 2}))
        written.append((document, {"held": {"per-trace": ranking}}))

    other_arm(written)
    records = referencerows.build(importing, importing.reference_table, written, [])[0]
    contexts = []

    def at_its_own(benchmark, scenario, corpus, scored_object, call, files, arguments):
        context = json.loads(entries.Path(files["selection-of.json"]).read_text())["c"]
        contexts.append((corpus["seed"], context))
        (record,) = [r for r in records if r["scenario"] == scenario and r["corpus"] == corpus]
        rows = {}
        for item in (*record["rows"], *record["broadcast"]):
            row = dict(item["by_context"][str(context)])
            row.pop("source_ranking_sha256", None)
            rows[item["landed_as"]] = row
        return {"rows": rows}

    differing, compared, not_computed, held, trusted = referencerows.computed_again(
        records, importing.reference_table, importing.targets_table, written, at_its_own
    )
    assert (differing, not_computed, trusted) == ([], [], {}) and compared == held == 15 + 3
    assert sorted(contexts) == [(0, 1), (1, 1), (1, 2), (2, 1), (3, 1), (4, 1)]


def test_a_row_with_nothing_held_to_compute_it_from_is_counted_with_the_reason(earlier):
    per_trace(earlier)

    def no_ranking(written):
        for document, facts in written:
            if document["coordinates"]["scenario"] == TRACE:
                facts["held"]["per-trace"] = None

    differing, compared, not_computed, held, _ = _again(earlier, no_ranking)
    assert (differing, compared, held) == ([], 0, 15) and len(not_computed) == 15
    assert _why(not_computed) == ["no per-trace ranking is held to take the selection from"]

    def no_case_ranking(written):
        for document, facts in written:
            where = document["coordinates"]
            if (where["scenario"], where["seed"]) == (CASE, 1):
                facts["held"]["case-level"] = None

    differing, compared, not_computed, held, _ = _again(earlier, no_case_ranking)
    assert (differing, compared, held) == ([], 11, 15)
    assert _why(not_computed) == [
        "the case-level ranking it names is not held",
        "the corpus's truth is not held",
    ]
    (named,) = [name for name in not_computed if "seed 1" in name]
    assert f"broadcast/{ARM} at context 1" in named


def test_a_row_of_another_rung_that_nothing_computed_is_reported_and_not_counted(earlier):
    """Computing the rows of rung xs again is the test, and the rows of the other rungs are
    trusted by extrapolation (owner's ruling, 2026-12-23): one that a host cannot compute
    is given back by rung, to be reported, and is in neither count. A row that is computed
    and differs is counted at any rung."""
    per_trace(earlier)
    assert referencerows.RECOMPUTED == ("xs",)

    def at_rung_s(records):
        # the corpora of seed 2, whose truth is held, and of seed 4, whose truth is not
        for record in records:
            if record["corpus"]["seed"] in (2, 4):
                record["corpus"]["rung"] = "s"

    def held_as_in_the_fixture(benchmark, scenario, corpus, *rest):
        # every score file of the fixture sits under rung xs
        return earlier.reference_again(benchmark, scenario, {**corpus, "rung": "xs"}, *rest)

    differing, compared, not_computed, held, trusted = _again(
        earlier, score=held_as_in_the_fixture, records_change=at_rung_s
    )
    # rung xs: seeds 0, 1 and 3, three rows each, all computed; seed 2's are computed too
    assert (differing, compared, not_computed, held) == ([], 12, [], 9)
    assert sorted(trusted) == ["s"] and len(trusted["s"]) == 3
    assert all(
        name.startswith(f"{TRACE} · 0.3.0 · s · latent · seed 4: ")
        and name.endswith("the corpus's truth is not held")
        for name in trusted["s"]
    )

    def one_differs(benchmark, scenario, corpus, *rest):
        output = held_as_in_the_fixture(benchmark, scenario, corpus, *rest)
        if output is not None and corpus["seed"] == 2:
            output["rows"]["control/trace-callees/hop0"]["metrics"]["s@1"] += 1e-15
        return output

    differing, *_ = _again(earlier, score=one_differs, records_change=at_rung_s)
    assert differing == [
        f"{TRACE} · 0.3.0 · s · latent · seed 2: control/trace-callees/hop0 at context 1"
    ]


def test_the_dry_run_reports_the_trusted_rows_and_does_not_count_them(earlier, monkeypatch):
    """The dry run passes with rows of a trusted rung not computed, and says how many by
    rung. The fixture's corpora are all of rung xs, where a row not computed keeps the dry
    run from passing; here another rung is named as the one to compute again, so that the
    rows of seed 4, whose truth is not held, are rows of a trusted rung."""
    per_trace(earlier)
    report = earlier.dry_run("a")
    assert report["checks"][referencerows.NOT_COMPUTED]["count"] == 3
    assert report["reported"][referencerows.TRUSTED] == {"rows": 0, "by_rung": {}, "examples": []}
    assert report["passes"] is False

    monkeypatch.setattr(referencerows, "RECOMPUTED", ("s",))
    report = earlier.dry_run("b")
    assert report["checks"][referencerows.NOT_COMPUTED] == {"count": 0, "of": 0, "examples": []}
    assert report["checks"][referencerows.RESCORING] == {"count": 0, "of": 12, "examples": []}
    trusted = report["reported"][referencerows.TRUSTED]
    assert (trusted["rows"], trusted["by_rung"]) == (3, {"xs": 3})
    assert all(
        "seed 4" in example and example.endswith("the corpus's truth is not held")
        for example in trusted["examples"]
    )
    assert report["passes"] is True


def test_the_topology_row_of_a_service_graph_is_computed_from_truth_alone(earlier):
    service_graph(earlier)
    asked = []

    def recording(benchmark, scenario, corpus, scored_object, call, files, arguments):
        asked.append((scenario, corpus["seed"], scored_object, call, files, arguments))
        return earlier.reference_again(
            benchmark, scenario, corpus, scored_object, call, files, arguments
        )

    differing, compared, not_computed, held, _ = _again(earlier, score=recording)
    assert (differing, compared, held) == ([], 4, 5)
    # the corpus a cut was chosen on is asked too: its record is of a validation scoring
    assert asked == [(GRAPH, seed, "graph", "score_topology", {}, {}) for seed in SEEDS]
    assert not_computed == [
        f"{GRAPH} · 0.3.0 · xs · latent · seed 4: floor/topology: the corpus's truth is not held"
    ]

    def another(benchmark, scenario, corpus, scored_object, call, files, arguments):
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "auroc": 0.5}

    differing, compared, *_ = _again(earlier, score=another)
    assert compared == 5 and len(differing) == 5
    assert differing[0] == f"{GRAPH} · 0.3.0 · xs · latent · seed 0: floor/topology"


def test_a_block_that_no_call_computes_from_truth_is_counted(earlier):
    service_graph(earlier)
    table = copy.deepcopy(earlier.importing().reference_table)
    (row,) = [row for row in table["rows"] if row["scenario"] == GRAPH]
    row["mode"] = "another"
    differing, compared, not_computed, held, _ = _again(earlier, table=table)
    assert (differing, compared, held) == ([], 0, 5)
    assert _why(not_computed) == ["no call computes it from truth"]
