"""The record as a whole (Non-Negotiable 13; acceptance scenarios 12, 28, 35).

`store.problems` checks every entry and every chain. `store.edited_since` and
`store.changed_schemas_since` check a proposed change against the branch it is proposed to.
Each is tested on a scratch record with one fault planted in it, and on this repository."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fixture_entries import CONDITIONS, COORDINATES, format_0, format_1, plant

from tbharness import canon, cli, conditions, coords
from tbharness.record import store

ROOT = Path(__file__).resolve().parents[1]
NOW = "2026-12-02T00:00:00Z"
POINT = coords.Coordinates.of(COORDINATES)
DIGEST = conditions.digest(CONDITIONS)
WHERE = "structure-population · floor/bigram/none/frozen · 0.3.0 · xs · latent"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "checkout").mkdir()
    return tmp_path / "checkout"


@pytest.fixture
def staging(tmp_path):
    (tmp_path / "staging").mkdir()
    return tmp_path / "staging"


def _plant(root, document):
    """Write an entry into the record directly, as a faulty change to the repository would,
    with the plan it names and what its freeze names of its choice, so that the one fault a
    test plants is the one found."""
    plant(root, document)
    data = canon.canonical(document)
    stamp = "v0" if document.get("format") == 0 else "20261201T102100Z"
    folder = root / coords.split_folder(POINT, DIGEST)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / coords.entry_file(stamp, canon.content_hash(data))
    path.write_bytes(data)
    kept = root / coords.point_folder(POINT, DIGEST) / coords.CONDITIONS_FILE
    kept.write_bytes(canon.canonical(CONDITIONS))
    return path


def _staged(staging, **changes):
    from tbharness.transfer import store as transfer

    document, staging_store = format_1(staging, **changes)
    return transfer.stage(document, staging_store, NOW)


def test_no_record_is_a_sound_record(root):
    assert store.problems(root) == [] and store.entry_files(root) == []


def test_two_current_entries_at_one_set_of_coordinates_fail_naming_them(root, staging):
    """Scenario 28."""
    _plant(root, _staged(staging))
    _plant(root, _staged(staging, f1=0.5))
    found = store.problems(root)
    assert len(found) == 1 and "2 current entries" in found[0] and WHERE in found[0]


def test_two_successors_of_one_entry_fail_naming_the_coordinates(root, staging):
    """Scenario 28."""
    first = _plant(root, _staged(staging))
    first_hash = canon.content_hash(first.read_bytes())
    _plant(root, _staged(staging, f1=0.5, supersedes=first_hash))
    _plant(root, _staged(staging, f1=0.75, supersedes=first_hash))
    found = store.problems(root)
    assert len(found) == 1 and "both supersede" in found[0] and WHERE in found[0]


def test_an_entry_that_supersedes_one_from_elsewhere_fails(root, staging):
    _plant(root, _staged(staging, supersedes=canon.content_hash(b"an entry elsewhere")))
    found = store.problems(root)
    assert len(found) == 1 and "not an entry at these coordinates" in found[0]


def test_an_entry_that_states_no_format_fails_naming_the_entry(root, staging):
    """Scenario 35."""
    document = _staged(staging)
    del document["format"]
    path = _plant(root, document)
    found = store.problems(root)
    assert found == [f"{path.relative_to(root)} states no format"]


def test_an_edited_entry_no_longer_carries_the_hash_of_its_content(root, staging):
    path = _plant(root, _staged(staging))
    document = json.loads(path.read_bytes())
    document["compute"]["device"] = "edited afterwards"
    path.write_bytes(canon.canonical(document))
    found = store.problems(root)
    assert found == [f"{path.relative_to(root)}: its name does not carry the hash of its content"]


def test_an_entry_that_is_not_written_canonically_fails(root, staging):
    path = _plant(root, _staged(staging))
    path.write_text(json.dumps(json.loads(path.read_bytes()), indent=1), encoding="utf-8")
    assert "is not written in canonical JSON" in store.problems(root)[0]


def test_an_entry_in_the_wrong_folder_fails(root, staging):
    path = _plant(root, _staged(staging))
    elsewhere = root / coords.split_folder(
        coords.Coordinates.of({**COORDINATES, "seed": 3}), DIGEST
    )
    elsewhere.mkdir(parents=True)
    shutil.move(path, elsewhere / path.name)
    assert "does not sit at the coordinates it states" in store.problems(root)[0]


def test_an_entry_missing_a_field_fails_naming_the_entry_and_the_field(root, staging):
    document = _staged(staging)
    del document["budget"]
    path = _plant(root, document)
    assert store.problems(root) == [f"{path.relative_to(root)}.budget is missing"]


def test_conditions_json_must_hold_the_entrys_conditions(root, staging):
    path = _plant(root, _staged(staging))
    (root / coords.point_folder(POINT, DIGEST) / coords.CONDITIONS_FILE).write_bytes(b"{}")
    assert store.problems(root) == [
        f"{path.relative_to(root)}: conditions.json does not hold its conditions"
    ]


def test_a_record_with_an_earlier_format_is_read_and_its_files_are_untouched(root, staging):
    """Scenario 35: with entries of an earlier format in the record, every entry is read and
    no landed file changes."""
    path, _ = store.land(root, format_0(), None, NOW)
    before = (root / path).read_bytes()
    assert store.problems(root) == []
    entry = store.current(root, POINT, DIGEST)
    assert entry.format == 0 and repr(entry.plan) == "not recorded"
    assert (root / path).read_bytes() == before


def test_the_command_reports_every_problem_and_exits_1(root, staging, capsys):
    _plant(root, _staged(staging))
    _plant(root, _staged(staging, f1=0.5))
    assert cli.main(["record", "check", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "2 current entries" in out and out.endswith("2 entries, 1 problems\n")


# ---- a proposed change against the branch it is proposed to ----


def _git(root, *arguments):
    done = subprocess.run(["git", *arguments], cwd=root, check=True, capture_output=True, text=True)
    return done.stdout.strip()


@pytest.fixture
def repository(root, staging):
    """A scratch repository with one landed entry of each format and the two schema files."""
    _git(root, "init", "--quiet")
    _git(root, "config", "user.email", "test@example.org")
    _git(root, "config", "user.name", "test")
    store.land(root, format_0(), None, NOW)
    document, staging_store = format_1(staging, coordinates={**COORDINATES, "seed": 1})
    plant(root, document, kept=False)
    store.land(root, document, staging_store, NOW)
    for number in (0, 1, 2):
        (root / f"schema-{number}.json").write_text(f'{{"format": {number}}}\n')
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--message", "base")
    return root, _git(root, "rev-parse", "HEAD")


SCHEMAS = {0: ["schema-0.json"], 1: ["schema-1.json"], 2: ["schema-2.json"]}


def test_adding_an_entry_is_not_an_edit(repository, staging):
    root, base = repository
    document, staging_store = format_1(staging, coordinates={**COORDINATES, "seed": 2})
    plant(root, document, kept=False)
    store.land(root, document, staging_store, NOW)
    _git(root, "add", "--all")
    assert store.edited_since(root, base) == []
    _git(root, "commit", "--quiet", "--message", "one more")
    assert store.edited_since(root, base) == []


@pytest.mark.parametrize("change", ["modified", "deleted", "renamed"])
def test_a_change_that_edits_or_deletes_a_landed_entry_fails_naming_it(repository, change):
    """Scenario 12."""
    root, base = repository
    path = store.entry_files(root)[0]
    if change == "modified":
        (root / path).write_bytes((root / path).read_bytes() + b"\n")
    elif change == "deleted":
        (root / path).unlink()
    else:
        _git(root, "mv", str(path), str(path.with_name("v0-00000000.json")))
    found = store.edited_since(root, base)
    assert len(found) == 1 and found[0].startswith(f"{path}: ")
    assert ("deleted" if change != "modified" else "modified") in found[0]


def test_the_schema_of_a_format_with_landed_entries_may_not_change(repository):
    root, base = repository
    assert store.changed_schemas_since(root, base, SCHEMAS) == []
    for number in (0, 1, 2):
        (root / f"schema-{number}.json").write_text(f'{{"format": {number}, "changed": true}}\n')
    found = store.changed_schemas_since(root, base, SCHEMAS)
    assert [line.split(":")[0] for line in found] == ["schema-0.json", "schema-1.json"]
    assert "entries of format 0 had already landed" in found[0]


def test_a_schema_may_change_until_its_formats_first_entry_lands(root):
    """Format 0 is drafted now and frozen by the first imported entry; format 1 by the first
    result this harness runs."""
    _git(root, "init", "--quiet")
    _git(root, "config", "user.email", "test@example.org")
    _git(root, "config", "user.name", "test")
    (root / "schema-0.json").write_text('{"format": 0}\n')
    _git(root, "add", "--all")
    _git(root, "commit", "--quiet", "--message", "base, with no entry")
    base = _git(root, "rev-parse", "HEAD")
    (root / "schema-0.json").write_text('{"format": 0, "changed": true}\n')
    store.land(root, format_0(), None, NOW)  # lands in the same change
    assert store.changed_schemas_since(root, base, SCHEMAS) == []


def test_the_landed_entries_are_read_by_one_git_process(repository, monkeypatch):
    """However many entries have landed, their formats are read by one process: a process an
    entry was a minute of every test run once this repository's record held its first
    entries."""
    root, base = repository
    calls, run = [], subprocess.run

    def counted(command, **keywords):
        calls.append(command[1])
        return run(command, **keywords)

    monkeypatch.setattr(store.subprocess, "run", counted)
    assert store.changed_schemas_since(root, base, SCHEMAS) == []
    # Two entries had landed, of two formats: one listing, one read of both, and then one
    # comparison for the schema file of each format that has landed entries.
    assert calls == ["ls-tree", "cat-file", "diff", "diff"]


def test_a_blob_git_does_not_hold_is_not_read_as_an_entry(repository):
    root, _ = repository
    missing = "0" * 40
    with pytest.raises(ValueError, match=f"'{missing} missing' where blob {missing} was asked"):
        store._blobs(root, [missing])
    assert store._blobs(root, []) == []


# ---- this repository ----


def _merge_base():
    try:
        return _git(ROOT, "merge-base", "HEAD", "origin/main")
    except subprocess.CalledProcessError:
        pytest.skip("origin/main is not available to compare against")


def test_this_repositorys_record_is_sound():
    assert store.problems(ROOT) == []


def test_this_change_edits_no_landed_entry():
    assert store.edited_since(ROOT, _merge_base()) == []


def test_this_change_alters_no_schema_of_a_format_with_landed_entries():
    schemas = store.schema_files(ROOT)
    assert sorted(schemas, key=str) == [0, 1, "r0"]
    assert schemas[1] == [
        "src/tbharness/record/formats/schema-1.json",
        "src/tbharness/manifest-1.json",
    ]
    assert store.changed_schemas_since(ROOT, _merge_base(), schemas) == []
