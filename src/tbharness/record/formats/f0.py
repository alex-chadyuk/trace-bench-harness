"""Entry format 0: a result imported from the earlier harness.

Format 0 is what the import writes (`schema-0.json`). It has no step manifests and no hash
links: its steps carry the times, commits and replica names the earlier harness recorded, and
its hashes are the ones that harness recorded, under that harness's names. Format 0 is a
different thing from adapter version 0, which every imported entry also carries.

An imported step for which no replica was recorded says so (`no replica named`) and is not
refused. With no content link between freeze and test read, the order is checked on the two
times the earlier harness recorded: the freeze's must be the earlier (acceptance scenario 11).

One kind of imported freeze is ordered against scoring instead (owner's ruling, 2026-12-09).
Where the method's run was given no cut and the earlier score step applied one, the cut
says so (`applied_by: score`), and the freeze must be earlier than the start of that score
step: the earlier harness chose such a cut on another corpus and froze it after the
method had run on the test corpus and before any test corpus was scored with it. The entry
then has exactly one step named `score`.

An imported result for which the earlier harness froze nothing states `freeze: null` (owner's
ruling, 2026-12-05): a method that chose nothing on validation, run at values its code fixed.
The start of its test read is recorded as for any test read. This is format 0's alone: a
result this harness runs always carries a freeze.

The earlier harness gave a cell's validation read another value of some settings than its
test read (a smaller sample, from the second rung up). An entry's conditions hold the test
read's values; its freeze holds, as `validation_settings`, each setting whose value at the
validation read was another one, with that value. It is empty where the two reads agree.

Read back, every field that format 1 carries and this format does not is `NOT_RECORDED`.

This format is a draft until the first imported entry lands; from then on it does not change.
"""

from __future__ import annotations

from pathlib import Path

from ... import coords, manifest
from .. import schema
from ..entry import NOT_RECORDED, Entry, entry_hash
from ..schema import EntryRefused
from . import common

FORMAT = 0
SCHEMA_FILE = Path(__file__).with_name("schema-0.json")
SCHEMA_FILES = (SCHEMA_FILE,)
SCHEMA = schema.load(SCHEMA_FILE)
CUT_AT_SCORING = "score"  # the step that applied a cut the method's run was not given


def check(document, what):
    schema.check(document, SCHEMA, what)
    common.check_address(document, what)
    is_test = document["coordinates"]["split"] == "test"
    if is_test and document["test_read_started"] is None:
        raise EntryRefused(f"{what}.test_read_started is missing: a test read records it")
    for field in ("freeze", "test_read_started"):
        if not is_test and document[field] is not None:
            raise EntryRefused(f"{what}.{field} is given for a validation read")
    for index, step in enumerate(document["steps"]):
        if not manifest.is_place(step["place"], imported=True):
            raise EntryRefused(
                f"{what}.steps[{index}] ({step['step']}): states neither the replica that ran it "
                f"(replica:<name>), nor that it ran off the cloud ({manifest.OFF_CLOUD!r}), nor "
                f"that the earlier harness named none ({manifest.NO_REPLICA_NAMED!r})"
            )
    freeze = document["freeze"]
    if freeze is not None:
        before, named = freeze_precedes(document, what)
        if not freeze["time"] < before:
            raise EntryRefused(
                f"{what}.freeze.time ({freeze['time']}) is not earlier than the start of "
                f"{named} ({before})"
            )
    return document


def freeze_precedes(document, what):
    """What an imported entry's freeze must be earlier than: `(a time, what starts then)`.
    The start of the test read; or, for a cut the score step applied, the start of that
    score step, of which the entry must have exactly one (owner's ruling, 2026-12-09)."""
    cut = document["freeze"]["cut"]
    if cut is None or cut.get("applied_by") != CUT_AT_SCORING:
        return document["test_read_started"], "the test read"
    starts = [step["started"] for step in document["steps"] if step["step"] == CUT_AT_SCORING]
    if len(starts) != 1:
        raise EntryRefused(
            f"{what}.freeze.cut was applied by the score step, and the entry has {len(starts)} "
            f"steps named {CUT_AT_SCORING!r}"
        )
    return starts[0], "the score step that applied its cut"


def read(document, what):
    check(document, what)
    versions = document["versions"]
    freeze = document["freeze"]
    if freeze is not None:
        freeze = {
            "chosen": freeze["chosen"],
            "chosen_settings_hash": NOT_RECORDED,
            "cut": freeze["cut"],
            "chosen_on": NOT_RECORDED,
            "harness_commit": NOT_RECORDED,
            "scorer_commit": NOT_RECORDED,
            "plan_hash": NOT_RECORDED,
            "time": freeze["time"],
        }
    steps = [
        {
            "step": step["step"],
            "side": NOT_RECORDED,
            "place": step["place"],
            "started": step["started"],
            "finished": step["finished"],
            "manifest": NOT_RECORDED,
        }
        for step in document["steps"]
    ]
    predictions = {
        name: {"held": True, **value} if "hash" in value else dict(value)
        for name, value in document["predictions"].items()
    }
    scores = {
        name: {
            "program": NOT_RECORDED,
            "benchmark": NOT_RECORDED,
            "environment": NOT_RECORDED,
            "call": NOT_RECORDED,
            "output": score["output"],
        }
        for name, score in document["scores"].items()
    }
    recorded_revision = versions["dataset_revision"]
    return Entry(
        format=FORMAT,
        hash=entry_hash(document),
        coordinates=coords.Coordinates.of(document["coordinates"]),
        conditions=document["conditions"],
        conditions_digest=document["conditions_digest"],
        versions={
            "harness_commit": NOT_RECORDED,
            "adapter_version": versions["adapter_version"],
            "algorithm": NOT_RECORDED,
            "benchmark_version": versions["benchmark_version"],
            "scorer_commit": NOT_RECORDED,
            "dataset_revision": NOT_RECORDED if recorded_revision is None else recorded_revision,
            "corpus_manifest_hash": NOT_RECORDED,
        },
        plan=NOT_RECORDED,
        freeze=freeze,
        test_read_started=document["test_read_started"],
        budget=document["budget"],
        compute=document["compute"],
        steps=steps,
        predictions=predictions,
        scores=scores,
        supersedes=document["supersedes"],
        extra={
            "stamp": coords.IMPORT_STAMP,
            "imported_from": document["imported_from"],
            "earlier_harness": versions["harness"],
            "freeze_source": None
            if document["freeze"] is None
            else {
                key: document["freeze"][key] for key in ("path", "commit", "validation_settings")
            },
            "step_records": document["steps"],
            "score_sources": {name: s["source"] for name, s in document["scores"].items()},
            "unscored": document["unscored"],
        },
    )
