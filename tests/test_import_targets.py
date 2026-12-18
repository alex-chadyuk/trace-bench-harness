"""The root-cause roster of version 0 and its target configurations (owner's rulings,
2026-12-05 and 2026-12-17; `docs/import-root-cause.md`).

"One target configuration per roster entry and axis ... the dry run declares exactly those as
first benchmarking conditions and stops at an arm with several landed conditions and no
target." The table is held against the tag, and each test below breaks the table or the
earlier records in one way."""

import json
from pathlib import Path

import pytest

from tbharness import cli
from tbharness.importer import classify, targets
from tbharness.importer.source import ImportRefused

ROOT = Path(__file__).resolve().parents[1]
REAL = "predecessor-2026-11-14"
NAME = "earlier-2026"
TREE = "bench/rootcause"
SOURCE = f"""
repository = "https://example.org/earlier-harness"
commit = "{"9" * 40}"
tag = "submitted"
exported = ["results"]

[trees]
structure = "bench/structure"
rootcause = "{TREE}"
"""
CLASSIFICATION = """
review = []

[arguments]
reading = "setting"
subtract = "setting"
select = "setting"
cap = "setting"
series = "entry"
axis = "entry"
phase = "entry"
rung = "coordinate"
output_folder = "mechanics"

[commands]

[validation]
differs = []

[fixed]
"""
# what an earlier rank record states, and what the table states of the same configuration
RECORDED = {"reading": "hop0", "subtract": "none", "select": "window", "cap": 500}
WINDOW = RECORDED | {"reading": "upstream-closure"}
TABLE = """
[readings]
hop0 = "upstream-closure"
hop1 = "upstream-only"

[[entries]]
name = "rca/baro"
arm = "rca-baro"
grain = "time-series"
case = [{ folder = ".", is = "target", settings = {} }]

[[entries]]
name = "rca/causalrca/latency-50"
arm = "rca-causalrca"
grain = "time-series"
names = { series = "latency-50" }
case = [{ folder = "latency-50", is = "target", settings = {} }]
graph = [
    { folder = "latency-50/graph-test", is = "target", settings = {} },
    { folder = "latency-50/graph-val", is = "validation", settings = {} },
]

[[entries]]
name = "rca/trace"
arm = "rca-trace"
grain = "request"
case = [
    { folder = "hop0", is = "target", settings = { reading = "upstream-closure", subtract = "none", select = "window", cap = 500 } },
    { folder = ".", is = "not-migrated", settings = { reading = "upstream-only", subtract = "none", select = "window", cap = 500 } },
]
trace = [{ folder = "trace", is = "target", settings = { reading = "upstream-closure", select = "post-nonok", cap = 0 } }]

[[entries]]
name = "rca/trace/source"
arm = "rca-trace"
grain = "request"
case = [
    { folder = "source", is = "target", settings = { reading = "source", subtract = "none", select = "window", cap = 500 } },
]
trace = [{ folder = "trace", is = "target", shares = "rca/trace", settings = { reading = "source", select = "post-nonok", cap = 0 } }]
"""


class Earlier:
    """A checkout with an import's three tracked files, and an exported root-cause tree with
    three arms on two corpora: a published arm, CausalRCA on one series, and a sample-graph
    arm that landed first with no arguments and then under two more readings, which are two
    roster entries; per trace its one score file is both entries'."""

    def __init__(self, tmp_path):
        self.root = tmp_path / "checkout"
        self.exported = tmp_path / "tree"
        self.tree = self.exported / TREE
        folder = self.root / "imports" / NAME
        folder.mkdir(parents=True)
        (folder / "source.toml").write_text(SOURCE)
        (folder / "classification.toml").write_text(CLASSIFICATION)
        (self.exported / "bench/structure").mkdir(parents=True)
        self.table = folder / targets.FILE
        self.table.write_text(TABLE)
        for seed in (0, 1):
            self.land(seed, "rca-baro", ".", "score-rca.json", {"rung": "xs"})
            self.land(
                seed, "rca-causalrca", "latency-50", "score-rca.json", {"series": "latency-50"}
            )
            graph = "graph-test" if seed else "graph-val"
            self.land(seed, "rca-causalrca", f"latency-50/{graph}", "score-service.json", None)
            self.land(seed, "rca-trace", ".", "score-rca.json", {"rung": "xs"})
            self.land(seed, "rca-trace", "hop0", "score-rca.json", RECORDED | {"phase": "post"})
            self.land(
                seed, "rca-trace", "source", "score-rca.json", RECORDED | {"reading": "source"}
            )
            self.land(
                seed, "rca-trace", "trace", "score-trace.json", {"select": "post-nonok", "cap": 0}
            )

    def folder(self, seed, arm, configuration):
        return self.tree / "results" / "xs" / "latent" / f"seed={seed}" / arm / configuration

    def rank(self, seed, arm, configuration):
        return self.folder(seed, arm, configuration) / "rank" / "run" / "arguments.json"

    def land(self, seed, arm, configuration, score_file, arguments):
        folder = self.folder(seed, arm, configuration)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / score_file).write_text("{}")
        if arguments is not None:
            self.rank(seed, arm, configuration).parent.mkdir(parents=True)
            self.rank(seed, arm, configuration).write_text(
                json.dumps({"command": "rank", "arguments": arguments})
            )

    def check(self):
        return targets.check(
            targets.load(self.root, NAME), classify.load(self.root, NAME), self.tree
        )

    def edit_table(self, old, new):
        text = self.table.read_text()
        assert old in text
        self.table.write_text(text.replace(old, new))


