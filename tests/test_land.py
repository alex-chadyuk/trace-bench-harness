"""Landing (PRD Behavior step 8; acceptance scenarios 7, 12, 14, 22, 24, 33, 34, 36).

`land` writes an entry into the record of a checkout, or refuses, naming the fault. These tests
land into a scratch folder. What lands for the lab's record is proposed in a pull request and
has landed when the owner merges it."""

import copy
import json
from pathlib import Path

import pytest
from fixture_entries import CONDITIONS, COORDINATES, format_0, format_1

from tbharness import canon, cli, conditions, coords
from tbharness.errors import Refusal
from tbharness.record import formats, store
from tbharness.record.schema import EntryRefused
from tbharness.transfer.store import StagingRefused

NOW = "2026-12-02T00:00:00Z"
LATER = "2026-12-03T00:00:00Z"
DECLARED, NOT_DECLARED = store.RERUN_DECLARED, store.RERUN_NOT_DECLARED


@pytest.fixture
def root(tmp_path):
    (tmp_path / "checkout").mkdir()
    return tmp_path / "checkout"


@pytest.fixture
def staging(tmp_path):
    (tmp_path / "staging").mkdir()
    return tmp_path / "staging"


def _land(root, document, staging_store, rerun=NOT_DECLARED, now=NOW):
    return store.land(root, document, staging_store, rerun, now)


def _landed(root, path):
    return json.loads((root / path).read_bytes())


def test_a_complete_result_lands_at_its_coordinates(root, staging):
    document, staging_store = format_1(staging)
    path, landed = _land(root, document, staging_store)
    assert landed
    digest = conditions.digest(CONDITIONS)
    folder = f"record/structure-population/0.3.0/xs/latent/floor__bigram__none__frozen/{digest}"
    assert str(path.parent) == f"{folder}/seed=0/test"
    written = (root / path).read_bytes()
    assert path.name == f"20261201T102100Z-{canon.content_hash(written)[7:15]}.json"
    assert written == canon.canonical(json.loads(written))  # canonical JSON, to the byte
    assert (root / folder / "conditions.json").read_bytes() == canon.canonical(CONDITIONS)
    assert store.problems(root) == []
    assert store.current(root, coords.Coordinates.of(COORDINATES), digest).file_name == path.name


def test_landing_writes_a_receipt_for_every_file_it_checked(root, staging):
    """Scenario 36: the staged files are fetched and hashed again at landing."""
    document, staging_store = format_1(staging)
    path, _ = _land(root, document, staging_store)
    predictions = _landed(root, path)["predictions"]
    assert predictions["type-level"]["receipt"] == {"checked": NOW}
    assert predictions["type-level-ranking"]["receipt"] == {"checked": NOW}


def test_a_prediction_file_that_is_not_staged_is_refused_naming_it(root, staging):
    document, staging_store = format_1(staging)
    staging_store.fetch(document["predictions"]["type-level-ranking"]["hash"]).unlink()
    with pytest.raises(StagingRefused, match=r"predictions\.type-level-ranking .* is not staged"):
        _land(root, document, staging_store)
    assert store.entry_files(root) == []


def test_a_staged_file_that_does_not_match_its_hash_is_refused_naming_it(root, staging):
    document, staging_store = format_1(staging)
    staging_store.fetch(document["predictions"]["type-level"]["hash"]).write_bytes(b"other bytes")
    with pytest.raises(StagingRefused, match=r"predictions\.type-level: the staged file's content"):
        _land(root, document, staging_store)
    assert store.entry_files(root) == []


def test_a_staged_file_of_another_size_is_refused(root, staging):
    document, staging_store = format_1(staging)
    document["predictions"]["type-level"]["bytes"] += 1
    with pytest.raises(StagingRefused, match="bytes"):
        _land(root, document, staging_store)


