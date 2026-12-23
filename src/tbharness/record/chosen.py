"""What a freeze names of its choice, kept with the result; and the plan an entry names.

A freeze of a result this harness ran names what its choice was made on, each by content
hash: the sweep table, the validation predictions and their score documents. The sweep
table and the score documents are kept in the record, under

    record/_chosen_on/<sha256>.json

which is append-only like `record/_env/`. The validation predictions are not kept (owner's
ruling, 2026-12-22), so they have no receipt and format 1 is as it was.

Landing reads the plan an entry names (`plan_of`), a file of `plans/` that is not edited
once a landed entry names it, and takes two things from it. One is whether a re-run at the
entry's point is declared (`rerun_declared`): nobody states that to landing. The other is
the rule of the choice, which it applies again to the sweep table the freeze names (`kept`)
and which must pick what the freeze states. An imported entry names no plan: none is read,
and it cannot be a re-run.

`kept` asks, of an entry whose freeze names a sweep table:

- the table and every score document it names are there, each with the content hash it is
  named by and written in canonical JSON;
- the table's rows name exactly the validation predictions and the score documents the
  freeze lists;
- a row's value is the plan's metric read from the score document the row names;
- the rows are the plan's candidates, each at each value of its cut, once;
- the row the plan's rule picks holds the chosen settings and the cut the freeze states.

A value a plan lists is compared with the written form the table holds, so no adapter
declaration is needed and an entry stays checkable after its adapter has moved on: the one
conversion a written form makes is a whole number given for a float (`canon.coerce`).

`tbh record check` asks the same of every landed entry, reading the kept documents from
the record instead of the staging store.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

from .. import canon, coords, scenarios
from .. import plan as plans
from .. import select as selection
from ..errors import Refusal
from . import chains
from .chains import LandingRefused

FOLDER = coords.RECORD / "_chosen_on"
ROW_FIELDS = ("cut", "prediction", "score", "settings", "validation", "value")
TABLE_FIELDS = ("metric", "object", "point", "rows")


def path_of(content_hash):
    """Where a kept document sits, relative to the checkout."""
    return FOLDER / f"{content_hash.removeprefix(canon.PREFIX)}.json"


def from_staging(staging):
    """A way to fetch a document by content hash from a staging store: its bytes, or None."""

    def fetch(content_hash):
        held = staging.fetch(content_hash)
        return None if held is None else Path(held).read_bytes()

    return fetch


def from_record(root):
    """A way to fetch a document by content hash from the record of a checkout."""

    def fetch(content_hash):
        held = Path(root) / path_of(content_hash)
        return held.read_bytes() if held.is_file() and not held.is_symlink() else None

    return fetch


def _same(listed, written):
    """Whether a value a plan lists is the value a kept document holds in its written form."""
    if isinstance(written, list):
        return (
            isinstance(listed, list)
            and len(listed) == len(written)
            and all(_same(one, other) for one, other in zip(listed, written, strict=True))
        )
    if isinstance(written, float) and isinstance(listed, int | float):
        if isinstance(listed, bool):
            return False
        try:
            listed = canon.coerce(listed, "float", "a listed value")
        except Refusal:
            return False
    return canon.canonical(listed) == canon.canonical(written)


def _is_for(plan, plan_entry, document):
    """Whether an entry of a plan is the one a result was run under: the same roster entry
    and adapter version, a corpus and a grain the plan names, and the same fixed settings."""
    where, stated = document["coordinates"], document["conditions"]
    fixed, settings = plan_entry.fixed, stated["settings"]
    return (
        (where["scenario"], where["benchmark"]) == (plan.scenario, plan.benchmark)
        and where["rung"] in plan.rungs
        and where["variant"] in plan.variants
        and where["entry"] == plan_entry.entry
        and where["seed"] in plan_entry.seeds
        and stated["grain"] in plan_entry.grains
        and canon.canonical(stated["data"]) == canon.canonical(plan_entry.data)
        and document["versions"]["adapter_version"] == plan_entry.adapter_version
        and sorted(fixed) == sorted(settings)
        and all(_same(fixed[name], settings[name]) for name in fixed)
    )


def plan_of(root, document, what):
    """The plan a result of this harness names, read from the checkout at `root`: `(the
    plan, its entry for this result)`. Refused, naming the plan: it is not in `plans/`; it
    is not the file the entry names by content hash (a plan that a landed entry names is
    kept unedited); or it holds no entry, or more than one, that this result was run
    under."""
    named = document["plan"]
    try:
        plan = plans.load(root, Path(root) / named["path"])
    except plans.PlanRefused as fault:
        raise LandingRefused(
            f"{what} names the plan {named['path']}, which this checkout does not hold: {fault}"
        ) from None
    if plan.hash != named["hash"]:
        raise LandingRefused(
            f"{what} names the plan {named['path']} by {named['hash']}, and the file in this "
            f"checkout hashes to {plan.hash}; a plan that an entry names is kept unedited"
        )
    found = [entry for entry in plan.entries if _is_for(plan, entry, document)]
    if len(found) != 1:
        raise LandingRefused(
            f"{what}: the plan {plan.path} holds {len(found)} entries that this result was "
            "run under (its roster entry and adapter version, its corpus, its grain and its "
            "fixed settings); it is the result of one"
        )
    return plan, found[0]


def rerun_declared(root, plan_entry, coordinates, digest):
    """Whether a plan's entry declares the re-run of what has landed at a point. A re-run
    is declared of a point's *state*, its current `test` entry where there is one and its
    current `val` entry otherwise, so the state is read here as the plan reads it. Nothing
    else of the other split folder is asked: occupancy and supersession stay within the
    entry's own (owner's ruling, 2026-12-23)."""
    here = coordinates.as_document()
    for split in ("test", "val"):
        state = chains.current(root, coords.Coordinates(**{**here, "split": split}), digest)
        if state is not None:
            return plans.declares(plan_entry, state)
    return False


def _document(fetch, content_hash, name, what):
    """A kept document, by the hash it is named by: `(its bytes, parsed)`."""
    data = fetch(content_hash)
    if data is None:
        raise LandingRefused(f"{what}: {name} {content_hash} is not there")
    if canon.content_hash(data) != content_hash:
        raise LandingRefused(f"{what}: {name} {content_hash} is not the content it is named by")
    try:
        parsed = json.loads(data.decode("utf-8"))
        written = canon.canonical(parsed)
    except (ValueError, Refusal):
        written = None
    if written != data:
        raise LandingRefused(f"{what}: {name} {content_hash} is not written in canonical JSON")
    return data, parsed


def _table(parsed, what):
    """A sweep table's rows, refused unless it has the fields of one."""
    if not isinstance(parsed, dict) or sorted(parsed) != sorted(TABLE_FIELDS):
        raise LandingRefused(f"{what}: the sweep table does not hold exactly {TABLE_FIELDS}")
    rows = parsed["rows"]
    if not isinstance(rows, list) or not rows:
        raise LandingRefused(f"{what}: the sweep table holds no row")
    for row in rows:
        if not isinstance(row, dict) or sorted(row) != sorted(ROW_FIELDS):
            raise LandingRefused(
                f"{what}: a row of the sweep table does not hold exactly {ROW_FIELDS}"
            )
        if not isinstance(row["settings"], dict):
            raise LandingRefused(f"{what}: a row of the sweep table holds no settings")
    return rows


