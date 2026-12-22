"""Table parity of the root-cause entries (plan D7; owner's rulings of 2026-12-17).

An earlier root-cause table holds pooled rows: one pooled table over the cases of a rung's
corpora, a file of the table's folder. The fixture writes such tables from its landed score
files with a stand-in pooling (`Earlier.rootcause_tables`, `pooled_again`), and the dry run
is given the same stand-in, as the command gives it the scoring program's calls. Each test
breaks a table in one way and reads what the check says.
"""

import json

import pytest
from test_import_entries import Earlier, _counts, _edit, _sha, pooled_again
from test_import_servicegraph import service_graph
from test_import_tracearms import ARM, per_trace, trace_arm

from tbharness.importer import dryrun, entries, pooled, referencerows, rootcause

CHECK = pooled.CHECK


@pytest.fixture
def earlier(tmp_path):
    return Earlier(tmp_path)


def _table(earlier, name="rca-x"):
    return earlier.folder / "bench/rootcause/tables" / name


def _restate(table):
    """Make a table's run record state the hashes of its files again."""

    def hashes(record):
        record["files"] = {name: _sha(table / name) for name in record["files"]}

    _edit(table / "run" / "results.json", hashes)


def _found(earlier, pool=pooled_again):
    """`pooled.differences` over the fixture's entries, as written, and the reference
    records the import makes of them."""
    importing = earlier.importing()
    written, reasons = dryrun._build(importing)
    validation = [
        path
        for path in entries.score_files(importing)
        if reasons.get(path.rpartition("/")[0]) == rootcause.VALIDATION_SCORING
    ]
    records, faults, _, _ = referencerows.build(
        importing, importing.reference_table, written, validation
    )
    assert faults == []
    return pooled.differences(importing, written, pool, referencerows.by_corpus(records))


def test_the_rows_of_a_case_level_table_come_back_from_the_entries(earlier):
    earlier.rootcause()
    earlier.rootcause_tables()
    differing, compared, reported = _found(earlier)
    assert differing == []
    # the summary and one pooled file by hash, one row, and one pooled file by content
    assert compared == 2 + 1 + 1
    assert reported == {
        "table folders": 1,
        "files with the hash their record states": 2,
        "rows made again from entries": {"case-level": 1, "service graph": 0, "per trace": 0},
        "pooled files given back by content": 1,
        "rows made again from reference records": {"per trace": 0, "topology": 0},
        "of the reading that is not migrated": {"rows": 0, "pooled files": 0},
        "groups of entries that no earlier table reads": [],
    }
    report = earlier.dry_run("a")
    assert report["checks"][CHECK] == {"count": 0, "of": 4, "examples": []}
    assert report["reported"][pooled.REPORTED] == reported
    assert report["not_run_yet"] == [] and report["passes"] is True
    # a table's registered hypotheses are never read into anything the dry run writes
    assert "hypotheses" not in json.dumps(report)


def test_an_import_with_no_root_cause_result_reads_no_table(earlier):
    report = earlier.dry_run("a")
    assert report["checks"][CHECK] == {"count": 0, "of": 0, "examples": []}
    assert report["reported"][pooled.REPORTED]["table folders"] == 0


@pytest.mark.parametrize(
    ("change", "fault", "count"),
    [
        # a number of the row that the entries do not give
        (lambda s: s["rows"][0]["metrics"].update(n_scores=4), "numbers are not those", 1),
        (lambda s: s["rows"][0].update(random={"ac@1": 0.3}), "numbers are not those", 1),
        # a row whose numbers the pooling gives none of
        (lambda s: s["rows"][0].pop("metrics"), "numbers are not those", 1),
        # a row of an arm, or at a reading, that no entry is at
        (lambda s: s["rows"][0].update(arm="rca/other"), "no entries state what the row", 2),
        (lambda s: s["rows"][0].update(reading="hop0"), "no entries state what the row", 2),
        (lambda s: s["rows"][0].update(rung="s"), "no entries state what the row", 2),
    ],
)
def test_a_row_the_entries_do_not_give_back_is_counted(earlier, change, fault, count):
    earlier.rootcause()
    earlier.rootcause_tables()
    _edit(_table(earlier) / "summary.json", change)
    _restate(_table(earlier))
    differing, _, _ = _found(earlier)
    # a row that is not made again leaves its pooled file given back by nothing
    assert len(differing) == count and fault in differing[0]
    assert earlier.dry_run("a")["checks"][CHECK]["count"] == count