def test_a_receipt_is_written_by_landing_and_by_nothing_else(root, staging):
    document, staging_store = format_1(staging)
    document["predictions"]["type-level"]["receipt"] = {"checked": "2020-01-01T00:00:00Z"}
    path, _ = _land(root, document, staging_store)
    assert _landed(root, path)["predictions"]["type-level"]["receipt"] == {"checked": NOW}


@pytest.mark.parametrize("field", ["plan", "budget", "versions", "steps", "freeze", "supersedes"])
def test_a_result_missing_a_field_is_refused_naming_it(root, staging, field):
    """Scenario 7. `tests/test_entry_formats.py` does the same for every nested field."""
    document, staging_store = format_1(staging)
    del document[field]
    with pytest.raises(EntryRefused, match=f"the entry.{field} is missing"):
        _land(root, document, staging_store)
    assert not (root / "record").exists()


def test_a_broken_hash_link_is_refused_naming_the_step(root, staging):
    """Scenario 34."""
    document, staging_store = format_1(staging)
    document["steps"][1]["read"][0]["hash"] = canon.content_hash(b"something else")
    with pytest.raises(
        EntryRefused, match=r"step 1 \(val-score\): read validation:type-level-ranking"
    ):
        _land(root, document, staging_store)


def test_a_freeze_that_does_not_match_the_test_read_is_refused(root, staging):
    """Scenario 11."""
    document, staging_store = format_1(staging)
    document["freeze"]["chosen_settings_hash"] = canon.content_hash(b"another choice")
    with pytest.raises(EntryRefused, match="chosen_settings_hash"):
        _land(root, document, staging_store)


def test_a_step_with_no_place_is_refused_naming_the_step(root, staging):
    """Scenario 33."""
    document, staging_store = format_1(staging)
    document["steps"][3]["host"]["place"] = ""
    with pytest.raises(EntryRefused, match=r"step 3 \(test-read\): states neither the replica"):
        _land(root, document, staging_store)


def test_a_result_that_overran_its_budget_lands_with_both_amounts(root, staging):
    """Scenario 14."""
    document, staging_store = format_1(staging)
    document["budget"] = {
        "planned": {"amount": 1.0, "unit": "hours"},
        "actual": {"amount": 5.0, "unit": "hours"},
    }
    path, landed = _land(root, document, staging_store)
    assert landed and _landed(root, path)["budget"] == document["budget"]


def test_a_result_with_no_budget_stated_lands_marked_so(root, staging):
    document, staging_store = format_1(staging)
    document["budget"]["planned"] = "no budget stated"
    path, landed = _land(root, document, staging_store)
    assert landed and _landed(root, path)["budget"]["planned"] == "no budget stated"


def test_landing_the_same_result_again_changes_nothing(root, staging):
    document, staging_store = format_1(staging)
    first, landed = _land(root, document, staging_store)
    before = (root / first).read_bytes()
    again, landed_again = _land(root, copy.deepcopy(document), staging_store, now=LATER)
    assert landed and not landed_again and again == first
    assert store.entry_files(root) == [first] and (root / first).read_bytes() == before


def test_a_fresh_result_at_occupied_coordinates_is_refused(root, staging):
    """Scenarios 24 and 28: it would be a second current entry."""
    first, staging_store = format_1(staging)
    _land(root, first, staging_store)
    second, _ = format_1(staging, f1=0.5)
    with pytest.raises(store.LandingRefused, match="would leave a second current entry"):
        _land(root, second, staging_store, rerun=DECLARED)
    assert len(store.entry_files(root)) == 1


def test_a_rerun_the_plan_does_not_declare_is_refused(root, staging):
    """Scenario 24."""
    first, staging_store = format_1(staging)
    path, _ = _land(root, first, staging_store)
    earlier = canon.content_hash((root / path).read_bytes())
    second, _ = format_1(staging, f1=0.5, supersedes=earlier)
    with pytest.raises(store.LandingRefused, match="the plan declares no re-run") as refusal:
        _land(root, second, staging_store, rerun=NOT_DECLARED)
    assert "structure-population · floor/bigram/none/frozen · 0.3.0 · xs · latent" in str(
        refusal.value
    )