@pytest.fixture
def earlier(tmp_path):
    return Earlier(tmp_path)


def test_a_table_that_fits_the_tag_is_counted(earlier):
    assert earlier.check() == {
        "entries": 4,
        "arms": 3,
        "configurations": {
            "case": {"target": 4, "other": 0, "validation": 0, "not-migrated": 1},
            "trace": {"target": 2, "other": 0, "validation": 0, "not-migrated": 0},
            "graph": {"target": 1, "other": 0, "validation": 1, "not-migrated": 0},
        },
        "score_files": {"case": 10, "trace": 2, "graph": 2},
        # one per-trace score file is two roster entries': the second says whose it is
        "sharing a score file": 1,
        # the arm landed first with no arguments, and its per-trace record names no reading:
        # what those two configurations are, the table says, from the earlier source
        "stated by the table alone": ["rca-trace/. (case)", "rca-trace/trace (trace)"],
    }


def test_a_landed_configuration_the_table_does_not_name_stops_the_import(earlier):
    """An arm with several landed conditions and no word on one of them."""
    earlier.land(1, "rca-trace", "hop0-subpre", "score-rca.json", RECORDED | {"subtract": "pre"})
    with pytest.raises(
        ImportRefused, match="1 score-rca.json under rca-trace/hop0-subpre, a config"
    ):
        earlier.check()
    # and an arm the table does not hold at all
    earlier.edit_table('name = "rca/baro"', 'name = "rca/other"')
    earlier.edit_table('arm = "rca-baro"', 'arm = "rca-other"')
    with pytest.raises(ImportRefused, match="2 score-rca.json under rca-baro/., a configuration"):
        earlier.check()


def test_a_configuration_the_table_names_and_nothing_landed_is_refused(earlier):
    earlier.edit_table(
        '\ntrace = [{ folder = "trace", is = "target", settings',
        '\ngraph = [{ folder = "graph", is = "target", settings = {} }]'
        '\ntrace = [{ folder = "trace", is = "target", settings',
    )
    with pytest.raises(ImportRefused, match="the graph configuration rca-trace/graph, which is"):
        earlier.check()


@pytest.mark.parametrize(
    ("old", "new", "count"),
    [('folder = "hop0", is = "target"', 'folder = "hop0", is = "other"', 0)]
    + [('folder = ".", is = "not-migrated"', 'folder = ".", is = "target"', 2)],
)
def test_an_axis_of_a_roster_entry_has_exactly_one_target(earlier, old, new, count):
    earlier.edit_table(old, new)
    with pytest.raises(
        ImportRefused, match=f"rca/trace: {count} target configurations on the case"
    ):
        targets.load(earlier.root, NAME)


def test_a_rank_record_that_states_another_value_of_a_setting_is_refused(earlier):
    record = earlier.rank(1, "rca-trace", "hop0")
    record.write_text(json.dumps({"command": "rank", "arguments": RECORDED | {"cap": 100}}))
    with pytest.raises(
        ImportRefused, match=r"states cap = 100 where .* rca/trace \(case, hop0\) 500"
    ):
        earlier.check()
    # a setting the table gives the configuration no value of
    record = earlier.rank(0, "rca-baro", ".")
    earlier.rank(1, "rca-trace", "hop0").write_text(
        json.dumps({"command": "rank", "arguments": RECORDED})
    )
    record.write_text(json.dumps({"command": "rank", "arguments": {"reading": "hop0"}}))
    with pytest.raises(
        ImportRefused, match=r"reading = 'hop0' where .* rca/baro .* no such setting"
    ):
        earlier.check()