def test_a_row_is_made_from_the_entries_of_the_tables_seeds(earlier):
    earlier.rootcause()
    earlier.rootcause_tables()
    _edit(
        _table(earlier) / "run" / "arguments.json",
        lambda d: d["arguments"].update(seeds=[0, 1, 2, 3]),
    )
    differing, _, _ = _found(earlier)
    assert "the table's seeds are not the entries' seeds" in differing[0]
    # in the order the table states: a pooling of the same scores in another order differs
    _edit(
        _table(earlier) / "run" / "arguments.json",
        lambda d: d["arguments"].update(seeds=[4, 3, 2, 1, 0]),
    )
    differing, _, _ = _found(earlier)
    # the row's numbers, its pooled table, and the file that then nothing gives back
    assert len(differing) == 3 and "numbers are not those its entries give" in differing[0]


def test_a_file_that_has_not_the_hash_its_record_states_is_counted(earlier):
    earlier.rootcause()
    earlier.rootcause_tables()
    _edit(
        _table(earlier) / "run" / "results.json",
        lambda d: d["files"].update({"summary.json": "0" * 64}),
    )
    differing, _, _ = _found(earlier)
    assert differing == ["rca-x: summary.json has not the hash the table's record states"]
    # a file the record names and the tag does not hold
    (_table(earlier) / "pooled-xs-0.json").unlink()
    differing, _, _ = _found(earlier)
    assert "rca-x: pooled-xs-0.json has not the hash the table's record states" in differing


def test_a_pooled_file_is_tied_to_its_row_by_content_and_not_by_name(earlier):
    """Owner's ruling, 2026-12-17."""
    earlier.rootcause()
    earlier.rootcause_tables()
    table = _table(earlier)
    (table / "pooled-xs-0.json").rename(table / "pooled-whatever.json")

    def renamed(record):
        record["files"]["pooled-whatever.json"] = record["files"].pop("pooled-xs-0.json")

    _edit(table / "run" / "results.json", renamed)
    assert _found(earlier)[0] == []
    # a file of another content is given back by no row, and the row's table is no file
    _edit(table / "pooled-whatever.json", lambda d: d["metrics"].update(n_scores=7))
    _restate(table)
    differing, _, _ = _found(earlier)
    assert sorted(fault.partition(": ")[2] for fault in differing) == [
        "pooled-whatever.json: no row of the table gives it back",
        "row 1 (rca-y, xs): its pooled table is no file of the table's folder",
    ]
    # numbers are compared as the bits of their double: a count written as a float is it
    _edit(table / "pooled-whatever.json", lambda d: d["metrics"].update(n_scores=5.0))
    _restate(table)
    assert _found(earlier)[0] == []


def test_a_group_of_entries_no_table_reads_is_reported_and_not_counted(earlier):
    """Owner's ruling, 2026-12-17."""
    earlier.rootcause()
    earlier.rootcause("rca/z")
    earlier.rootcause_tables()
    table = _table(earlier)
    summary = json.loads((table / "summary.json").read_text())
    (gone,) = [n for n, row in enumerate(summary["rows"]) if row["arm"] == "rca/z"]
    _edit(table / "summary.json", lambda d: d["rows"].pop(gone))
    (table / f"pooled-xs-{gone}.json").unlink()
    _edit(table / "run" / "results.json", lambda d: d["files"].pop(f"pooled-xs-{gone}.json"))
    _restate(table)
    differing, _, reported = _found(earlier)
    assert differing == []
    assert reported["groups of entries that no earlier table reads"] == [
        "rootcause-case: xs, rca-z"
    ]
    report = earlier.dry_run("a")
    assert report["checks"][CHECK]["count"] == 0 and report["passes"] is True


def test_a_row_of_the_reading_that_is_not_migrated_is_accounted_for_and_no_entrys(earlier):
    """Owner's ruling, 2026-12-17. The table holds a row of the reading and its pooled
    file; no entry carries a score of it. The row is made again from the landed score files
    the import lists as not migrated, so that the file is accounted for by its content."""
    trace_arm(earlier)
    earlier.rootcause_tables()
    summary = json.loads((_table(earlier) / "summary.json").read_text())
    stated = sorted((row["reading"], row["subtract"]) for row in summary["rows"])
    assert stated == [("hop0", "none"), ("hop0", "pre"), ("hop1", "none"), ("source", "none")]
    differing, compared, reported = _found(earlier)
    assert differing == []
    assert reported["rows made again from entries"]["case-level"] == 3
    assert reported["of the reading that is not migrated"] == {"rows": 1, "pooled files": 1}
    assert reported["pooled files given back by content"] == 3
    # five files by hash, three rows compared, four pooled files accounted for
    assert compared == 5 + 3 + 4
    # its file of another content is counted like any other
    (number,) = [n for n, row in enumerate(summary["rows"]) if row["reading"] == "hop1"]
    _edit(_table(earlier) / f"pooled-xs-{number}.json", lambda d: d.update(more=1))
    _restate(_table(earlier))
    differing, _, _ = _found(earlier)
    assert len(differing) == 2 and "its pooled table is no file" in differing[0]