def _as_written(listed, rows, value_of, name, what):
    """The values a plan lists for one thing it chooses among, each in the written form the
    table's rows hold, in the plan's order. Refused where a listed value is in no row."""
    found = []
    for value in listed:
        written = [value_of(row) for row in rows if _same(value, value_of(row))]
        if not written:
            raise LandingRefused(
                f"{what}: the plan lists {value!r} for {name!r}, and no row of the sweep table "
                "holds it"
            )
        found.append(written[0])
    return found


def kept(document, plan_entry, fetch, what):
    """The documents an entry's freeze names of its choice, each checked: `{content hash:
    bytes}`, the sweep table and every validation score document. Empty where the freeze
    names no sweep table: nothing was chosen, or the entry has no freeze. `fetch` gives a
    document's bytes by its content hash, or None. Refused, naming the fault, as the
    module's description lists."""
    freeze = document["freeze"]
    if freeze is None or freeze["chosen_on"]["sweep_table"] is None:
        return {}
    chosen_on, select = freeze["chosen_on"], plan_entry.select
    if select is None:
        raise LandingRefused(
            f"{what}: the freeze names a sweep table, and the plan's entry states no rule "
            "that picks a winner (select)"
        )
    table_bytes, parsed = _document(fetch, chosen_on["sweep_table"], "the sweep table", what)
    rows = _table(parsed, what)
    documents = {chosen_on["sweep_table"]: table_bytes}

    for field, listed in (("validation", "predictions"), ("score", "scores")):
        named = sorted({row[field] for row in rows})
        if named != sorted(chosen_on[listed]):
            raise LandingRefused(
                f"{what}: the sweep table's rows name the {listed} {named}, and the freeze "
                f"lists {sorted(chosen_on[listed])}"
            )
    if (parsed["object"], parsed["metric"]) != (select["object"], select["metric"]):
        raise LandingRefused(
            f"{what}: the sweep table is of {parsed['metric']} on {parsed['object']}, and the "
            f"plan selects by {select['metric']} on {select['object']}"
        )
    scenario = scenarios.of(document["coordinates"]["scenario"])
    scores = {}
    for content_hash in chosen_on["scores"]:
        data, score = _document(fetch, content_hash, "the validation score document", what)
        documents[content_hash], scores[content_hash] = data, score
    for row in rows:
        try:
            value = scenario.metric(scores[row["score"]]["output"], select["metric"])
        except (Refusal, KeyError, TypeError) as fault:
            raise LandingRefused(
                f"{what}: the validation score document {row['score']} holds no "
                f"{select['metric']}: {fault}"
            ) from None
        if canon.canonical(value) != canon.canonical(row["value"]):
            raise LandingRefused(
                f"{what}: a row of the sweep table states {row['value']!r}, and the score "
                f"document it names ({row['score']}) holds {value!r}"
            )

    # the rows are the plan's candidates, each at each value of its cut, once
    names = sorted(plan_entry.sweep)
    if any(sorted(row["settings"]) != names for row in rows):
        raise LandingRefused(
            f"{what}: a row of the sweep table does not hold exactly the settings the plan "
            f"sweeps ({names})"
        )
    listed = {
        name: _as_written(
            plan_entry.sweep[name], rows, lambda row, name=name: row["settings"][name], name, what
        )
        for name in names
    }
    cut = plan_entry.cut
    cuts = [None]
    if cut is not None:
        cuts = _as_written(cut["values"], rows, lambda row: row["cut"], selection.CUT, what)
    expected = sorted(
        canon.canonical({"settings": dict(zip(names, values, strict=True)), "cut": value})
        for values in itertools.product(*(listed[name] for name in names))
        for value in cuts
    )
    found = sorted(
        canon.canonical({"settings": row["settings"], "cut": row["cut"]}) for row in rows
    )
    if found != expected:
        raise LandingRefused(
            f"{what}: the sweep table holds {len(found)} rows, which are not the plan's "
            f"{len(expected)} candidates, each at each value of its cut, once"
        )

    # the plan's rule, applied again
    if cut is not None:
        listed[selection.CUT] = cuts
    try:
        best = selection.choose(select["rule"], rows, select["ties"], listed)
    except Refusal as fault:
        raise LandingRefused(f"{what}: the plan's rule cannot be applied: {fault}") from None
    stated = freeze["chosen_settings"]["chosen"]
    if canon.canonical(best["settings"]) != canon.canonical(stated):
        raise LandingRefused(
            f"{what}: the plan's rule picks the settings {best['settings']} from the sweep "
            f"table, and the freeze states {stated}"
        )
    frozen = freeze["cut"]
    picked = None if cut is None else {"rule": cut["rule"], "value": best["cut"]}
    if canon.canonical(picked) != canon.canonical(frozen):
        raise LandingRefused(
            f"{what}: the plan's rule picks the cut {picked} from the sweep table, and the "
            f"freeze states {frozen}"
        )
    return documents


def keep(root, documents):
    """Write checked documents into the record, each under its content hash. A document
    that is there already is left as it is; one that is there with other bytes is refused:
    the folder is append-only."""
    for content_hash, data in sorted(documents.items()):
        path = Path(root) / path_of(content_hash)
        if path.exists():
            if path.read_bytes() != data:
                raise LandingRefused(
                    f"{path.relative_to(root)} does not hold the content it is named by"
                )
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "xb") as handle:
            handle.write(data)
