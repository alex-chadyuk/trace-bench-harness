"""Entry formats 0 and 1 and their readers (Non-Negotiable 13; acceptance scenarios 7, 11, 14,
33, 34, 35).

Every field of a format is required, and the check names the first one missing. A field an
older format did not carry reads back as *not recorded*; no reader supplies a value."""

import copy
import json
import tempfile
from pathlib import Path

import pytest
from fixture_entries import format_0, format_1

from tbharness import canon
from tbharness.record import formats
from tbharness.record.entry import NOT_RECORDED, Entry
from tbharness.record.formats import f0, f1
from tbharness.record.schema import EntryRefused
from tbharness.transfer import store as transfer

NOW = "2026-12-02T00:00:00Z"


@pytest.fixture
def one(tmp_path):
    """A complete format-1 entry as landed: staged, with receipts."""
    document, store = format_1(tmp_path)
    return transfer.stage(document, store, NOW)


def _paths(value, kind, types, prefix):
    """Every field path the schema requires of this document, as (path, keys to reach it)."""
    if isinstance(kind, dict) and "ref" in kind:
        yield from _paths(value, types[kind["ref"]], types, prefix)
    elif isinstance(kind, dict) and "fields" in kind and isinstance(value, dict):
        for name, field_kind in kind["fields"].items():
            yield (*prefix, name)
            yield from _paths(value[name], field_kind, types, (*prefix, name))
    elif isinstance(kind, dict) and "list" in kind and isinstance(value, list):
        for index, item in enumerate(value[:1]):
            yield from _paths(item, kind["list"], types, (*prefix, index))
    elif isinstance(kind, dict) and "map" in kind and isinstance(value, dict):
        for name in sorted(value):
            yield from _paths(value[name], kind["map"], types, (*prefix, name))
    elif isinstance(kind, dict) and "one_of" in kind:
        for option in kind["one_of"]:
            resolved = (
                types[option["ref"]] if isinstance(option, dict) and "ref" in option else option
            )
            if isinstance(resolved, dict) and "fields" in resolved and isinstance(value, dict):
                if set(value) == set(resolved["fields"]):
                    yield from _paths(value, resolved, types, prefix)


def _dotted(path):
    text = "the entry"
    for key in path:
        text += f"[{key}]" if isinstance(key, int) else f".{key}"
    return text


def _without(document, path):
    changed = copy.deepcopy(document)
    target = changed
    for key in path[:-1]:
        target = target[key]
    del target[path[-1]]
    return changed


def _only_field(document, path):
    """Whether the field at `path` is the only one of its object: with it removed, nothing is
    left to tell which of a field's alternative forms was meant."""
    target = document
    for key in path[:-1]:
        target = target[key]
    return len(target) == 1


def _field_cases(reader, document):
    """Every required field but `format` itself, whose absence has a test and a wording of its
    own."""
    kind = {"fields": reader.SCHEMA["entry"]}
    return [
        pytest.param(path, id=_dotted(path))
        for path in _paths(document, kind, reader.SCHEMA["types"], ())
        if path != ("format",)
    ]


def _complete_format_1():
    with tempfile.TemporaryDirectory() as folder:
        document, store = format_1(Path(folder))
        return transfer.stage(document, store, NOW)


_ONE = _complete_format_1()  # read at collection, to list every field the format requires
_ZERO = format_0()


def test_the_fixture_entries_are_complete(one):
    assert f1.check(one, "the entry") is one
    assert f0.check(format_0(), "the entry")
    assert len(_field_cases(f1, _ONE)) > 80
    assert len(_field_cases(f0, _ZERO)) > 40


@pytest.mark.parametrize("path", _field_cases(f1, _ONE))
def test_a_format_1_entry_missing_any_field_is_refused_naming_it(one, path):
    """Acceptance scenario 7, for every field of the format, nested ones included."""
    with pytest.raises(EntryRefused) as refusal:
        formats.read(_without(one, path), "the entry")
    expected = "is missing" if _only_field(one, path) else f"{_dotted(path)} is missing"
    assert expected in str(refusal.value)