def test_the_rows_of_a_per_trace_table_that_are_a_run_of_an_arm_come_back(earlier):
    per_trace(earlier)
    earlier.rootcause_tables()
    differing, _, reported = _found(earlier)
    assert differing == []
    # the two roster entries of the arm give their own row each, from one carried file
    assert reported["rows made again from entries"]["per trace"] == 2
    # the rows under the reading that is not migrated are made from the landed files: the
    # arm's configuration at the case level, its row per trace, and the row the scorer
    # computed under that reading with no run of the arm
    assert reported["of the reading that is not migrated"] == {"rows": 3, "pooled files": 3}
    # the rows that are no run of an arm come back from the reference records: the two the
    # scorer computed with no prediction, and the one from another entry's case ranking
    assert reported["rows made again from reference records"] == {"per trace": 3, "topology": 0}
    # three at the case level; per trace, two of the entries and three of the records
    assert reported["pooled files given back by content"] == 3 + 2 + 3
    report = earlier.dry_run("a")
    assert _counts(report)[CHECK] == 0
    # the rows of seed 4's reference record are not computed again: its truth is not held
    assert report["not_run_yet"] == [] and report["passes"] is False
    assert _counts(report)[referencerows.NOT_COMPUTED] == 3
    # a row of an arm that names no entry's own row
    table = _table(earlier, "rca-trace-x")
    summary = json.loads((table / "summary.json").read_text())
    (number,) = [n for n, row in enumerate(summary["rows"]) if row["row"] == f"{ARM}/source"]
    _edit(table / "summary.json", lambda d: d["rows"][number].update(row=f"{ARM}/other"))
    _restate(table)
    differing, _, _ = _found(earlier)
    # the row is counted, and so is its pooled file, which no row gives back now: every
    # pooled file of a per-trace folder is accounted for, as of a case-level one
    assert differing == [
        f"rca-trace-x: row {number + 1} ({ARM}/other, xs): no entries name the row as their own",
        f"rca-trace-x: pooled-xs-{number}.json: no row of the table gives it back",
    ]


def test_a_per_trace_row_of_fewer_seeds_than_its_entries_is_counted(earlier):
    per_trace(earlier)
    earlier.rootcause_tables()
    table = _table(earlier, "rca-trace-x")
    summary = json.loads((table / "summary.json").read_text())
    (number,) = [n for n, row in enumerate(summary["rows"]) if row["row"] == f"{ARM}/hop0"]
    _edit(table / "summary.json", lambda d: d["rows"][number].update(n_seeds=4))
    _restate(table)
    differing, _, _ = _found(earlier)
    assert "the row's seeds are not the entries' seeds" in differing[0]


def test_a_service_graphs_row_comes_back_and_the_topologys_beside_it(earlier):
    service_graph(earlier)
    earlier.rootcause_tables()
    differing, _, reported = _found(earlier)
    assert differing == []
    assert reported["rows made again from entries"] == {
        "case-level": 1,
        "service graph": 1,
        "per trace": 0,
    }
    assert reported["rows made again from reference records"] == {"per trace": 0, "topology": 1}
    _edit(_table(earlier) / "summary.json", lambda d: d["graph_rows"][0].update(n_cases=9))
    _restate(_table(earlier))
    differing, _, _ = _found(earlier)
    assert len(differing) == 1 and "graph row 1" in differing[0]
    # a graph row of other seeds than the entries'
    _edit(_table(earlier) / "summary.json", lambda d: d["graph_rows"][0].update(seeds=[0, 1]))
    _restate(_table(earlier))
    assert "the row's seeds are not the entries' seeds" in _found(earlier)[0][0]


def test_the_pooling_is_given_the_scores_the_entries_carry(earlier):
    """The check hands the pooling the carried scores, by scenario and call, with the
    bootstrap the table's record states."""
    per_trace(earlier)
    earlier.rootcause_tables()
    calls = []

    def recording(benchmark, scenario, call, groups, more):
        calls.append((benchmark, scenario, call, sorted(groups), more))
        return pooled_again(benchmark, scenario, call, groups, more)

    assert _found(earlier, recording)[0] == []
    more = {"bootstrap_b": 2000, "bootstrap_seed": 0}
    assert [found[:3] for found in calls] == [
        ("0.3.0", "rootcause-trace", "pool_rca_trace"),
        ("0.3.0", "rootcause-case", "pool_rca"),
    ]
    assert all(found[4] == more for found in calls)
    # per trace, the arm's three rows and the four that are no run of it; at the case
    # level, its four configurations
    assert len(calls[0][3]) == 3 + 4 and len(calls[1][3]) == 4
