"""The import's first tools (plan D7): the source it reads, the index of the earlier
harness's run records, and the classification of their arguments, which fails closed.

"Failing closed on an unclassified argument and on any kept value that matches a path or
hygiene pattern": the classification decides what version 0 calls a setting, and with it the
address of every imported entry, so nothing reaches an entry that the table does not name.

The earlier harness's repository is not needed here: the tests build a small repository of
their own, with run records in its form."""

import json
import subprocess
from pathlib import Path

import pytest

from tbharness import cli
from tbharness.importer import classify, index, source
from tbharness.importer.source import ImportRefused

ROOT = Path(__file__).resolve().parents[1]
NAME = "earlier-2026"
SOURCE = """
repository = "https://example.org/earlier-harness"
commit = "{commit}"
tag = "submitted"
exported = ["results", "freezes"]

[trees]
structure = "bench/structure"
rootcause = "bench/rootcause"
"""
VALIDATION = "\n[validation]\ndiffers = []\n"
TABLE = """
[arguments]
ordering = "setting"
max_len = "setting"
context = "chosen"
cells = "cut"
freeze = "freeze"
seed = "coordinate"
grain = "grain"
replica = "place"
output_folder = "mechanics"
bootstrap_b = "scoring"

[commands."structure.sweep"]
context = "sweep"
"""
RECORDS = {
    "bench/structure/results/xs/seed=0/test-read/floors-request/run": (
        "floors",
        {
            "ordering": "end",
            "max_len": 64,
            "cells": ["floor/bigram/none/frozen/request=0.0"],
            "freeze": "freezes/a.json",
            "seed": 0,
            "grain": "request",
            "replica": "local-a",
            "output_folder": "out/floors/test-request",
        },
    ),
    "bench/structure/results/xs/seed=1/test-read/discover-request/run": (
        "discover",
        {"ordering": "end", "max_len": 64, "context": 2, "seed": 1, "grain": "request"},
    ),
    "bench/structure/results/xs/seed=1/val-sweep/sweep-request/run": (
        "sweep",
        {"ordering": "end", "max_len": 64, "context": [1, 2, 3], "seed": 1},
    ),
    "bench/rootcause/results/xs/seed=0/rca-baro/run": (
        "score-rca",
        {"bootstrap_b": 2000, "output_folder": "results/xs/seed=0/rca-baro"},
    ),
}


def _git(folder, *arguments):
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *arguments],
        cwd=folder,
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def _write_records(folder, records):
    for relative, (command, arguments) in records.items():
        run = folder / relative
        run.mkdir(parents=True)
        (run / "arguments.json").write_text(
            json.dumps({"command": command, "arguments": arguments})
        )
        (run / "results.json").write_text('{"status": "ok"}')
        (run / "run_meta.json").write_text('{"started": "2026-10-10T02:00:32Z"}')


@pytest.fixture
def earlier(tmp_path):
    """A small repository in the earlier harness's form, with one tagged commit, and a
    harness checkout whose import names that commit. Returns `(root, clone, commit)`."""
    clone = tmp_path / "earlier"
    clone.mkdir()
    _git(clone, "init", "--initial-branch=main")
    _write_records(clone, RECORDS)
    (clone / "bench" / "structure" / "freezes").mkdir()
    (clone / "bench" / "structure" / "freezes" / "a.json").write_text('{"cells": {}}')
    (clone / "bench" / "structure" / "src").mkdir()
    (clone / "bench" / "structure" / "src" / "code.py").write_text("# not a result\n")
    _git(clone, "add", ".")
    _git(clone, "commit", "-m", "the submitted results")
    commit = _git(clone, "rev-parse", "HEAD")
    # left in the working tree, and never part of the tag
    untracked = "bench/structure/results/xs/seed=9/test-read/later/run"
    _write_records(clone, {untracked: ("floors", {"brand_new_argument": 1})})
    root = tmp_path / "checkout"
    (root / "imports" / NAME).mkdir(parents=True)
    (root / "imports" / NAME / "source.toml").write_text(SOURCE.format(commit=commit))
    (root / "imports" / NAME / "classification.toml").write_text(
        "review = []\n" + TABLE + VALIDATION
    )
    return root, clone, commit


def _exported(root, clone, tmp_path):
    return source.export(source.load(root, NAME), clone, tmp_path / "tree")


