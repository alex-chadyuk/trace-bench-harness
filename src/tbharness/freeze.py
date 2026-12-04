"""The freeze: what was chosen on validation, recorded before test is read.

It has two parts (PRD Non-Negotiable 8).

- **The chosen settings** are the values picked from the plan's lists, with what they were
  picked for: the coordinates, the conditions digest, the plan's hash, the adapter and its
  version. They are the only part given to the method process that reads test, they have a
  content hash of their own, and that hash is the link: the freeze names it, the test read
  fetches the file by it, and the test read's manifest names it again.
- **The freeze** names the chosen settings by that hash and adds what no method process is
  ever given: the cut, what the choice was made on (by content hash), the code versions, and
  the time. It is written on the host that scored validation and is never placed where a
  method host fetches.

Where nothing is chosen the chosen settings are empty and the freeze has no cut; it is then
written by the run that reads test, since no truth is needed for it.

A plan may require its freezes to be committed before test is read. `require_committed` is
that check: the freeze is in a commit that the checkout holds and that has been pushed.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import canon, coords
from .errors import Refusal

FOLDER = coords.RECORD / "_freezes"


class FreezeRefused(Refusal):
    """Chosen settings are not what the plan allows, or a freeze is not where it must be."""


def chosen_settings(coordinates, digest, plan_hash, adapter, chosen):
    """The chosen settings of one point, as the document that crosses to the method host.
    `coordinates` are the test read's, as a document; `adapter` is `{"name", "version"}`;
    `chosen` maps each swept setting to the value picked from the plan's list."""
    return {
        "coordinates": dict(coordinates),
        "conditions_digest": digest,
        "plan_hash": plan_hash,
        "adapter": {"name": adapter["name"], "version": adapter["version"]},
        "chosen": {name: chosen[name] for name in sorted(chosen)},
    }


def check_chosen(document, expected, listed):
    """Refuse chosen settings that are not for this point, or that hold a value the plan did
    not list. `expected` is the document with nothing chosen; `listed` maps each swept
    setting to the plan's values for it. Returns the chosen values."""
    if not isinstance(document, dict) or sorted(document) != sorted(expected):
        raise FreezeRefused("the chosen settings do not hold exactly the fields of their format")
    for field in expected:
        if field != "chosen" and canon.canonical(document[field]) != canon.canonical(
            expected[field]
        ):
            raise FreezeRefused(
                f"the chosen settings are for another {field.replace('_', ' ')} than this test read's"
            )
    chosen = document["chosen"]
    if not isinstance(chosen, dict):
        raise FreezeRefused("the chosen settings' values are not an object")
    for name in sorted(set(chosen) | set(listed)):
        if name not in listed:
            raise FreezeRefused(f"chosen setting {name!r} is not one the plan sweeps")
        if name not in chosen:
            raise FreezeRefused(f"the plan sweeps {name!r} and the chosen settings hold no value")
        written = {canon.canonical(value) for value in listed[name]}
        if canon.canonical(chosen[name]) not in written:
            raise FreezeRefused(
                f"the chosen value of {name!r} is {chosen[name]!r}, which the plan did not list "
                f"({listed[name]})"
            )
    return dict(chosen)


def freeze(chosen, cut, chosen_on, harness_commit, scorer_commit, plan_hash, time):
    """The freeze document, as an entry carries it. `cut` is None or `{"rule", "value"}`;
    `chosen_on` names the sweep table, the validation predictions and their score outputs
    by content hash."""
    return {
        "chosen_settings": chosen,
        "chosen_settings_hash": canon.hash_of(chosen),
        "cut": cut,
        "chosen_on": chosen_on,
        "harness_commit": harness_commit,
        "scorer_commit": scorer_commit,
        "plan_hash": plan_hash,
        "time": time,
    }


def nothing_chosen_on():
    return {"sweep_table": None, "predictions": [], "scores": []}


def committed_path(document):
    """Where a freeze is kept when a plan requires it committed, relative to the checkout."""
    settings = document["chosen_settings"]
    coordinates = coords.Coordinates.of(settings["coordinates"])
    name = document["chosen_settings_hash"].removeprefix(canon.PREFIX)[:16]
    return (
        FOLDER
        / coordinates.scenario
        / coordinates.benchmark
        / coordinates.rung
        / coordinates.variant
        / coords.entry_slug(coordinates.entry)
        / coords.check_digest(settings["conditions_digest"])
        / f"seed={coordinates.seed}"
        / f"{name}.json"
    )


def _git(root, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=root, check=False, capture_output=True, text=True
    )


def require_committed(root, chosen):
    """Refuse a test read whose plan requires a committed freeze, unless the checkout at
    `root` holds the freeze that names these chosen settings in a commit that has been
    pushed (acceptance scenario 11). Returns the freeze's path."""
    document = {"chosen_settings": chosen, "chosen_settings_hash": canon.hash_of(chosen)}
    path = committed_path(document)
    where = Path(root) / path
    if not where.is_file():
        raise FreezeRefused(
            f"the plan requires a committed freeze, and this checkout holds none at {path}"
        )
    kept = json.loads(where.read_text(encoding="utf-8"))
    if (
        kept.get("chosen_settings_hash") != document["chosen_settings_hash"]
        or canon.hash_of(kept.get("chosen_settings")) != document["chosen_settings_hash"]
    ):
        raise FreezeRefused(f"{path} does not name the chosen settings this test read was given")
    in_head = _git(root, "cat-file", "-e", f"HEAD:{path.as_posix()}")
    unchanged = _git(root, "diff", "--quiet", "HEAD", "--", path.as_posix())
    if in_head.returncode != 0 or unchanged.returncode != 0:
        raise FreezeRefused(
            f"the plan requires a committed freeze, and {path} is not committed as it stands"
        )
    pushed = _git(root, "branch", "--remotes", "--contains", "HEAD")
    if pushed.returncode != 0 or not pushed.stdout.strip():
        raise FreezeRefused(
            f"the plan requires a committed freeze, and the commit that holds {path} is on no "
            "pushed branch"
        )
    return path