@pytest.mark.parametrize("path", _field_cases(f0, _ZERO))
def test_a_format_0_entry_missing_any_field_is_refused_naming_it(path):
    with pytest.raises(EntryRefused) as refusal:
        formats.read(_without(format_0(), path), "the entry")
    assert f"{_dotted(path)} is missing" in str(refusal.value)


def test_a_field_that_is_not_of_the_format_is_refused_naming_it(one):
    one["notes"] = "an extra"
    with pytest.raises(EntryRefused, match="the entry.notes is not a field of this format"):
        formats.read(one, "the entry")


def test_an_entry_that_states_no_format_is_refused(one):
    del one["format"]
    with pytest.raises(EntryRefused, match="the entry states no format"):
        formats.read(one, "the entry")


@pytest.mark.parametrize("stated", [2, "1", 1.0, None, True])
def test_an_entry_of_an_unknown_format_is_refused(one, stated):
    one["format"] = stated
    with pytest.raises(EntryRefused, match="format"):
        formats.read(one, "the entry")


def test_a_budget_may_be_stated_or_not_and_an_overrun_is_not_a_fault(one):
    """Scenarios 7 and 14: "no budget stated" is not a missing field; overrunning a stated
    budget does not stop a result from landing; both amounts are recorded."""
    one["budget"] = {
        "planned": {"amount": 1.0, "unit": "hours"},
        "actual": {"amount": 3.0, "unit": "hours"},
    }
    assert formats.read(one, "the entry").budget["actual"]["amount"] == 3.0
    one["budget"]["planned"] = "no budget stated"
    assert formats.read(one, "the entry").budget["planned"] == "no budget stated"
    one["budget"]["planned"] = "none"
    with pytest.raises(EntryRefused, match="the entry.budget.planned"):
        formats.read(one, "the entry")


def test_the_digest_an_entry_states_is_its_conditions_own(one):
    one["conditions"] = {**one["conditions"], "grain": "session"}
    with pytest.raises(EntryRefused, match="conditions_digest"):
        formats.read(one, "the entry")


def test_the_freeze_names_the_chosen_settings_the_entry_embeds(one):
    """Scenario 11: the freeze's hash, the embedded chosen settings and the test read's
    manifest agree, or the entry is refused."""
    one["freeze"]["chosen_settings"]["chosen"] = {"context": 4}
    with pytest.raises(EntryRefused, match="chosen settings embedded in the entry hash to"):
        formats.read(one, "the entry")


def test_the_test_reads_manifest_names_the_same_chosen_settings(one):
    other = canon.content_hash(b"settings chosen some other way")
    one["steps"][2]["wrote"][0]["hash"] = other  # the freeze step publishes other settings,
    one["steps"][3]["read"][1]["hash"] = other  # and the test read fetches those
    with pytest.raises(EntryRefused, match="a step read chosen settings"):
        formats.read(one, "the entry")


def test_a_freeze_that_no_step_read_is_refused(one):
    one["steps"][3]["read"][1]["role"] = "settings"
    with pytest.raises(EntryRefused, match="the freeze is not linked to the test read"):
        formats.read(one, "the entry")


def test_the_recorded_times_are_kept_and_not_compared(one):
    """For a result this harness ran the link by content is the check: a freeze whose recorded
    time is later than the test read's start is not refused (two hosts, two clocks)."""
    one["freeze"]["time"] = "2026-12-01T23:59:59Z"
    _restate_the_freeze(one)
    assert formats.read(one, "the entry").freeze["time"] == "2026-12-01T23:59:59Z"


def _restate_the_freeze(document):
    """Make the freeze step and the step that scores test name the entry's freeze as it
    stands: a freeze is named by its content."""
    data = canon.canonical(document["freeze"])
    named = {"hash": canon.content_hash(data), "bytes": len(data)}
    document["steps"][2]["wrote"][1].update(named)
    document["steps"][4]["read"][1].update(named)