def test_a_reading_is_stated_by_its_name_here_and_read_through_the_tables_renames(earlier):
    """Owner's ruling, 2026-12-17: the earlier `hop0` is `upstream-closure` here. A record
    states the earlier name, the table the name here, and the two are held together by the
    table's own list of renames."""
    table = targets.load(earlier.root, NAME)
    assert targets.reading_here(table, "hop0") == "upstream-closure"
    assert targets.reading_earlier(table, "upstream-only") == "hop1"
    assert targets.reading_here(table, "source") == targets.reading_earlier(table, "source")
    # a record at another reading than the table gives its configuration
    record = earlier.rank(1, "rca-trace", "hop0")
    record.write_text(json.dumps({"command": "rank", "arguments": RECORDED | {"reading": "hop1"}}))
    with pytest.raises(
        ImportRefused, match=r"reading = 'hop1' where .* \(case, hop0\) 'upstream-closure'"
    ):
        earlier.check()
    # the table may not state a reading by the name it renames
    earlier.edit_table(
        'folder = "hop0", is = "target", settings = { reading = "upstream-closure"',
        'folder = "hop0", is = "target", settings = { reading = "hop0"',
    )
    with pytest.raises(ImportRefused, match="states the reading 'hop0', which is called"):
        targets.load(earlier.root, NAME)


def test_a_per_trace_score_file_may_be_two_roster_entries_and_says_whose_it_is(earlier):
    """Per failed trace one run scored every reading into one file, so the `source` entry's
    configuration is the file of its arm's first entry. Its rank record names the reading
    the run called primary, which is the other entry's, and is not held against this one."""
    for seed in (0, 1):
        earlier.rank(seed, "rca-trace", "trace").write_text(
            json.dumps({"command": "rank", "arguments": {"reading": "hop0", "cap": 0}})
        )
    assert earlier.check()["sharing a score file"] == 1
    listed = targets.configurations(targets.load(earlier.root, NAME))
    assert [entry["name"] for entry, _ in listed[("rca-trace", "trace", "trace")]] == [
        "rca/trace",
        "rca/trace/source",
    ]
    # every other setting of the record still is
    earlier.rank(1, "rca-trace", "trace").write_text(
        json.dumps({"command": "rank", "arguments": {"reading": "hop0", "cap": 7}})
    )
    with pytest.raises(ImportRefused, match=r"states cap = 7 where"):
        earlier.check()


@pytest.mark.parametrize(
    ("old", "new", "fault"),
    [
        ('shares = "rca/trace", ', "", "folder trace is listed twice"),
        ('shares = "rca/trace"', 'shares = "rca/baro"', "does not list that folder"),
        ('shares = "rca/trace"', 'shares = "rca/trace/source"', "does not list that folder"),
        (
            'shares = "rca/trace", settings = { reading = "source"',
            'shares = "rca/trace", settings = { reading = "upstream-closure"',
            "differ in the reading alone",
        ),
        (
            'shares = "rca/trace", settings = { reading = "source", select = "post-nonok"',
            'shares = "rca/trace", settings = { reading = "source", select = "window"',
            "differ in the reading alone",
        ),
        ('hop1 = "upstream-only"', 'hop1 = "upstream-closure"', "two readings one name"),
        ('hop1 = "upstream-only"', "hop1 = 1", "a reading's earlier name its name here"),
    ],
)
def test_a_faulty_share_or_rename_is_refused_naming_the_fault(earlier, old, new, fault):
    earlier.edit_table(old, new)
    with pytest.raises(ImportRefused, match=fault):
        targets.load(earlier.root, NAME)


def test_a_rank_record_that_names_another_entry_is_refused(earlier):
    record = earlier.rank(0, "rca-causalrca", "latency-50")
    record.write_text(json.dumps({"command": "rank", "arguments": {"series": "latency-95"}}))
    with pytest.raises(ImportRefused, match="series = 'latency-95' where rca/causalrca/latency-50"):
        earlier.check()


def test_an_argument_the_classification_does_not_name_stops_the_check(earlier):
    record = earlier.rank(0, "rca-baro", ".")
    record.write_text(json.dumps({"command": "rank", "arguments": {"brand_new": 1}}))
    with pytest.raises(ImportRefused, match="'brand_new' .* is not classified"):
        earlier.check()


@pytest.mark.parametrize(
    ("old", "new", "fault"),
    [
        ('arm = "rca-baro"', 'arm = "rca-baro"\nmore = 1', "a field that is not one of"),
        ('name = "rca/baro"', 'name = "rca/trace"', "rca/trace is listed twice"),
        (
            'grain = "request"\ncase = [\n    { folder = "hop0"',
            'grain = "session"\ncase = [\n    { folder = "hop0"',
            "its grain is one of",
        ),
        (
            'grain = "request"\ncase = [\n    { folder = "hop0"',
            'case = [\n    { folder = "hop0"',
            "its grain is one of",
        ),
        (
            'folder = "hop0", is = "target"',
            'folder = ".", is = "target"',
            "folder . is listed twice",
        ),
        ('is = "validation"', 'is = "maybe"', "is one of"),
        ('folder = "hop0"', 'folder = "../hop0"', "is not a folder under the arm's"),
        (
            'grain = "time-series"\ncase = [{ folder = ".", is = "target", settings = {} }]\n\n',
            'grain = "time-series"\n\n',
            "no configuration on any axis",
        ),
    ],
)
def test_a_faulty_table_is_refused_naming_the_fault(earlier, old, new, fault):
    earlier.edit_table(old, new)
    with pytest.raises(ImportRefused, match=fault):
        targets.load(earlier.root, NAME)


