"""The root-cause roster of version 0 and its target configurations (owner's ruling,
2026-12-05; `docs/import-root-cause.md`).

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
WINDOW = {"reading": "hop0", "subtract": "none", "select": "window", "cap": 500}
TABLE = """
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
    { folder = "hop0", is = "target", settings = { reading = "hop0", subtract = "none", select = "window", cap = 500 } },
    { folder = ".", is = "other", settings = { reading = "hop1", subtract = "none", select = "window", cap = 500 } },
]
trace = [{ folder = "trace", is = "target", settings = { reading = "hop0", select = "post-nonok", cap = 0 } }]
"""


class Earlier:
    """A checkout with an import's three tracked files, and an exported root-cause tree with
    three arms on two corpora: a published arm, CausalRCA on one series, and a sample-graph
    arm that landed first with no arguments and then on `hop0`."""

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
            self.land(seed, "rca-trace", "hop0", "score-rca.json", WINDOW | {"phase": "post"})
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
        "entries": 3,
        "arms": 3,
        "configurations": {
            "case": {"target": 3, "other": 1, "validation": 0},
            "trace": {"target": 1, "other": 0, "validation": 0},
            "graph": {"target": 1, "other": 0, "validation": 1},
        },
        "score_files": {"case": 8, "trace": 2, "graph": 2},
        # the arm landed first with no arguments, and its per-trace record names no reading:
        # what those two configurations are, the table says, from the earlier source
        "stated by the table alone": ["rca-trace/. (case)", "rca-trace/trace (trace)"],
    }


def test_a_landed_configuration_the_table_does_not_name_stops_the_import(earlier):
    """An arm with several landed conditions and no word on one of them."""
    earlier.land(1, "rca-trace", "source", "score-rca.json", WINDOW | {"reading": "source"})
    with pytest.raises(ImportRefused, match="1 score-rca.json under rca-trace/source, a config"):
        earlier.check()
    # and an arm the table does not hold at all
    earlier.edit_table('name = "rca/baro"', 'name = "rca/other"')
    earlier.edit_table('arm = "rca-baro"', 'arm = "rca-other"')
    with pytest.raises(ImportRefused, match="2 score-rca.json under rca-baro/., a configuration"):
        earlier.check()


def test_a_configuration_the_table_names_and_nothing_landed_is_refused(earlier):
    earlier.edit_table(
        "\ntrace = [{", '\ngraph = [{ folder = "graph", is = "target", settings = {} }]\ntrace = [{'
    )
    with pytest.raises(ImportRefused, match="the graph configuration rca-trace/graph, which is"):
        earlier.check()


@pytest.mark.parametrize(
    ("old", "new", "count"),
    [('folder = "hop0", is = "target"', 'folder = "hop0", is = "other"', 0)]
    + [('folder = ".", is = "other"', 'folder = ".", is = "target"', 2)],
)
def test_an_axis_of_a_roster_entry_has_exactly_one_target(earlier, old, new, count):
    earlier.edit_table(old, new)
    with pytest.raises(
        ImportRefused, match=f"rca/trace: {count} target configurations on the case"
    ):
        targets.load(earlier.root, NAME)


def test_a_rank_record_that_states_another_value_of_a_setting_is_refused(earlier):
    record = earlier.rank(1, "rca-trace", "hop0")
    record.write_text(json.dumps({"command": "rank", "arguments": WINDOW | {"cap": 100}}))
    with pytest.raises(
        ImportRefused, match=r"states cap = 100 where .* rca/trace \(case, hop0\) 500"
    ):
        earlier.check()
    # a setting the table gives the configuration no value of
    record = earlier.rank(0, "rca-baro", ".")
    earlier.rank(1, "rca-trace", "hop0").write_text(
        json.dumps({"command": "rank", "arguments": WINDOW})
    )
    record.write_text(json.dumps({"command": "rank", "arguments": {"reading": "hop0"}}))
    with pytest.raises(
        ImportRefused, match=r"reading = 'hop0' where .* rca/baro .* no such setting"
    ):
        earlier.check()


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
        ('grain = "request"', 'grain = "session"', "its grain is one of"),
        ('grain = "request"\n', "", "its grain is one of"),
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
    assert json.loads(capsys.readouterr().out)["entries"] == 3
    earlier.land(1, "rca-trace", "source", "score-rca.json", None)
    assert cli.main(["import", "targets", *arguments]) == 1
    assert "a configuration the targets table does not name" in capsys.readouterr().err


def test_this_repositorys_table_states_the_ruling():
    """The ruling of 2026-12-05, as the tracked table states it. Whether the table fits the
    earlier harness's tag is checked against that tag, which the tests do not have:
    `tbh import targets`."""
    table = targets.load(ROOT, REAL)
    by_name = {entry["name"]: entry for entry in table["entries"]}
    assert len(by_name) == 18 and len({entry["arm"] for entry in table["entries"]}) == 17
    # CausalRCA is two roster entries, one per series, from one arm
    assert [by_name[f"rca/causalrca/{s}"]["names"] for s in ("latency-50", "latency-95")] == [
        {"series": "latency-50"},
        {"series": "latency-95"},
    ]
    # all seven arms that read the sample graph: hop0 and no subtraction, on both axes
    sample_graph = [
        name for name in by_name if name.startswith("rca/trace") and name != "rca/tracerca"
    ]
    assert len(sample_graph) == 7
    for name in sample_graph:
        entry = by_name[name]
        (case,) = [item for item in entry["case"] if item["is"] == targets.TARGET]
        assert (case["folder"], case["settings"]) == ("hop0", WINDOW)
        (trace,) = entry["trace"]
        assert trace["settings"] == WINDOW | {"select": "post-nonok", "cap": 0}
    # the two that landed on hop1 keep that configuration, at other conditions
    for name in ("rca/trace", "rca/trace-core"):
        landed_first = next(item for item in by_name[name]["case"] if item["folder"] == ".")
        assert (landed_first["is"], landed_first["settings"]["reading"]) == ("other", "hop1")
    # a published arm has one configuration and none of the settings
    for name in ("rca/baro", "rca/rcd", "rca/tracerca", "control/rule"):
        assert by_name[name]["case"] == [{"folder": ".", "is": "target", "settings": {}}]
    # every setting the table gives is one the classification calls a setting
    classification = classify.load(ROOT, REAL)
    given = {
        name for _, item in targets.configurations(table).values() for name in item["settings"]
    }
    assert given == {"reading", "subtract", "select", "cap"}
    assert all(classification["arguments"][name] == "setting" for name in given)
    assert classification["arguments"]["series"] == "entry"
