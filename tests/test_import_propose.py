"""Proposing the import: writing it into a checkout's record (plan D7).

A dry run passes on a host that holds truth, and the entries are committed from a checkout.
`proposing.propose` writes nothing unless it is given the report of a dry run that passed,
made the checks this checkout's dry run makes, and wrote what this host would write: the
report names that by one hash (`dryrun.written_hash`). Each test gives it a report that is
wrong in one way and reads what it says, and that nothing was written.
"""

import copy
import json
from pathlib import Path

import pytest
from test_import_entries import (
    NAME,
    NOW,
    Earlier,
    _edit,
    landed_again,
    landed_again_but_seed_4,
    pooled_again,
)
from test_import_tracearms import per_trace

from tbharness import canon, cli
from tbharness.commands import importing as importing_command
from tbharness.importer import dryrun, entries, proposing, source
from tbharness.importer.source import ImportRefused
from tbharness.record import store
from tbharness.transfer.local import FolderStore

ROOT = Path(__file__).resolve().parents[1]
LATER = "2026-12-24T09:00:00Z"
LISTING = f"imports/{NAME}/{proposing.NOT_IMPORTED}"


@pytest.fixture
def earlier(tmp_path):
    return Earlier(tmp_path)


def _staging(earlier, name):
    folder = earlier.tmp / f"staging-{name}"
    folder.mkdir()
    return FolderStore(folder)


def _tree(folder):
    """`{relative path: bytes}` of every file under a folder."""
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def _nothing_written(earlier):
    return not (earlier.root / "record").exists() and not (earlier.root / LISTING).exists()


def _refused(earlier, report, name="p"):
    with pytest.raises(ImportRefused) as refusal:
        proposing.propose(earlier.importing(), earlier.root, _staging(earlier, name), NOW, report)
    assert _nothing_written(earlier)
    return str(refusal.value)


def test_a_dry_runs_report_names_what_it_wrote_by_one_hash(earlier):
    report = earlier.dry_run("a")
    wrote = report[dryrun.WRITTEN]
    assert sorted(report["checks"]) == sorted(dryrun.CHECKS)
    assert {name: wrote[name] for name in wrote if name != "hash"} == {
        "entries": 10,
        "reference_records": 0,
        "benchmarking_conditions": 2,
        "files_not_imported": 6,
    }
    assert canon.is_hash(wrote["hash"])
    # neither the time the receipts carry nor the folder written to is in it
    assert earlier.dry_run("b") == report
    importing = earlier.importing()
    later = dryrun.run(
        importing,
        earlier.tmp / "out-c",
        _staging(earlier, "c"),
        LATER,
        landed_again,
        pooled_again,
        earlier.reference_again,
    )
    assert later[dryrun.WRITTEN] == wrote
    assert _tree(earlier.tmp / "out-c" / "record") != _tree(earlier.tmp / "out-a" / "record")
    # and it is the hash of what a host would write with nothing landed or scored
    assert proposing.proposal(importing).wrote == wrote


def test_the_hash_changes_with_anything_the_import_writes(earlier):
    earlier.rootcause()
    wrote = proposing.proposal(earlier.importing()).wrote
    assert wrote["reference_records"] == 5 and wrote["entries"] == 15

    def other(change):
        found = proposing.proposal(earlier.importing())
        written = copy.deepcopy(found.written)
        records = copy.deepcopy(found.records)
        stated = dict(found.declared)
        listed = copy.deepcopy(found.not_imported)
        change(written, records, stated, listed)
        return dryrun.written_hash(earlier.importing(), written, records, stated, listed)["hash"]

    assert other(lambda *_: None) == wrote["hash"]

    def an_entry(written, *_):
        written[0][0]["unscored"]["changed"] = True

    def a_record(_, records, *rest):
        records[0]["supersedes"] = canon.hash_of("another")

    def a_declaration(_, __, stated, ___):
        del stated[sorted(stated, key=lambda block: block.named())[0]]

    def the_list(_, __, ___, listed):
        listed["not_imported"][0]["files"].pop()

    def a_receipt(written, *_):
        for item in written[0][0]["predictions"].values():
            item["receipt"] = {"checked": LATER}

    hashes = {other(change) for change in (an_entry, a_record, a_declaration, the_list)}
    assert len(hashes) == 4 and wrote["hash"] not in hashes
    assert other(a_receipt) == wrote["hash"]  # a receipt is no part of it


