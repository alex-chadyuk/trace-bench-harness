"""Landing (PRD Behavior step 8; acceptance scenarios 7, 12, 14, 22, 24, 33, 34, 36).

`land` writes an entry into the record of a checkout, or refuses, naming the fault. These tests
land into a scratch folder. What lands for the lab's record is proposed in a pull request and
has landed when the owner merges it."""

import copy
import json
from pathlib import Path

import pytest
from fixture_entries import CHOSEN_ON, CONDITIONS, COORDINATES, format_0, format_1, plant

from tbharness import canon, cli, conditions, coords
from tbharness.errors import Refusal
from tbharness.record import chosen, formats, store
from tbharness.record.schema import EntryRefused
from tbharness.transfer.store import StagingRefused

NOW = "2026-12-02T00:00:00Z"
LATER = "2026-12-03T00:00:00Z"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "checkout").mkdir()
    return tmp_path / "checkout"


@pytest.fixture
def staging(tmp_path):
    (tmp_path / "staging").mkdir()
    return tmp_path / "staging"


def _land(root, document, staging_store, now=NOW):
    """Land an entry in a checkout that holds the plan it names."""
    plant(root, document, kept=False)
    return store.land(root, document, staging_store, now)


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
        _land(root, second, staging_store)
    assert len(store.entry_files(root)) == 1


def test_a_rerun_the_plan_does_not_declare_is_refused(root, staging):
    """Scenario 24."""
    first, staging_store = format_1(staging)
    path, _ = _land(root, first, staging_store)
    earlier = canon.content_hash((root / path).read_bytes())
    second, _ = format_1(staging, f1=0.5, supersedes=earlier)
    wanted = "declares no re-run of what has landed at its point"
    with pytest.raises(store.LandingRefused, match=wanted) as refusal:
        _land(root, second, staging_store)
    assert "structure-population · floor/bigram/none/frozen · 0.3.0 · xs · latent" in str(
        refusal.value
    )
    # the plan is named, so that whoever lands knows which file states no re-run
    assert f"the plan the entry names ({second['plan']['path']})" in str(refusal.value)
    assert len(store.entry_files(root)) == 1


def test_a_declared_rerun_supersedes_and_the_earlier_entry_is_unchanged(root, staging):
    """Scenario 12."""
    first, staging_store = format_1(staging)
    first_path, _ = _land(root, first, staging_store)
    before = (root / first_path).read_bytes()
    earlier = canon.content_hash(before)
    second, _ = format_1(staging, f1=0.5, supersedes=earlier, rerun_entries=[earlier])
    second_path, landed = _land(root, second, staging_store, now=LATER)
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
    second, _ = format_1(staging, f1=0.5, supersedes=first_hash, rerun_entries=[first_hash])
    _land(root, second, staging_store)
    third, _ = format_1(staging, f1=0.75, supersedes=first_hash, rerun_entries=[first_hash])
    with pytest.raises(store.LandingRefused, match="an entry has one successor"):
        _land(root, third, staging_store)


def test_superseding_where_nothing_has_landed_is_refused(root, staging):
    document, staging_store = format_1(staging, supersedes=canon.content_hash(b"no such entry"))
    with pytest.raises(store.LandingRefused, match="nothing has landed there"):
        _land(root, document, staging_store)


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
    # the plan declares the re-run of what the import landed by its adapter version, 0
    rerun, staging_store = format_1(
        staging, supersedes=canon.content_hash((root / path).read_bytes()), rerun_versions=[0]
    )
    rerun_path, landed = _land(root, rerun, staging_store)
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


def test_an_imported_entry_cannot_be_a_rerun(root):
    """Owner's ruling, 2026-12-22. An imported entry names no plan, so none is read for it
    and nothing can declare a re-run for it. Its format says as much: it has no successor
    to name (`supersedes` is null), and a second one at occupied coordinates would be a
    second current entry."""
    path, _ = _land(root, format_0(), None)
    second = format_0()
    second["budget"]["actual"]["amount"] = 1.0
    with pytest.raises(store.LandingRefused, match="would leave a second current entry"):
        _land(root, second, None)
    second["supersedes"] = canon.content_hash((root / path).read_bytes())
    with pytest.raises(EntryRefused, match="the entry.supersedes is .*, not null"):
        _land(root, second, None)
    assert len(store.entry_files(root)) == 1


