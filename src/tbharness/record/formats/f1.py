"""Entry format 1: a result this harness ran.

Every field is required (`schema-1.json`); the check names the first one missing. Beyond the
field list, an entry of this format is refused unless:

- its steps form an unbroken chain and keep the host rules (`manifest.check_steps`);
- its freeze names its chosen settings by a content hash that is the hash of the chosen
  settings embedded in the entry, and the hash the test read's manifest names (acceptance
  scenario 11); the two recorded times are kept and not compared;
- where it chose only its cut (its freeze holds a cut and no chosen value), there is a
  second link, from the test scoring to the freeze: its last step names the freeze by
  content hash, and the freeze names nothing of the test read (every prediction it was
  chosen on is one a step wrote as a validation prediction). Such an entry's freeze is
  ordered against test scoring, not against the test read (scenario 11);
- every prediction file it holds and every score it carries was written by one of its steps,
  under the same content hash, and its last step is a truth-side step that wrote its scores
  (scenario 34: the chain runs from the first step to the scores).

An entry is wholly scored or wholly not run. A point that was left without a result is
recorded as *not run*: every score is `{"not_run": <reason>}`, no prediction file is held,
and its last step is the truth host's note. Such an entry needs no step that read the chosen
settings, since the test read may be what did not run. An entry that scores some objects
and says of others that they were not run is refused, and so is one with no score at all.

`freeze` follows the split: a test entry carries one and a validation entry none.
`test_read_started` follows the test read: an entry states it wherever one of its steps is
a test read (a method process that wrote a test prediction), at split `val` as at `test`,
and it is that step's start. A test entry whose test read left no result states the start
of the process that failed. An entry with no test read at split `val` states none.

Roles that link an entry to its steps' manifests: a step that reads the chosen settings names
them with role `chosen-settings`; a step that writes the prediction file of a scored object
names it `prediction:<object>`; the scoring step names each score `score:<object>`, by the
content hash of the canonical JSON of the scoring program's output document.

This format can change until the first entry of it lands.
"""

from __future__ import annotations

from pathlib import Path

from ... import canon, coords, manifest
from .. import schema
from ..entry import Entry, entry_hash
from ..schema import EntryRefused
from . import common

FORMAT = 1
SCHEMA_FILE = Path(__file__).with_name("schema-1.json")
SCHEMA_FILES = (SCHEMA_FILE, Path(manifest.__file__).with_name("manifest-1.json"))
SCHEMA = schema.load(SCHEMA_FILE)
SCHEMA["types"] = {
    **manifest.SCHEMA["types"],
    **SCHEMA["types"],
    "manifest": {"fields": manifest.SCHEMA["entry"]},
}
CHOSEN_SETTINGS_ROLE = "chosen-settings"
FREEZE_ROLE = "freeze"
PREDICTION_ROLE = "prediction:{object}"
TEST_ROLE = "prediction:"  # how a role of a test prediction begins
VALIDATION_ROLE = "validation:"  # how a role of a validation prediction begins
SCORE_ROLE = "score:{object}"


def _wrote(steps, role):
    return {(w["hash"], w["bytes"]) for step in steps for w in step["wrote"] if w["role"] == role}


def test_reads(document):
    """The steps of an entry that read test: a method process that wrote a test
    prediction. (The step that scores test writes the cut prediction, on the truth side.)"""
    return [
        step
        for step in document["steps"]
        if step["side"] == "method" and any(w["role"].startswith(TEST_ROLE) for w in step["wrote"])
    ]


def _check_split(document, what):
    """`freeze` follows the split, and `test_read_started` follows the test read."""
    is_test = document["coordinates"]["split"] == "test"
    if is_test and document["freeze"] is None:
        raise EntryRefused(f"{what}.freeze is missing: a test entry records it")
    if not is_test and document["freeze"] is not None:
        raise EntryRefused(f"{what}.freeze is given at split val, where no freeze was written")
    reads, started = test_reads(document), document["test_read_started"]
    if len(reads) > 1:
        names = ", ".join(step["step"] for step in reads)
        raise EntryRefused(
            f"{what}.steps: {len(reads)} steps read test ({names}); a point's test is read once"
        )
    if reads:
        if started != reads[0]["started"]:
            raise EntryRefused(
                f"{what}.test_read_started is {started if started is not None else 'missing'}: "
                f"the entry's test read ({reads[0]['step']}) started at {reads[0]['started']}, "
                "and an entry with a test read records that"
            )
    elif is_test and started is None:
        raise EntryRefused(f"{what}.test_read_started is missing: a test entry records it")
    elif not is_test and started is not None:
        raise EntryRefused(
            f"{what}.test_read_started is given, and no step of the entry is a test read"
        )