def test_an_entry_that_chose_only_its_cut_is_scored_from_its_freeze(one):
    """Scenario 11, the second link (owner's ruling of 2026-12-09; the PRD's sentence was
    authorised on 2026-12-17). Where only the cut is chosen the freeze is ordered against
    test scoring: the step that scored test names the freeze by content hash, and the
    freeze names nothing of the test read."""
    assert one["freeze"]["cut"] is not None and one["freeze"]["chosen_settings"]["chosen"] == {}
    formats.read(one, "the entry")
    # a freeze that is not the one the scoring step names
    other = copy.deepcopy(one)
    other["freeze"]["cut"]["value"] = 0.5
    with pytest.raises(EntryRefused, match="an entry that chose only its cut is scored from"):
        formats.read(other, "the entry")
    # a scoring step that names no freeze at all
    other = copy.deepcopy(one)
    other["steps"][4]["read"].pop(1)
    other["steps"][2]["wrote"].pop(1)
    with pytest.raises(EntryRefused, match="names the freeze by no hash"):
        formats.read(other, "the entry")
    # a freeze that was chosen on something no step wrote as a validation prediction: here,
    # on the ranking the test read wrote
    other = copy.deepcopy(one)
    other["freeze"]["chosen_on"]["predictions"] = [other["steps"][3]["wrote"][0]["hash"]]
    _restate_the_freeze(other)
    with pytest.raises(EntryRefused, match="a freeze names nothing of the test read"):
        formats.read(other, "the entry")
    # the order of the two steps in the chain is not what is held: the test read may come
    # before the freeze, as it does on the hosts
    moved = copy.deepcopy(one)
    settings = moved["steps"][2]["wrote"][0]
    own = {**moved["steps"][0], "step": "chosen-settings", "read": [], "wrote": [settings]}
    moved["steps"][3]["read"][1]["from_step"] = "chosen-settings"
    moved["steps"] = [
        moved["steps"][0],
        own,
        moved["steps"][3],
        moved["steps"][1],
        moved["steps"][2],
        moved["steps"][4],
    ]
    formats.read(moved, "the entry")


def test_a_test_entry_carries_a_freeze_and_a_validation_entry_none(one):
    kept = one["freeze"]
    one["freeze"] = None
    with pytest.raises(EntryRefused, match="the entry.freeze is missing: a test entry records it"):
        formats.read(one, "the entry")
    one["freeze"] = kept
    one["coordinates"]["split"] = kept["chosen_settings"]["coordinates"]["split"] = "val"
    with pytest.raises(EntryRefused, match="the entry.freeze is given at split val"):
        formats.read(one, "the entry")


def _not_run(one, split, keep):
    """The fixture entry as a point not run at `split`, keeping the steps named and
    closing with the truth host's note, which names what it was sent of each kept step."""
    read = [
        item
        for step in one["steps"]
        for item in step["read"]
        if item["from_step"] in keep and item["role"] != "chosen-settings"
    ]
    read = [item for item in read if item["from_step"] == keep[-1] or item["role"] != "sweep-table"]
    note = {**one["steps"][-1], "step": "not-run", "read": read, "wrote": []}
    one["steps"] = [step for step in one["steps"] if step["step"] in keep] + [note]
    one["coordinates"]["split"] = split
    one["scores"] = {name: {"not_run": "it did not run"} for name in one["scores"]}
    one["predictions"] = {name: {"held": False, "reason": "not run"} for name in one["scores"]}
    if split == "val":
        one["freeze"] = None
    return one