def test_the_command_lands_and_refuses(root, staging, tmp_path, capsys):
    document, _ = format_1(staging)
    proposed = tmp_path / "proposed.json"
    proposed.write_text(json.dumps(document), encoding="utf-8")
    arguments = [
        "land",
        *("--root", str(root)),
        *("--entry", str(proposed)),
        *("--staging", str(staging)),
    ]
    # nobody states a re-run to the command: it takes no such word
    with pytest.raises(SystemExit):
        cli.main([*arguments, "--rerun", "declared"])
    capsys.readouterr()
    plant(root, document, kept=False)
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
    _land(root, document, store_)
    kept = sorted((root / "record" / "_env").glob("*.txt"))
    assert {canon.content_hash(path.read_bytes()) for path in kept} == environments
    assert kept[0].name == sorted(environments)[0].removeprefix("sha256:")[:16] + ".txt"
    assert store.problems(root) == []  # a lock is not an entry


def test_a_result_whose_environment_lock_is_not_staged_is_refused_naming_the_step(root, staging):
    document, store_ = format_1(staging)
    document["steps"][0]["environment"] = canon.content_hash(b"torch==9.9\n")
    with pytest.raises(store.LandingRefused) as refusal:
        _land(root, document, store_)
    assert "step 'val-predict' names environment" in str(refusal.value)
    assert "its lock is not staged" in str(refusal.value)
    assert not (root / "record").exists()


def test_a_staged_lock_that_is_not_a_lock_as_written_is_refused(root, staging, tmp_path):
    document, store_ = format_1(staging)
    untidy = tmp_path / "lock.txt"
    untidy.write_bytes(b"pyarrow==25.0.1\nnumpy==2.4.6\n")  # not sorted: not the written form
    document["steps"][0]["environment"], _ = store_.put(untidy)
    with pytest.raises(store.LandingRefused, match="is not a lock as written"):
        _land(root, document, store_)


# ---- what a freeze names of its choice, and the plan an entry names (owner's ruling,
# ---- 2026-12-22) ------------------------------------------------------------------------


def _kept_files(root):
    folder = root / chosen.FOLDER
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


def test_landing_keeps_the_sweep_table_and_the_validation_score_documents(root, staging):
    """They go into the record under their content hash, in canonical JSON, as staged. The
    validation predictions are not kept."""
    document, staging_store = format_1(staging)
    chosen_on = document["freeze"]["chosen_on"]
    named = [chosen_on["sweep_table"], *chosen_on["scores"]]
    assert len(named) == 3 and _kept_files(root) == []
    _land(root, document, staging_store)
    assert _kept_files(root) == sorted(f"{name.removeprefix('sha256:')}.json" for name in named)
    for name in named:
        data = (root / chosen.path_of(name)).read_bytes()
        assert canon.content_hash(data) == name and data == CHOSEN_ON[name]
        assert data == canon.canonical(json.loads(data))
    for prediction in chosen_on["predictions"]:
        assert not (root / chosen.path_of(prediction)).exists()
    assert store.problems(root) == []
    # a second result whose freeze names documents of the same content: each is kept once
    other, _ = format_1(staging, coordinates={**COORDINATES, "seed": 1})
    assert other["freeze"]["chosen_on"] == chosen_on
    _land(root, other, staging_store)
    assert len(store.entry_files(root)) == 2 and len(_kept_files(root)) == 3
    assert store.problems(root) == []


def test_an_entry_whose_plan_is_not_in_the_checkout_is_refused(root, staging):
    document, staging_store = format_1(staging)
    with pytest.raises(store.LandingRefused, match="which this checkout does not hold"):
        store.land(root, document, staging_store, NOW)
    assert store.entry_files(root) == [] and _kept_files(root) == []


def test_a_plan_that_a_landed_entry_names_is_kept_unedited(root, staging):
    """An edited plan is no longer the file the entry names by hash: landing refuses, and
    `tbh record check` says so of an entry that has landed."""
    document, staging_store = format_1(staging)
    plant(root, document, kept=False)
    plan = root / document["plan"]["path"]
    written = plan.read_bytes()
    plan.write_bytes(written + b"# a later thought\n")
    with pytest.raises(store.LandingRefused, match="a plan that an entry names is kept unedited"):
        store.land(root, document, staging_store, NOW)
    plan.write_bytes(written)
    path, _ = store.land(root, document, staging_store, NOW)
    assert store.problems(root) == []
    plan.write_bytes(written + b"# a later thought\n")
    (found,) = store.problems(root)
    assert found.startswith(f"{path} names the plan {document['plan']['path']} by ")
    assert found.endswith("a plan that an entry names is kept unedited")
    plan.unlink()
    assert "which this checkout does not hold" in store.problems(root)[0]