def _check_freeze(document, what):
    freeze = document["freeze"]
    if freeze is None:
        return
    settings = freeze["chosen_settings"]
    embedded = canon.hash_of(settings)
    if embedded != freeze["chosen_settings_hash"]:
        raise EntryRefused(
            f"{what}.freeze.chosen_settings_hash is {freeze['chosen_settings_hash']}, but the "
            f"chosen settings embedded in the entry hash to {embedded}"
        )
    for field in ("coordinates", "conditions_digest"):
        if settings[field] != document[field]:
            raise EntryRefused(f"{what}.freeze.chosen_settings.{field} is not the entry's own")
    plan_hash = document["plan"]["hash"]
    if settings["plan_hash"] != plan_hash or freeze["plan_hash"] != plan_hash:
        raise EntryRefused(f"{what}.freeze: plan_hash is not the hash of the entry's plan")
    named = [
        item["hash"]
        for step in document["steps"]
        for item in step["read"]
        if item["role"] == CHOSEN_SETTINGS_ROLE
    ]
    if not named and not _not_run(document):
        raise EntryRefused(
            f"{what}.steps: no step's manifest names the chosen settings it was given "
            f"(a read with role {CHOSEN_SETTINGS_ROLE!r}); the freeze is not linked to the test read"
        )
    for found in named:
        if found != freeze["chosen_settings_hash"]:
            raise EntryRefused(
                f"{what}.steps: a step read chosen settings {found}, but the freeze names "
                f"{freeze['chosen_settings_hash']}"
            )
    if freeze["cut"] is not None and not settings["chosen"]:
        _check_cut_only(document, what)


def _check_cut_only(document, what):
    """The second link of an entry that chose only its cut: from the test scoring to the
    freeze, and from the freeze to validation alone."""
    freeze, steps = document["freeze"], document["steps"]
    last, expected = steps[-1], canon.hash_of(freeze)
    named = [item["hash"] for item in last["read"] if item["role"] == FREEZE_ROLE]
    if named != [expected]:
        raise EntryRefused(
            f"{what}.steps: the last step ({last['step']}) names the freeze "
            f"{named or 'by no hash'}, and the entry's freeze hashes to {expected}; an entry "
            "that chose only its cut is scored from its freeze"
        )
    on_validation = {
        w["hash"] for step in steps for w in step["wrote"] if w["role"].startswith(VALIDATION_ROLE)
    }
    for found in freeze["chosen_on"]["predictions"]:
        if found not in on_validation:
            raise EntryRefused(
                f"{what}.freeze.chosen_on names the prediction {found}, which no step wrote "
                "as a validation prediction; a freeze names nothing of the test read"
            )


def _not_run(document):
    """Whether an entry records a point that was not run: it carries no score at all."""
    scores = document["scores"]
    return bool(scores) and all("not_run" in score for score in scores.values())


def _check_outputs(document, what):
    steps = document["steps"]
    for name in sorted(document["predictions"]):
        prediction = document["predictions"][name]
        if "hash" not in prediction:
            continue
        role = PREDICTION_ROLE.format(object=name)
        if (prediction["hash"], prediction["bytes"]) not in _wrote(steps, role):
            raise EntryRefused(
                f"{what}.predictions.{name}: no step wrote a file with role {role!r}, hash "
                f"{prediction['hash']} and that size"
            )
    last = steps[-1]
    if last["side"] != "truth":
        raise EntryRefused(f"{what}.steps: the last step ({last['step']}) is not a scoring step")
    scored = {name for name, score in document["scores"].items() if "not_run" not in score}
    unscored = sorted(set(document["scores"]) - scored)
    if scored and unscored:
        raise EntryRefused(
            f"{what}.scores.{unscored[0]} says that it was not run, and "
            f"{what}.scores.{min(scored)} is scored: an entry is wholly scored or wholly not run"
        )
    if _not_run(document):
        held = sorted(name for name, p in document["predictions"].items() if "hash" in p)
        if held:
            raise EntryRefused(
                f"{what}.predictions.{held[0]} is held, and every score says the point was not run"
            )
        return
    if not scored:
        raise EntryRefused(f"{what}.scores holds no score")
    for name in sorted(scored):
        role = SCORE_ROLE.format(object=name)
        found = canon.hash_of(document["scores"][name])
        if found not in {h for h, _ in _wrote([last], role)}:
            raise EntryRefused(
                f"{what}.scores.{name}: the last step ({last['step']}) wrote no file with role "
                f"{role!r} and this score's hash {found}"
            )


def check(document, what):
    schema.check(document, SCHEMA, what)
    common.check_address(document, what)
    _check_split(document, what)
    manifest.check_steps(document["steps"], f"{what}.steps")
    _check_freeze(document, what)
    _check_outputs(document, what)
    return document


def read(document, what):
    check(document, what)
    freeze = document["freeze"]
    if freeze is not None:
        freeze = {
            "chosen": freeze["chosen_settings"]["chosen"],
            **{key: value for key, value in freeze.items() if key != "chosen_settings"},
        }
    steps = [
        {
            "step": step["step"],
            "side": step["side"],
            "place": step["host"]["place"],
            "started": step["started"],
            "finished": step["finished"],
            "manifest": step,
        }
        for step in document["steps"]
    ]
    predictions = {
        name: {"held": True, **value} if "hash" in value else dict(value)
        for name, value in document["predictions"].items()
    }
    return Entry(
        format=FORMAT,
        hash=entry_hash(document),
        coordinates=coords.Coordinates.of(document["coordinates"]),
        conditions=document["conditions"],
        conditions_digest=document["conditions_digest"],
        versions=document["versions"],
        plan=document["plan"],
        freeze=freeze,
        test_read_started=document["test_read_started"],
        budget=document["budget"],
        compute=document["compute"],
        steps=steps,
        predictions=predictions,
        scores=document["scores"],
        supersedes=document["supersedes"],
        extra={"stamp": coords.stamp_of(document["steps"][-1]["finished"])},
    )