def test_the_start_of_the_test_read_follows_the_test_read_not_the_split(one):
    """Owner's ruling, 2026-12-18. An entry states `test_read_started` wherever one of its
    steps is a test read, at split `val` as at `test`, and it is that step's start."""
    started = one["steps"][3]["started"]
    assert one["steps"][3]["step"] == "test-read" and one["test_read_started"] == started
    one["test_read_started"] = "2026-12-01T10:10:01Z"
    with pytest.raises(EntryRefused, match=r"the entry's test read \(test-read\) started at"):
        formats.read(one, "the entry")
    one["test_read_started"] = None
    with pytest.raises(EntryRefused, match="the entry.test_read_started is missing: the entry's"):
        formats.read(one, "the entry")


def test_a_point_not_run_at_val_states_the_start_of_a_test_read_it_holds(one):
    """A validation that could not be scored after the test read was made: not run at `val`,
    no freeze, the test read a step, and its start stated."""
    started = one["test_read_started"]
    _not_run(one, "val", ("val-predict", "test-read"))
    one["steps"][1]["read"] = one["steps"][1]["read"][:1]  # it read no chosen settings here
    assert formats.read(one, "the entry").test_read_started == started
    one["test_read_started"] = None
    with pytest.raises(EntryRefused, match="an entry with a test read records that"):
        formats.read(one, "the entry")


def test_a_point_not_run_at_val_with_no_test_read_states_no_start(one):
    _not_run(one, "val", ())
    with pytest.raises(EntryRefused, match="test_read_started is given, and no step of the entry"):
        formats.read(one, "the entry")
    one["test_read_started"] = None
    assert formats.read(one, "the entry").test_read_started is None


def test_a_test_entry_whose_test_read_left_no_result_states_when_it_started(one):
    """Not run at `test`: the test read is the process that failed, so no step is one, and
    the entry states the start of that process."""
    _not_run(one, "test", ("val-predict", "val-score", "freeze"))
    assert formats.read(one, "the entry").test_read_started == "2026-12-01T10:10:00Z"
    one["test_read_started"] = None
    with pytest.raises(EntryRefused, match="test_read_started is missing: a test entry records"):
        formats.read(one, "the entry")


def test_a_points_test_is_read_once(one):
    again = {**one["steps"][3], "step": "test-read-again"}
    one["steps"].insert(4, again)
    with pytest.raises(EntryRefused, match=r"2 steps read test \(test-read, test-read-again\)"):
        formats.read(one, "the entry")


def test_a_broken_link_between_steps_is_refused_naming_the_step(one):
    one["steps"][4]["read"][0]["hash"] = canon.content_hash(b"some other ranking")
    with pytest.raises(
        EntryRefused, match=r"step 4 \(test-score\): read prediction:type-level-ranking"
    ):
        formats.read(one, "the entry")


def test_a_prediction_file_no_step_wrote_is_refused(one):
    one["predictions"]["type-level"]["hash"] = canon.content_hash(b"a file from nowhere")
    with pytest.raises(EntryRefused, match="the entry.predictions.type-level: no step wrote"):
        formats.read(one, "the entry")


def test_a_score_the_last_step_did_not_write_is_refused(one):
    """Scenario 34: the chain runs to the scores. A score edited after scoring no longer has
    the hash the scoring step's manifest names."""
    one["scores"]["type-level"]["output"]["directed"]["f1"] = 0.99
    with pytest.raises(EntryRefused, match="the entry.scores.type-level: the last step"):
        formats.read(one, "the entry")


def test_an_entry_is_wholly_scored_or_wholly_not_run(one):
    """Owner's ruling, 2026-12-18, narrowing the choice of 2026-12-02 that one scored object
    of an entry might be recorded as not run beside others that were scored."""
    one["scores"]["type-level-ranking"] = {"not_run": "the ranking was not scored"}
    with pytest.raises(
        EntryRefused,
        match="scores.type-level-ranking says that it was not run, and the entry.scores."
        "type-level is scored: an entry is wholly scored or wholly not run",
    ):
        formats.read(one, "the entry")
    one["scores"] = {name: {"not_run": "nothing ran"} for name in one["scores"]}
    with pytest.raises(EntryRefused, match="predictions.type-level is held, and every score says"):
        formats.read(one, "the entry")
    # A point that was not run holds no prediction file either, and is then a record of that.
    one["predictions"] = {name: {"held": False, "reason": "not run"} for name in one["scores"]}
    assert formats.read(one, "the entry").scores["type-level"] == {"not_run": "nothing ran"}
    one["scores"] = {}
    with pytest.raises(EntryRefused, match="the entry.scores holds no score"):
        formats.read(one, "the entry")