def test_the_export_holds_the_tags_tracked_result_files_and_nothing_else(earlier, tmp_path):
    root, clone, commit = earlier
    found = source.load(root, NAME)
    assert (found.commit, found.tag, found.exported) == (
        commit,
        "submitted",
        ("results", "freezes"),
    )
    trees = source.export(found, clone, tmp_path / "tree")
    assert sorted(trees) == ["rootcause", "structure"]
    exported = sorted(
        p.relative_to(tmp_path / "tree").as_posix()
        for p in (tmp_path / "tree").rglob("*")
        if p.is_file()
    )
    assert "bench/structure/freezes/a.json" in exported
    assert not any("seed=9" in path or path.endswith("code.py") for path in exported)
    assert len([path for path in exported if path.endswith("arguments.json")]) == 4
    with pytest.raises(ImportRefused, match="already exists"):
        source.export(found, clone, tmp_path / "tree")
    other = source.Source(NAME, found.repository, "0" * 40, found.tag, found.trees, found.exported)
    with pytest.raises(ImportRefused, match="holds no commit"):
        source.export(other, clone, tmp_path / "tree-2")


def test_the_index_lists_every_record_by_command_and_argument(earlier, tmp_path):
    root, clone, _ = earlier
    trees = _exported(root, clone, tmp_path)
    built = index.build(trees)
    assert {s: {c: e["records"] for c, e in commands.items()} for s, commands in built.items()} == {
        "rootcause": {"score-rca": 1},
        "structure": {"discover": 1, "floors": 1, "sweep": 1},
    }
    context = built["structure"]["sweep"]["arguments"]["context"]
    assert context == {"records": 1, "distinct": 1, "values": ["[1, 2, 3]"]}
    assert len(index.arguments(built)) == 19
    assert ("structure", "floors", "cells") in index.arguments(built)
    assert index.values(trees, "structure", "discover", "context") == [2]
    (index.records(trees["structure"])[0] / "results.json").unlink()
    with pytest.raises(ImportRefused, match="a run record without its results.json"):
        index.build(trees)


def test_a_classification_that_covers_the_tag_is_counted_by_class(earlier, tmp_path):
    root, clone, _ = earlier
    trees = _exported(root, clone, tmp_path)
    table = classify.load(root, NAME)
    counts = classify.check(table, index.build(trees), trees)
    assert sum(counts.values()) == 19
    assert (counts["setting"], counts["chosen"], counts["sweep"], counts["mechanics"]) == (
        6,
        1,
        1,
        2,
    )
    assert classify.class_of(table, "structure", "sweep", "context") == "sweep"
    assert classify.class_of(table, "structure", "discover", "context") == "chosen"
    assert classify.class_of(table, "structure", "discover", "tau") is None


def _table(root, text, review="review = []\n", validation=None):
    (root / "imports" / NAME / "classification.toml").write_text(
        review + text + (VALIDATION if validation is None else validation)
    )
    return classify.load(root, NAME)


def test_an_argument_the_table_does_not_name_stops_the_import(earlier, tmp_path):
    root, clone, _ = earlier
    trees = _exported(root, clone, tmp_path)
    built = index.build(trees)
    table = _table(root, TABLE.replace('max_len = "setting"\n', ""))
    with pytest.raises(ImportRefused) as refusal:
        classify.check(table, built, trees)
    assert "argument 'max_len' of the structure command 'discover' is not classified" in str(
        refusal.value
    )


def test_a_row_that_no_record_matches_is_refused(earlier, tmp_path):
    root, clone, _ = earlier
    trees = _exported(root, clone, tmp_path)
    built = index.build(trees)
    with pytest.raises(ImportRefused, match="classifies 'tau', which no record of the tag carries"):
        classify.check(
            _table(root, TABLE.replace("[commands", 'tau = "cut"\n\n[commands')), built, trees
        )
    with pytest.raises(ImportRefused, match="'context' of structure.floors, which no record"):
        classify.check(
            _table(root, TABLE + '\n[commands."structure.floors"]\ncontext = "sweep"\n'),
            built,
            trees,
        )
    with pytest.raises(ImportRefused, match="as it does by name"):
        classify.check(
            _table(root, TABLE + '\n[commands."structure.discover"]\ncontext = "chosen"\n'),
            built,
            trees,
        )
    with pytest.raises(ImportRefused, match="'kept', which is not one of"):
        _table(root, TABLE.replace('ordering = "setting"', 'ordering = "kept"'))


@pytest.mark.parametrize(
    ("argument", "fault"),
    [
        ("output_folder", "reads as a path"),  # out/floors/test-request
        ("freeze", "reads as a path"),  # freezes/a.json
        ("replica", None),  # a name: nothing wrong with keeping it, were it a setting
    ],
)
def test_a_kept_value_that_reads_as_a_path_stops_the_import(earlier, tmp_path, argument, fault):
    root, clone, _ = earlier
    trees = _exported(root, clone, tmp_path)
    built = index.build(trees)
    old = next(line for line in TABLE.splitlines() if line.startswith(f"{argument} = "))
    table = _table(root, TABLE.replace(old, f'{argument} = "setting"'))
    if fault is None:
        classify.check(table, built, trees)
        return
    with pytest.raises(ImportRefused) as refusal:
        classify.check(table, built, trees)
    assert f"argument {argument!r}" in str(refusal.value) and fault in str(refusal.value)
    assert "a kept value is never a place on a disk" in str(refusal.value)