def test_the_command_prints_the_counts(earlier, capsys):
    arguments = ["--root", str(earlier.root), "--name", NAME, "--tree", str(earlier.exported)]
    assert cli.main(["import", "targets", *arguments]) == 0
    assert json.loads(capsys.readouterr().out)["entries"] == 4
    earlier.land(1, "rca-trace", "hop0-subpre", "score-rca.json", None)
    assert cli.main(["import", "targets", *arguments]) == 1
    assert "a configuration the targets table does not name" in capsys.readouterr().err


def test_this_repositorys_table_states_the_rulings():
    """The rulings of 2026-12-05 and 2026-12-17, as the tracked table states them. Whether
    the table fits the earlier harness's tag is checked against that tag, which the tests
    do not have: `tbh import targets`."""
    table = targets.load(ROOT, REAL)
    by_name = {entry["name"]: entry for entry in table["entries"]}
    assert len(by_name) == 25 and len({entry["arm"] for entry in table["entries"]}) == 17
    assert table["readings"] == {"hop0": "upstream-closure", "hop1": "upstream-only"}
    # CausalRCA is two roster entries, one per series, from one arm
    assert [by_name[f"rca/causalrca/{s}"]["names"] for s in ("latency-50", "latency-95")] == [
        {"series": "latency-50"},
        {"series": "latency-95"},
    ]
    # each of the seven arms that read the sample graph is two roster entries, one a
    # reading: no subtraction, on both axes
    arms = [
        name
        for name in by_name
        if name.startswith("rca/trace") and name != "rca/tracerca" and name.count("/") == 1
    ]
    assert len(arms) == 7
    context = [name for name in arms if name not in ("rca/trace", "rca/trace-core")]
    for name in arms:
        entry, source = by_name[name], by_name[f"{name}/source"]
        assert entry["arm"] == source["arm"]
        (case,) = [item for item in entry["case"] if item["is"] == targets.TARGET]
        assert (case["folder"], case["settings"]) == ("hop0", WINDOW)
        (trace,) = entry["trace"]
        assert trace["settings"] == WINDOW | {"select": "post-nonok", "cap": 0}
        (case,) = [item for item in source["case"] if item["is"] == targets.TARGET]
        assert (case["folder"], case["settings"]) == ("source", WINDOW | {"reading": "source"})
        # the reading that is not migrated is named under the arm's first entry, and is
        # no configuration of an entry
        dropped = [item for item in entry["case"] if item["is"] == targets.NOT_MIGRATED]
        assert {item["settings"]["reading"] for item in dropped} == {"upstream-only"}
        assert len(dropped) == (2 if name in context else 1)
        for item in entry["case"] + source["case"] + entry["trace"] + source.get("trace", []):
            assert (item["settings"]["reading"] == "upstream-only") == (
                item["is"] == targets.NOT_MIGRATED
            )
    # per trace the first two arms scored no `source` row; a context arm's is a row of the
    # score file of the arm's first entry
    for name in arms:
        source = by_name[f"{name}/source"]
        if name not in context:
            assert "trace" not in source
            continue
        (trace,) = source["trace"]
        assert (trace["is"], trace["shares"], trace["folder"]) == ("target", name, "trace")
        assert trace["settings"] == WINDOW | {"reading": "source", "select": "post-nonok", "cap": 0}
        # with the subtraction each of the two is the same entry at other conditions
        for entry, folder in ((by_name[name], "hop0-subpre"), (source, "source-subpre")):
            (other,) = [item for item in entry["case"] if item["is"] == targets.OTHER]
            assert (other["folder"], other["settings"]["subtract"]) == (folder, "pre")
    # a published arm has one configuration and none of the settings
    for name in ("rca/baro", "rca/rcd", "rca/tracerca", "control/rule"):
        assert by_name[name]["case"] == [{"folder": ".", "is": "target", "settings": {}}]
    # every setting the table gives is one the classification calls a setting
    classification = classify.load(ROOT, REAL)
    given = {
        name
        for listed in targets.configurations(table).values()
        for _, item in listed
        for name in item["settings"]
    }
    assert given == {"reading", "subtract", "select", "cap"}
    assert all(classification["arguments"][name] == "setting" for name in given)
    assert classification["arguments"]["series"] == "entry"