def test_a_declared_rerun_supersedes_and_the_earlier_entry_is_unchanged(root, staging):
    """Scenario 12."""
    first, staging_store = format_1(staging)
    first_path, _ = _land(root, first, staging_store)
    before = (root / first_path).read_bytes()
    second, _ = format_1(staging, f1=0.5, supersedes=canon.content_hash(before))
    second_path, landed = _land(root, second, staging_store, rerun=DECLARED, now=LATER)
    assert landed and second_path != first_path
    assert (root / first_path).read_bytes() == before
    assert _landed(root, second_path)["supersedes"] == canon.content_hash(before)
    point = coords.Coordinates.of(COORDINATES)
    assert store.current(root, point, conditions.digest(CONDITIONS)).file_name == second_path.name
    assert store.problems(root) == []


def test_an_entry_has_one_successor(root, staging):
    """Scenario 28: a second re-run must supersede the current entry, not an earlier one."""
    first, staging_store = format_1(staging)
    first_path, _ = _land(root, first, staging_store)
    first_hash = canon.content_hash((root / first_path).read_bytes())
    second, _ = format_1(staging, f1=0.5, supersedes=first_hash)
    _land(root, second, staging_store, rerun=DECLARED)
    third, _ = format_1(staging, f1=0.75, supersedes=first_hash)
    with pytest.raises(store.LandingRefused, match="an entry has one successor"):
        _land(root, third, staging_store, rerun=DECLARED)


def test_superseding_where_nothing_has_landed_is_refused(root, staging):
    document, staging_store = format_1(staging, supersedes=canon.content_hash(b"no such entry"))
    with pytest.raises(store.LandingRefused, match="nothing has landed there"):
        _land(root, document, staging_store, rerun=DECLARED)


def test_results_that_differ_only_in_conditions_are_both_current(root, staging):
    """Scenario 22."""
    session = conditions.build({}, {}, "session", "whole")
    first, staging_store = format_1(staging)
    second, _ = format_1(staging, entry_conditions=session, f1=0.5)
    first_path, _ = _land(root, first, staging_store)
    second_path, landed = _land(root, second, staging_store)
    assert landed and first_path.parent != second_path.parent
    point = coords.Coordinates.of(COORDINATES)
    assert store.current(root, point, conditions.digest(CONDITIONS)).file_name == first_path.name
    assert store.current(root, point, conditions.digest(session)).file_name == second_path.name
    assert _landed(root, first_path)["supersedes"] is None
    assert _landed(root, second_path)["supersedes"] is None
    assert store.problems(root) == []


def test_other_seeds_and_splits_do_not_occupy_these_coordinates(root, staging):
    first, staging_store = format_1(staging)
    second, _ = format_1(staging, coordinates={**COORDINATES, "seed": 1}, f1=0.5)
    _land(root, first, staging_store)
    _, landed = _land(root, second, staging_store)
    assert landed and len(store.entry_files(root)) == 2


def test_an_imported_entry_lands_as_v0_and_a_run_of_this_harness_supersedes_it(root, staging):
    imported = format_0()
    path, landed = _land(root, imported, None)
    assert landed and path.name.startswith("v0-")
    assert formats.read(_landed(root, path), str(path)).format == 0
    rerun, staging_store = format_1(
        staging, supersedes=canon.content_hash((root / path).read_bytes())
    )
    rerun_path, landed = _land(root, rerun, staging_store, rerun=DECLARED)
    assert landed
    assert [p.name for p in store.entry_files(root)] == sorted([path.name, rerun_path.name])
    point = coords.Coordinates.of(COORDINATES)
    assert store.current(root, point, conditions.digest(CONDITIONS)).format == 1
    assert store.problems(root) == []


