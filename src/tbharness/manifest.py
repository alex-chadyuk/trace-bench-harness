"""Step manifests, and the chain they form.

Every step of a result leaves a manifest: what it read and what it wrote, each by content
hash, with the exact command, the program it ran, and what its host was marked with when it
started. A later step names what it read from an earlier one by the same hash, so the steps of
one result form a chain, from training through the freeze and the test read to the scores
(PRD, Behavior, "Every step leaves a manifest"; acceptance scenario 34).

A step is a method process, whose program is `<adapter>:<roster entry>` and which states its
isolation; or a step of the harness's own (`tbharness:<step>`), which states none. A step on
the truth side is always the harness's own. A method host has some too: where nothing is
chosen on validation it writes the freeze itself.

A manifest's fields are listed in `manifest-1.json`. `check_steps` is the chain check, and
the host rules that can be told from manifests alone:

- every step says where it ran: on a named replica, or off the cloud (scenario 33);
- no method step ran on a host marked as holding truth for its corpus, and no truth-reading
  step on a host marked as having run a method for it (Non-Negotiable 5);
- no method step and truth-reading step of one corpus name the same host (plan reading R16).
"""

from __future__ import annotations

import re
from pathlib import Path

from . import canon
from .record import schema

FORMAT = 1
SCHEMA = schema.load(Path(__file__).with_name("manifest-1.json"))
OFF_CLOUD = "off cloud"
NO_REPLICA_NAMED = "no replica named"  # an imported step only (entry format 0)
# What the program of a step is called when the step is the harness's own and no method
# process: scoring, the freeze, a note that a point was not run.
HARNESS = "tbharness:"
_REPLICA = re.compile(r"replica:[A-Za-z0-9][A-Za-z0-9._-]*")

ManifestRefused = schema.EntryRefused


def check(manifest, what):
    """Refuse a manifest that is missing a field, naming it."""
    schema.check(manifest, SCHEMA, what)
    own = manifest["program"]["name"].startswith(HARNESS)
    if manifest["side"] == "truth" and not own:
        raise ManifestRefused(
            f"{what}.program is {manifest['program']['name']!r}: a step on the truth side is "
            f"the harness's own ({HARNESS}<step>), never a method"
        )
    if not own and manifest["isolation"] is None:
        raise ManifestRefused(f"{what}.isolation is missing: a method step states its isolation")
    if own and manifest["isolation"] is not None:
        raise ManifestRefused(f"{what}.isolation is given for a step that ran no method")
    return manifest


def manifest_hash(manifest):
    """A manifest is named by the content hash of its canonical JSON."""
    return canon.hash_of(manifest)


def is_place(text, imported):
    """Whether `text` says where a step ran. An imported step may say that no replica was
    named; a step this harness ran may not."""
    if not isinstance(text, str):
        return False
    if text == OFF_CLOUD or _REPLICA.fullmatch(text):
        return True
    return imported and text == NO_REPLICA_NAMED


def _name(step, index):
    return f"step {index} ({step['step']})"


def check_steps(steps, what):
    """The chain check over the steps of one result, in the order they ran.

    Returns `{step name: manifest}`. Refuses, naming the step and the fault, unless: every
    manifest is complete; step names are distinct; every item a step read from another step is
    among what that earlier step wrote, with the same hash and size; every step but the last
    wrote something a later step read, so that the chain runs unbroken to the last step; and
    the host rules above hold."""
    if not steps:
        raise ManifestRefused(f"{what}: a result this harness ran has at least one step")
    by_name, consumed = {}, set()
    for index, step in enumerate(steps):
        check(step, f"{what}[{index}]")
        label = f"{what}: {_name(step, index)}"
        if step["step"] in by_name:
            raise ManifestRefused(f"{label}: a second step of that name")
        if not is_place(step["host"]["place"], imported=False):
            raise ManifestRefused(
                f"{label}: states neither the replica that ran it (replica:<name>) nor that it "
                f"ran off the cloud ({OFF_CLOUD!r})"
            )
        if step["side"] == "method" and step["host"]["holds_truth"]:
            raise ManifestRefused(
                f"{label}: a method step on a host marked as holding truth for {step['corpus']}"
            )
        if step["side"] == "truth" and step["host"]["ran_method"]:
            raise ManifestRefused(
                f"{label}: a truth-reading step on a host marked as having run a method for "
                f"{step['corpus']}"
            )
        for item in step["read"]:
            source = item["from_step"]
            if source is None:
                continue
            if source not in by_name:
                raise ManifestRefused(
                    f"{label}: read {item['role']} from step {source!r}, which is not an earlier "
                    "step of this result"
                )
            wrote = {(w["hash"], w["bytes"]) for w in by_name[source]["wrote"]}
            if (item["hash"], item["bytes"]) not in wrote:
                raise ManifestRefused(
                    f"{label}: read {item['role']} as {item['hash']} from step {source!r}, which "
                    "wrote no file with that hash and size"
                )
            consumed.add(source)
        by_name[step["step"]] = step
    last = steps[-1]["step"]
    for index, step in enumerate(steps[:-1]):
        if step["step"] not in consumed:
            raise ManifestRefused(
                f"{what}: {_name(step, index)}: no later step read anything it wrote, so the "
                f"chain does not run from it to {last!r}"
            )
    for corpus in sorted({step["corpus"] for step in steps}):
        sides = {"method": {}, "truth": {}}
        for index, step in enumerate(steps):
            if step["corpus"] == corpus:
                sides[step["side"]].setdefault(step["host"]["id"], _name(step, index))
        shared = sorted(set(sides["method"]) & set(sides["truth"]))
        if shared:
            raise ManifestRefused(
                f"{what}: {sides['method'][shared[0]]} ran a method and "
                f"{sides['truth'][shared[0]]} read truth for {corpus} on one host"
            )
    return by_name