def test_a_result_the_plan_has_no_entry_for_is_refused(root, staging):
    """The plan is there as named, and none of its entries is one this result was run
    under: here it names another adapter version than the plan's."""
    document, staging_store = format_1(staging)
    document["versions"]["adapter_version"] = 2
    with pytest.raises(store.LandingRefused, match="holds 0 entries that this result was run"):
        _land(root, document, staging_store)


@pytest.mark.parametrize(
    ("which", "wanted"),
    [
        ("sweep_table", "the sweep table sha256:[0-9a-f]{64} is not there"),
        ("scores", "the validation score document sha256:[0-9a-f]{64} is not there"),
    ],
)
def test_what_the_freeze_names_has_to_be_staged(root, staging, which, wanted):
    document, staging_store = format_1(staging)
    named = document["freeze"]["chosen_on"][which]
    staging_store.fetch(named if isinstance(named, str) else named[0]).unlink()
    with pytest.raises(store.LandingRefused, match=wanted):
        _land(root, document, staging_store)
    assert store.entry_files(root) == [] and _kept_files(root) == []


def test_a_staged_sweep_table_of_other_content_is_refused(root, staging):
    document, staging_store = format_1(staging)
    held = staging_store.fetch(document["freeze"]["chosen_on"]["sweep_table"])
    held.write_bytes(held.read_bytes().replace(b"0.25", b"0.26"))
    with pytest.raises(store.LandingRefused, match="is not the content it is named by"):
        _land(root, document, staging_store)


def test_a_kept_document_that_is_gone_or_edited_fails_the_record_check(root, staging):
    document, staging_store = format_1(staging)
    path, _ = _land(root, document, staging_store)
    kept = root / chosen.path_of(document["freeze"]["chosen_on"]["scores"][0])
    data = kept.read_bytes()
    kept.write_bytes(data.replace(b"0.05", b"0.06"))
    assert store.problems(root) == [
        f"{path}: the validation score document {document['freeze']['chosen_on']['scores'][0]} "
        "is not the content it is named by"
    ]
    kept.unlink()
    assert store.problems(root)[0].endswith("is not there")
    kept.write_bytes(data)
    assert store.problems(root) == []


def _choice(root, staging, change=None, **made):
    """`chosen.kept` for the fixture entry, after `change(table, scores)` has altered the
    sweep table and the score documents (parsed) that its freeze names. The freeze is made
    to name them as altered, so that only the check asked about can refuse."""
    document, _ = format_1(staging, **made)
    plant(root, document, kept=False)
    _, plan_entry = chosen.plan_of(root, document, "the entry")
    chosen_on = document["freeze"]["chosen_on"]
    table = json.loads(CHOSEN_ON[chosen_on["sweep_table"]])
    scores = {name: json.loads(CHOSEN_ON[name]) for name in chosen_on["scores"]}
    kept = {}
    if change is not None:
        kept = change(table, scores) or {}
    held = {canon.hash_of(score): canon.canonical(score) for score in scores.values()}
    held[canon.hash_of(table)] = canon.canonical(table)
    document["freeze"]["chosen_on"] = {
        "sweep_table": canon.hash_of(table),
        "predictions": sorted({row["validation"] for row in table["rows"]}),
        "scores": sorted(set(held) - {canon.hash_of(table)}),
        **kept,
    }
    return document, lambda: chosen.kept(document, plan_entry, held.get, "the entry")


def _restated(table, scores):
    """Make each row of an altered table name its score document as it is now."""
    by_value = {
        score["output"]["directed"]["f1"]: canon.hash_of(score) for score in scores.values()
    }
    for row in table["rows"]:
        row["score"] = by_value[row["value"]]


def test_the_fixtures_choice_is_borne_out(root, staging):
    document, kept = _choice(root, staging)
    assert sorted(kept()) == sorted(
        [document["freeze"]["chosen_on"]["sweep_table"], *document["freeze"]["chosen_on"]["scores"]]
    )