def test_proposing_writes_into_the_checkout_what_the_dry_run_wrote(earlier):
    per_trace(earlier)
    # a host that holds every corpus's truth: the reference rows of seed 4 are computed too
    report = earlier.dry_run("a", score_reference=earlier.reference_rows)
    assert report["passes"] is True
    done = proposing.propose(earlier.importing(), earlier.root, _staging(earlier, "p"), NOW, report)
    # the record of the checkout is, file for file and byte for byte, the dry run's
    assert _tree(earlier.root / "record") == _tree(earlier.tmp / "out-a" / "record")
    wrote = report[dryrun.WRITTEN]
    assert done == {
        "wrote": wrote,
        "new": {
            "entries": wrote["entries"],
            "reference_records": wrote["reference_records"],
            "benchmarking_conditions": wrote["benchmarking_conditions"],
            "lists": 1,
        },
        "not_imported": LISTING,
    }
    assert wrote["entries"] == len(store.entry_files(earlier.root)) > 0
    assert wrote["reference_records"] > 0 and wrote["benchmarking_conditions"] > 0
    assert store.problems(earlier.root) == []
    # the list of what is not imported, in canonical JSON, as the dry run wrote it
    data = (earlier.root / LISTING).read_bytes()
    listed = json.loads(data)
    assert data == canon.canonical(listed)
    assert listed == json.loads((earlier.tmp / "out-a" / dryrun.NOT_IMPORTED).read_text())
    # a second time changes nothing, whatever time it is given
    before = _tree(earlier.root)
    again = proposing.propose(
        earlier.importing(), earlier.root, _staging(earlier, "q"), LATER, report
    )
    assert set(again["new"].values()) == {0} and _tree(earlier.root) == before


def test_the_list_of_what_is_not_imported_is_exactly_the_tags_score_files_in_no_entry(earlier):
    earlier.rootcause()
    report = earlier.dry_run("a")
    proposing.propose(earlier.importing(), earlier.root, _staging(earlier, "p"), NOW, report)
    listed = json.loads((earlier.root / LISTING).read_text())
    assert (listed["import"], listed["commit"]) == (NAME, earlier.importing().source.commit)
    files = [file for item in listed["not_imported"] for file in item["files"]]
    assert all(item["count"] == len(item["files"]) > 0 for item in listed["not_imported"])
    in_an_entry = set()
    for relative in store.entry_files(earlier.root):
        document = json.loads((earlier.root / relative).read_text())
        in_an_entry |= {score["source"]["path"] for score in document["scores"].values()}
    in_the_tag = set(entries.score_files(earlier.importing()))
    assert len(files) == len(set(files)) and files  # none twice
    assert set(files) == in_the_tag - in_an_entry
    assert set(files) | in_an_entry == in_the_tag


def test_a_report_of_a_dry_run_that_did_not_pass_is_refused(earlier):
    report = earlier.dry_run("a", rescore=landed_again_but_seed_4)
    assert report["passes"] is False
    said = _refused(earlier, report)
    assert f"counts 4 of 20 under {dryrun.HELD_NOT_SCORED!r}" in said
    # a report that says it passed over a count is read for the count
    report["passes"] = True
    assert "counts 4 of 20" in _refused(earlier, report, "q")
    # and one whose counts are zero is read for what it says of itself
    report = earlier.dry_run("b")
    assert "does not say that its dry run passed" in _refused(
        earlier, report | {"passes": False}, "r"
    )
    assert "does not say that its dry run passed" in _refused(
        earlier, report | {"not_run_yet": ["a check"]}, "s"
    )


def test_a_report_that_made_other_checks_is_refused(earlier):
    report = earlier.dry_run("a")
    fewer = copy.deepcopy(report)
    del fewer["checks"][dryrun.HELD_NOT_SCORED]
    said = _refused(earlier, fewer)
    assert "made other checks than this checkout's" in said
    assert f"it did not make {dryrun.HELD_NOT_SCORED!r}" in said
    more = copy.deepcopy(report)
    more["checks"]["a check of a later commit"] = {"count": 0, "of": 1, "examples": []}
    assert "it made 'a check of a later commit', which is not known here" in _refused(
        earlier, more, "q"
    )
    assert "is not the report of a dry run" in _refused(earlier, ["a list"], "r")


def test_a_report_of_another_import_or_commit_is_refused(earlier):
    report = earlier.dry_run("a")
    assert "not of 'earlier-2026'" in _refused(earlier, report | {"import": "another"})
    assert "is of the import 'earlier-2026' at 'aaaa'" in _refused(
        earlier, report | {"commit": "aaaa"}, "q"
    )


def test_a_report_that_names_no_hash_of_what_was_written_is_refused(earlier):
    report = earlier.dry_run("a")
    older = {name: value for name, value in report.items() if name != dryrun.WRITTEN}
    assert "it is of a dry run of an earlier commit" in _refused(earlier, older)


def test_a_host_that_would_write_something_else_is_refused(earlier):
    """The dry run passed over one tree, and this host holds another: one entry differs."""
    report = earlier.dry_run("a")
    _edit(earlier.cell(2, "floor/bigram") / "annotate.json", lambda d: d.update(probe="other"))
    wrote = proposing.proposal(earlier.importing()).wrote
    assert wrote["hash"] != report[dryrun.WRITTEN]["hash"]
    assert wrote["entries"] == report[dryrun.WRITTEN]["entries"]
    said = _refused(earlier, report)
    assert "what this host would write is not what the dry run that passed wrote" in said
    assert wrote["hash"] in said and report[dryrun.WRITTEN]["hash"] in said