def test_format_1_reads_back_with_every_field_recorded(one):
    entry = formats.read(one, "the entry")
    assert isinstance(entry, Entry) and entry.format == 1
    assert entry.hash == canon.hash_of(one)
    assert entry.stamp == "20261201T102100Z"  # when its last step ended
    assert entry.freeze["chosen"] == {} and entry.freeze["cut"]["value"] == 0.0
    assert [step["place"] for step in entry.steps] == [
        "replica:method-1",
        "off cloud",
        "off cloud",
        "replica:method-1",
        "off cloud",
    ]
    assert entry.predictions["type-level"]["held"] is True

    def leaves(value):
        if isinstance(value, dict):
            for item in value.values():
                yield from leaves(item)
        elif isinstance(value, list):
            for item in value:
                yield from leaves(item)
        else:
            yield value

    for field in ("versions", "plan", "freeze", "budget", "steps", "predictions", "scores"):
        assert NOT_RECORDED not in list(leaves(getattr(entry, field))), field


def test_format_0_reads_back_with_what_it_did_not_carry_as_not_recorded():
    """Scenario 35: every earlier entry is read, and a field its format did not carry is not
    recorded, never a supplied value."""
    document = format_0()
    before = canon.canonical(document)
    entry = formats.read(document, "the entry")
    assert canon.canonical(document) == before  # reading converts; it does not rewrite
    assert entry.format == 0 and entry.stamp == "v0"
    assert entry.plan is NOT_RECORDED
    assert entry.versions["adapter_version"] == 0
    assert entry.versions["benchmark_version"] == "0.3.0"
    for field in (
        "harness_commit",
        "algorithm",
        "scorer_commit",
        "dataset_revision",
        "corpus_manifest_hash",
    ):
        assert entry.versions[field] is NOT_RECORDED, field
    assert entry.freeze["chosen"] == {} and entry.freeze["time"] == "2026-10-10T01:54:21Z"
    for field in (
        "chosen_settings_hash",
        "chosen_on",
        "harness_commit",
        "scorer_commit",
        "plan_hash",
    ):
        assert entry.freeze[field] is NOT_RECORDED, field
    assert [step["manifest"] for step in entry.steps] == [NOT_RECORDED, NOT_RECORDED]
    assert [step["side"] for step in entry.steps] == [NOT_RECORDED, NOT_RECORDED]
    assert entry.scores["type-level"]["output"]["directed"]["f1"] == 0.36
    assert entry.scores["type-level"]["benchmark"] is NOT_RECORDED
    assert entry.budget["planned"] == "no budget stated"
    assert entry.extra["unscored"] == {"coverage": {"scoreable_fraction": 0.5}}
    assert entry.extra["imported_from"]["commit"] == "9" * 40


def test_not_recorded_is_shown_as_such_and_cannot_be_written():
    assert repr(NOT_RECORDED) == "not recorded" and not NOT_RECORDED
    assert type(NOT_RECORDED)() is NOT_RECORDED
    with pytest.raises(TypeError):
        json.dumps({"plan": NOT_RECORDED})
    with pytest.raises(canon.CanonRefused, match="no canonical form"):
        canon.canonical({"plan": NOT_RECORDED})


def test_an_imported_step_with_no_replica_named_says_so_and_is_not_refused():
    """Scenarios 7 and 33."""
    document = format_0()
    assert document["steps"][0]["place"] == "no replica named"
    assert formats.read(document, "the entry").steps[0]["place"] == "no replica named"
    document["steps"][0]["place"] = ""
    with pytest.raises(EntryRefused, match=r"steps\[0\] \(test-read\): states neither"):
        formats.read(document, "the entry")