def test_what_reads_as_a_place_on_a_disk_or_a_private_identifier():
    paths = ("/srv/run/out", "../freezes/x", "~models", "out/prepare", "model.safetensors")
    for value in (*paths, ["a", "x.json"], {"prior": "topology/prior.json"}):
        assert classify.value_fault(value) == "reads as a path", value
    assert "private identifier" in classify.value_fault("s3:" + "//bucket")
    names = ("end", "argmin-val", "latency-95", ["epochs=200", "lr=0.05"])
    for value in (*names, 64, 0.3, [1, 2, 3], None, True):
        assert classify.value_fault(value) is None, value


def test_the_commands_export_index_and_classify(earlier, tmp_path, capsys):
    root, clone, _ = earlier
    common = ["--root", str(root), "--name", NAME, "--tree", str(tmp_path / "tree")]
    assert cli.main(["import", "classify", *common]) == 1
    assert "export the tag first" in capsys.readouterr().err
    assert cli.main(["import", "export", *common, "--clone", str(clone)]) == 0
    assert cli.main(["import", "index", *common, "--out", str(tmp_path / "index.json")]) == 0
    assert "19 pairs of command and argument" in capsys.readouterr().out
    assert (
        json.loads((tmp_path / "index.json").read_text())["rootcause"]["score-rca"]["records"] == 1
    )
    assert cli.main(["import", "classify", *common]) == 0
    assert '"classified": 19' in capsys.readouterr().out


def test_this_repositorys_import_names_a_full_commit_and_classifies_with_known_classes():
    """The real import's two tracked files are well formed. Whether the classification covers
    the earlier harness's tag is checked against that tag, which the tests do not have:
    `tbh import classify`."""
    found = source.load(ROOT, "predecessor-2026-11-14")
    assert sorted(found.trees) == ["rootcause", "structure"] and len(found.commit) == 40
    table = classify.load(ROOT, "predecessor-2026-11-14")
    assert len(table["arguments"]) == 145 and len(table["review"]) >= 1
    assert set(table["arguments"].values()) <= set(classify.CLASSES)
    for item in table["review"]:
        # an item is ruled, or open with a proposal; `found` is what the earlier source showed
        assert ("ruled" in item) != ("question" in item), item
        assert "proposed" in item or "ruled" in item, item
        assert all(name in table["arguments"] for name in item["arguments"]), item
    assert len(classify.open_questions(table)) < len(table["review"])
    # the ruling of 2026-12-04: the one setting a validation read may be given another value of
    assert table["validation"] == {"differs": ["num_sequences"]}


def test_the_settings_that_may_differ_on_validation_are_settings(earlier):
    root, _, _ = earlier
    for listed, fault in (
        ('["seed"]', "'seed', which is not classified a setting"),
        ('["never_recorded"]', "'never_recorded', which is not classified a setting"),
        ('"max_len"', "validation holds one list"),
    ):
        with pytest.raises(ImportRefused, match=fault):
            _table(root, TABLE, validation=f"\n[validation]\ndiffers = {listed}\n")
    table = _table(root, TABLE, validation='\n[validation]\ndiffers = ["max_len"]\n')
    assert table["validation"]["differs"] == ["max_len"]


@pytest.mark.parametrize(
    "item",
    [
        'arguments = ["max_len"]',  # neither ruled nor open
        'arguments = ["max_len"]\nruled = "kept"\nquestion = "kept?"',  # both
        'question = "which?"',  # names no argument
        'arguments = ["max_len"]\nquestion = "kept?"\nanswer = "yes"',  # an unknown field
    ],
)
def test_a_review_item_is_either_ruled_or_open(earlier, item):
    root, _, _ = earlier
    with pytest.raises(ImportRefused, match="review item 1"):
        _table(root, TABLE + f"\n[[review]]\n{item}\n", review="")
    table = _table(
        root,
        TABLE
        + '\n[[review]]\narguments = ["max_len"]\nruled = "kept"\n'
        + '\n[[review]]\narguments = ["seed"]\nquestion = "kept?"\nproposed = "yes"\n',
        review="",
    )
    assert [item["arguments"] for item in classify.open_questions(table)] == [["seed"]]