def test_an_entry_that_holds_a_private_identifier_is_refused(root, staging):
    document, staging_store = format_1(staging)
    document["compute"]["scratch"] = "/home/" + "someone/work"
    with pytest.raises(store.LandingRefused, match="private identifier: absolute local path"):
        _land(root, document, staging_store)


def test_an_entry_with_no_format_is_refused(root, staging):
    document, staging_store = format_1(staging)
    del document["format"]
    with pytest.raises(EntryRefused, match="the entry states no format"):
        _land(root, document, staging_store)


def test_an_unknown_rerun_word_is_refused(root, staging):
    document, staging_store = format_1(staging)
    with pytest.raises(store.LandingRefused, match="rerun"):
        _land(root, document, staging_store, rerun="yes")


def test_the_command_lands_and_refuses(root, staging, tmp_path, capsys):
    document, _ = format_1(staging)
    proposed = tmp_path / "proposed.json"
    proposed.write_text(json.dumps(document), encoding="utf-8")
    arguments = [
        "land",
        *("--root", str(root)),
        *("--entry", str(proposed)),
        *("--staging", str(staging)),
        *("--rerun", NOT_DECLARED),
    ]
    assert cli.main(arguments) == 0
    assert capsys.readouterr().out.startswith(
        "landed: record/structure-population/0.3.0/xs/latent/"
    )
    assert cli.main(arguments) == 0
    assert capsys.readouterr().out.startswith("already landed, nothing changed: record/")
    assert cli.main(["record", "check", "--root", str(root)]) == 0
    assert capsys.readouterr().out == "1 entries, 0 problems\n"

    del document["budget"]
    proposed.write_text(json.dumps(document), encoding="utf-8")
    assert cli.main(arguments) == 1
    assert capsys.readouterr().err == "tbh: refused: the entry.budget is missing\n"


def test_every_refusal_of_landing_is_a_refusal():
    for kind in (EntryRefused, StagingRefused, store.LandingRefused, canon.CanonRefused):
        assert issubclass(kind, Refusal)
    assert Path(coords.RECORD) == Path("record")


def test_landing_keeps_the_lock_of_every_environment_its_steps_name(root, staging):
    """A step names its environment by the hash of its lock, and the host that built the
    environment is gone when the result lands: the lock arrives with the result."""
    document, store_ = format_1(staging)
    environments = {step["environment"] for step in document["steps"]}
    store.land(root, document, store_, store.RERUN_NOT_DECLARED, NOW)
    kept = sorted((root / "record" / "_env").glob("*.txt"))
    assert {canon.content_hash(path.read_bytes()) for path in kept} == environments
    assert kept[0].name == sorted(environments)[0].removeprefix("sha256:")[:16] + ".txt"
    assert store.problems(root) == []  # a lock is not an entry


def test_a_result_whose_environment_lock_is_not_staged_is_refused_naming_the_step(root, staging):
    document, store_ = format_1(staging)
    document["steps"][0]["environment"] = canon.content_hash(b"torch==9.9\n")
    with pytest.raises(store.LandingRefused) as refusal:
        store.land(root, document, store_, store.RERUN_NOT_DECLARED, NOW)
    assert "step 'val-predict' names environment" in str(refusal.value)
    assert "its lock is not staged" in str(refusal.value)
    assert not (root / "record").exists()


def test_a_staged_lock_that_is_not_a_lock_as_written_is_refused(root, staging, tmp_path):
    document, store_ = format_1(staging)
    untidy = tmp_path / "lock.txt"
    untidy.write_bytes(b"pyarrow==25.0.1\nnumpy==2.4.6\n")  # not sorted: not the written form
    document["steps"][0]["environment"], _ = store_.put(untidy)
    with pytest.raises(store.LandingRefused, match="is not a lock as written"):
        store.land(root, document, store_, store.RERUN_NOT_DECLARED, NOW)