def test_the_rows_name_exactly_what_the_freeze_lists(root, staging):
    other = canon.content_hash(b"another validation prediction")
    _, kept = _choice(root, staging, lambda table, scores: {"predictions": [other]})
    with pytest.raises(store.LandingRefused, match="rows name the predictions .* the freeze lists"):
        kept()
    _, kept = _choice(root, staging, lambda table, scores: {"scores": [other]})
    with pytest.raises(store.LandingRefused, match="rows name the scores .* and the freeze lists"):
        kept()


def test_a_rows_value_is_the_metric_of_the_score_document_it_names(root, staging):
    """The agent's addition to the approved checks: it is what keeping the score documents
    is for. A table that states another number than its score document holds is refused."""

    def another_number(table, scores):
        table["rows"][1]["value"] = 0.2

    _, kept = _choice(root, staging, another_number)
    with pytest.raises(store.LandingRefused, match="states 0.2, and the score document it names"):
        kept()


def test_the_rows_are_the_plans_candidates_at_each_value_of_its_cut_once(root, staging):
    def one_missing(table, scores):
        dropped = table["rows"].pop()
        del scores[dropped["score"]]

    def one_twice(table, scores):
        table["rows"].append(dict(table["rows"][0]))

    def another_value(table, scores):
        table["rows"][1]["cut"] = 0.75

    for change, wanted in (
        (one_missing, "the plan lists 0.5 for 'cut', and no row of the sweep table holds it"),
        (one_twice, "holds 3 rows, which are not the plan's 2 candidates"),
        (another_value, "the plan lists 0.5 for 'cut', and no row of the sweep table holds it"),
    ):
        _, kept = _choice(root, staging, change)
        with pytest.raises(store.LandingRefused, match=wanted):
            kept()


def test_the_plans_rule_applied_again_has_to_pick_what_the_freeze_states(root, staging):
    """The freeze states the first value of the cut. Where the table's numbers make the
    plan's rule pick the other, the result is refused; and so where they are equal, since
    the plan breaks a tie over the cut by the larger value."""

    def the_other_wins(table, scores):
        for score in scores.values():
            score["output"]["directed"]["f1"] = 1.0 - score["output"]["directed"]["f1"]
        for row in table["rows"]:
            row["value"] = 1.0 - row["value"]
        _restated(table, scores)

    def a_tie(table, scores):
        (larger,) = [n for n, score in scores.items() if score["output"]["directed"]["f1"] == 0.25]
        for name in [name for name in scores if name != larger]:
            del scores[name]
        for row in table["rows"]:
            row["value"] = 0.25
        _restated(table, scores)

    for change in (the_other_wins, a_tie):
        _, kept = _choice(root, staging, change)
        with pytest.raises(store.LandingRefused, match="the plan's rule picks the cut") as refusal:
            kept()
        assert "'value': 0.5" in str(refusal.value) and "'value': 0.0" in str(refusal.value)


def test_a_sweep_table_of_another_metric_than_the_plan_selects_by_is_refused(root, staging):
    def another_metric(table, scores):
        table["metric"] = "directed.precision"

    _, kept = _choice(root, staging, another_metric)
    with pytest.raises(store.LandingRefused, match="and the plan selects by directed.f1"):
        kept()


def test_a_kept_document_is_canonical_json(root, staging):
    document, _ = _choice(root, staging)
    plant(root, document, kept=False)
    _, plan_entry = chosen.plan_of(root, document, "the entry")
    chosen_on = document["freeze"]["chosen_on"]
    spaced = json.dumps(json.loads(CHOSEN_ON[chosen_on["sweep_table"]]), indent=1).encode()
    held = {**CHOSEN_ON, canon.content_hash(spaced): spaced}
    chosen_on["sweep_table"] = canon.content_hash(spaced)
    with pytest.raises(store.LandingRefused, match="is not written in canonical JSON"):
        chosen.kept(document, plan_entry, held.get, "the entry")


def test_a_listed_value_is_compared_in_the_written_form_the_table_holds():
    """No adapter declaration is asked: the one conversion a written form makes is a whole
    number given for a float."""
    assert chosen._same(64, 64.0) and chosen._same(64.0, 64.0) and chosen._same(-0.0, 0.0)
    assert chosen._same(64, 64) and not chosen._same(64.0, 64)
    assert not chosen._same(64.5, 64.0) and not chosen._same(True, 1.0)
    assert chosen._same("end", "end") and not chosen._same("end", "start")
    assert chosen._same([1, 2], [1.0, 2.0]) and not chosen._same([1], [1.0, 2.0])