def test_an_imported_result_the_earlier_harness_froze_nothing_for_says_so():
    """Owner's ruling, 2026-12-05: a method that chose nothing on validation has no freeze in
    the earlier harness, and its imported entry states `freeze: null`. Its test read's start
    is still recorded. A result this harness ran always carries a freeze (format 1)."""
    document = format_0()
    document["freeze"] = None
    entry = formats.read(document, "the entry")
    assert entry.freeze is None and entry.extra["freeze_source"] is None
    assert entry.test_read_started == document["test_read_started"]
    document["test_read_started"] = None
    with pytest.raises(EntryRefused, match="test_read_started is missing: a test read records"):
        formats.read(document, "the entry")


def test_an_imported_validation_read_carries_neither_a_freeze_nor_a_start():
    document = format_0()
    document["coordinates"]["split"] = "val"
    with pytest.raises(EntryRefused, match="the entry.freeze is given for a validation read"):
        formats.read(document, "the entry")


def test_an_imported_freeze_is_earlier_than_its_test_read():
    """Scenario 11, imported half: with no content link, the order is checked on the two times
    the earlier harness recorded."""
    document = format_0()
    document["freeze"]["time"] = document["test_read_started"]
    with pytest.raises(EntryRefused, match="is not earlier than the start of the test read"):
        formats.read(document, "the entry")


def test_a_cut_the_score_step_applied_is_frozen_before_that_score_step():
    """Owner's ruling, 2026-12-09: where the method's run was given no cut and the earlier
    score step applied one, the freeze is earlier than that score step, not than the test
    read. The fixture's test read starts at 01:58:00 and its score step at 02:00:34."""
    document = format_0()
    document["freeze"]["time"] = "2026-10-10T01:59:00Z"  # after the test read started
    with pytest.raises(EntryRefused, match="is not earlier than the start of the test read"):
        formats.read(document, "the entry")
    document["freeze"]["cut"]["applied_by"] = "score"
    assert formats.read(document, "the entry").freeze["cut"]["applied_by"] == "score"
    # the freeze must still be the earlier of the two
    document["freeze"]["time"] = "2026-10-10T02:00:34Z"
    with pytest.raises(
        EntryRefused, match="not earlier than the start of the score step that applied its cut"
    ):
        formats.read(document, "the entry")
    # one score step applied the cut: not none, and not two
    document["freeze"]["time"] = "2026-10-10T01:59:00Z"
    document["steps"].append(dict(document["steps"][1]))
    with pytest.raises(EntryRefused, match="has 2 steps named 'score'"):
        formats.read(document, "the entry")
    document["steps"] = document["steps"][:1]
    with pytest.raises(EntryRefused, match="has 0 steps named 'score'"):
        formats.read(document, "the entry")


def test_a_cut_says_who_applied_it_in_one_word_or_not_at_all():
    document = format_0()
    document["freeze"]["cut"]["applied_by"] = "test-read"
    with pytest.raises(EntryRefused, match="the entry.freeze"):
        formats.read(document, "the entry")


def test_an_imported_entry_supersedes_nothing_and_is_adapter_version_0():
    document = format_0()
    document["supersedes"] = canon.content_hash(b"x")
    with pytest.raises(EntryRefused, match="the entry.supersedes"):
        formats.read(document, "the entry")
    document = format_0()
    document["versions"]["adapter_version"] = 1
    with pytest.raises(EntryRefused, match="the entry.versions.adapter_version"):
        formats.read(document, "the entry")


def test_each_format_has_a_reader_and_its_schema_states_its_number():
    readers = formats.readers()
    assert sorted(readers) == [0, 1]
    for number, reader in readers.items():
        assert reader.FORMAT == number
        assert json.loads(reader.SCHEMA_FILE.read_text())["format"] == number
        assert reader.SCHEMA_FILE in reader.SCHEMA_FILES