def test_a_prediction_file_that_is_not_staged_stops_it_before_anything_is_written(earlier):
    held = earlier.manifest(2, "floor/bigram")
    kept = earlier.tmp / "kept-elsewhere"
    kept.mkdir()
    for file in held.values():
        file.rename(kept / file.name)
    staging = _staging(earlier, "a")
    for file in kept.iterdir():
        staging.put(file)
    report = dryrun.run(
        earlier.importing(),
        earlier.tmp / "out-a",
        staging,
        NOW,
        landed_again,
        pooled_again,
        earlier.reference_again,
    )
    assert report["passes"] is True
    # this host holds neither file and its staging store has neither
    said = _refused(earlier, report)
    assert "2 prediction files are not in the staging store, so nothing is written" in said
    assert "named by a manifest and not staged" in said
    # with the store that has them, it is written
    proposing.propose(earlier.importing(), earlier.root, staging, NOW, report)
    assert _tree(earlier.root / "record") == _tree(earlier.tmp / "out-a" / "record")


def test_a_list_that_is_there_already_with_other_content_is_refused(earlier):
    report = earlier.dry_run("a")
    (earlier.root / LISTING).write_text("{}")
    with pytest.raises(ImportRefused, match="is there already and holds another list"):
        proposing.propose(earlier.importing(), earlier.root, _staging(earlier, "p"), NOW, report)
    assert not (earlier.root / "record").exists()


def test_the_command_proposes_given_a_report_and_refuses_without_one_that_passed(
    earlier, monkeypatch, capsys
):
    common = ["--root", str(earlier.root), "--name", NAME, "--tree", str(earlier.folder)]
    common += ["--held", str(earlier.held)]
    truth = ["--truth", str(earlier.tmp / "no-truth-here")]

    def dry_run(name):
        staging = earlier.tmp / f"staging-{name}"
        staging.mkdir()
        out = earlier.tmp / f"out-{name}"
        arguments = [*common, "--staging", str(staging), *truth, "--out", str(out), "--now", NOW]
        return cli.main(["import", "dry-run", *arguments]), out / dryrun.REPORT

    def propose(name, report):
        staging = earlier.tmp / f"staging-{name}"
        staging.mkdir()
        arguments = [*common, "--staging", str(staging), "--passed", str(report)]
        arguments += ["--work", str(earlier.tmp / f"work-{name}"), "--now", NOW]
        return cli.main(["import", "propose", *arguments])

    # a dry run on a host that holds no truth does not pass, and its report is refused
    status, report = dry_run("a")
    assert status == 1
    capsys.readouterr()
    assert propose("p", report) == 1
    assert f"under {dryrun.HELD_NOT_SCORED!r}" in capsys.readouterr().err
    assert _nothing_written(earlier)
    # one that scores every held file again passes, prints the hash, and is proposed
    monkeypatch.setattr(importing_command, "_rescorer", lambda args: landed_again)
    status, report = dry_run("b")
    assert status == 0
    wrote = json.loads(report.read_text())[dryrun.WRITTEN]
    line = (
        "written: 10 entries, 0 reference records, 2 first benchmarking conditions and 6 "
        f"score files listed as not imported; together {wrote['hash']}"
    )
    assert line in capsys.readouterr().out
    assert propose("q", report) == 0
    printed = capsys.readouterr().out
    assert line in printed
    assert (
        "new under record/: 10 entries, 0 reference records and 2 first benchmarking "
        f"conditions; {LISTING}: written"
    ) in printed
    assert _tree(earlier.root / "record") == _tree(earlier.tmp / "out-b" / "record")
    # a report that cannot be read, and a work folder that is not new
    assert propose("r", earlier.tmp / "no-such-report.json") == 1
    assert "cannot be read as a report" in capsys.readouterr().err
    (earlier.tmp / "work-s").mkdir()
    (earlier.tmp / "work-s" / "a-file").write_text("x")
    assert propose("s", report) == 1
    assert "--work is a new folder" in capsys.readouterr().err


# ---- this repository ----


def test_this_repositorys_lists_of_what_is_not_imported_are_sound():
    """A list a proposal wrote is in canonical JSON, names its import and the commit the
    import's table of sources names, lists no file twice, and lists no score file that a
    landed entry carries. That it lists every other score file of the tag is asked where
    the tag is held, by the dry run's `closure`, and of the fixture above. Before the
    import is proposed there is no such list, and nothing is asked."""
    in_an_entry = set()
    for relative in store.entry_files(ROOT):
        document = json.loads((ROOT / relative).read_text())
        in_an_entry |= {score["source"]["path"] for score in document["scores"].values()}
    for listing in sorted((ROOT / "imports").glob(f"*/{proposing.NOT_IMPORTED}")):
        data = listing.read_bytes()
        listed = json.loads(data)
        assert data == canon.canonical(listed), listing
        named = source.load(ROOT, listing.parent.name)
        assert (listed["import"], listed["commit"]) == (named.name, named.commit), listing
        files = [file for item in listed["not_imported"] for file in item["files"]]
        assert all(item["count"] == len(item["files"]) for item in listed["not_imported"])
        assert len(files) == len(set(files)), listing
        assert not set(files) & in_an_entry, listing
