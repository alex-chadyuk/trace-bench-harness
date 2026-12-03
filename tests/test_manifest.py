"""Step manifests and the chain check (acceptance scenarios 33 and 34; plan reading R16)."""

import copy

import pytest
from fixture_entries import format_1

from tbharness import canon, manifest


@pytest.fixture
def steps(tmp_path):
    return format_1(tmp_path)[0]["steps"]


def test_the_fixture_chain_is_sound(steps):
    by_name = manifest.check_steps(steps, "steps")
    assert list(by_name) == ["val-predict", "val-score", "freeze", "test-read", "test-score"]


def test_a_manifest_is_named_by_its_own_hash(steps):
    assert manifest.manifest_hash(steps[0]) == canon.hash_of(steps[0])
    changed = copy.deepcopy(steps[0])
    changed["command"].append("--more")
    assert manifest.manifest_hash(changed) != manifest.manifest_hash(steps[0])


@pytest.mark.parametrize("field", sorted(manifest.SCHEMA["entry"]))
def test_a_manifest_missing_a_field_is_refused_naming_it(steps, field):
    del steps[1][field]
    with pytest.raises(manifest.ManifestRefused, match=rf"steps\[1\]\.{field} is missing"):
        manifest.check_steps(steps, "steps")


def test_a_method_step_states_its_isolation_and_a_truth_step_has_none(steps):
    steps[0]["isolation"] = None
    with pytest.raises(manifest.ManifestRefused, match=r"steps\[0\]\.isolation is missing"):
        manifest.check_steps(steps, "steps")
    steps[0]["isolation"] = copy.deepcopy(steps[3]["isolation"])
    steps[1]["isolation"] = copy.deepcopy(steps[3]["isolation"])
    with pytest.raises(manifest.ManifestRefused, match="ran no method"):
        manifest.check_steps(steps, "steps")


def test_a_read_whose_hash_no_earlier_step_wrote_is_refused_naming_the_step(steps):
    steps[3]["read"][1]["hash"] = canon.content_hash(b"other chosen settings")
    with pytest.raises(
        manifest.ManifestRefused, match=r"step 3 \(test-read\): read chosen-settings"
    ):
        manifest.check_steps(steps, "steps")


def test_a_read_of_the_right_hash_and_wrong_size_is_refused(steps):
    steps[1]["read"][0]["bytes"] += 1
    with pytest.raises(manifest.ManifestRefused, match=r"step 1 \(val-score\)"):
        manifest.check_steps(steps, "steps")


def test_a_read_from_a_later_or_unknown_step_is_refused(steps):
    steps[1]["read"][0]["from_step"] = "test-score"
    with pytest.raises(manifest.ManifestRefused, match="not an earlier step"):
        manifest.check_steps(steps, "steps")


def test_a_gap_in_the_chain_is_refused_naming_the_step(steps):
    """Nothing later reads what `val-score` wrote: the chain no longer runs through it."""
    steps[2]["read"] = []
    with pytest.raises(manifest.ManifestRefused, match=r"step 1 \(val-score\): no later step read"):
        manifest.check_steps(steps, "steps")


def test_two_steps_of_one_name_are_refused(steps):
    steps[1]["step"] = "val-predict"
    with pytest.raises(manifest.ManifestRefused, match="a second step of that name"):
        manifest.check_steps(steps, "steps")


@pytest.mark.parametrize("place", ["", "replica:", "somewhere", "no replica named", "replica:a b"])
def test_a_step_that_does_not_say_where_it_ran_is_refused_naming_it(steps, place):
    """Scenario 33: a replica's name, or a note that the step ran off the cloud. Only an
    imported step may say that no replica was named."""
    steps[2]["host"]["place"] = place
    with pytest.raises(manifest.ManifestRefused, match=r"step 2 \(freeze\): states neither"):
        manifest.check_steps(steps, "steps")


def test_the_places_a_step_may_name():
    assert manifest.is_place("replica:gpu-1", imported=False)
    assert manifest.is_place("off cloud", imported=False)
    assert manifest.is_place("no replica named", imported=True)
    assert not manifest.is_place("no replica named", imported=False)
    assert not manifest.is_place(None, imported=True)


def test_a_method_step_on_a_truth_marked_host_is_refused(steps):
    steps[3]["host"]["holds_truth"] = True
    with pytest.raises(
        manifest.ManifestRefused, match=r"step 3 \(test-read\): a method step on a host"
    ):
        manifest.check_steps(steps, "steps")


def test_a_truth_step_on_a_method_marked_host_is_refused(steps):
    steps[4]["host"]["ran_method"] = True
    with pytest.raises(
        manifest.ManifestRefused, match=r"step 4 \(test-score\): a truth-reading step"
    ):
        manifest.check_steps(steps, "steps")


def test_a_method_step_and_a_truth_step_on_one_host_are_refused_whatever_the_marks_say(steps):
    steps[4]["host"]["id"] = steps[0]["host"]["id"]
    with pytest.raises(manifest.ManifestRefused, match="on one host"):
        manifest.check_steps(steps, "steps")


def test_a_result_with_no_step_is_refused():
    with pytest.raises(manifest.ManifestRefused, match="at least one step"):
        manifest.check_steps([], "steps")


def test_a_step_is_a_method_process_or_the_harnesss_own(steps):
    """A method process states its isolation. A step of the harness's own states none, and a
    step on the truth side is always the harness's own. A method host has some of its own
    too: where nothing is chosen on validation, it writes the freeze."""
    own = dict(steps[0], program={"name": "tbharness:freeze", "version": "1"}, isolation=None)
    manifest.check(own, "step")
    with pytest.raises(manifest.ManifestRefused, match="isolation is given for a step that ran no"):
        manifest.check(dict(own, isolation=steps[0]["isolation"]), "step")
    with pytest.raises(manifest.ManifestRefused, match="a step on the truth side is the harness's"):
        manifest.check(dict(steps[1], program={"name": "floor:x", "version": "1"}), "step")
    with pytest.raises(manifest.ManifestRefused, match="a method step states its isolation"):
        manifest.check(dict(steps[0], isolation=None), "step")
