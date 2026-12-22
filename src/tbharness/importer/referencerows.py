"""The reference rows of an import, and the reference records the import writes of them.

A reference row is a number the earlier harness's scorer computed with no prediction. A
landed score file of root cause holds copies of them beside its own numbers: the `random`
block of a case-level file, the `floor_topology` block of a service-graph file, and in a
per-trace file the rows of the call-tree floor and the two expectations, with the
*broadcast* rows, which the scorer computed from another roster entry's case-level ranking.
The import records each once per corpus and scenario (`record/reference.py`), from the
score files its entries carry.

`imports/<import>/reference-rows.toml` names the rows. Nothing that the table does not name
reaches a record, and a row of a carried per-trace score that is neither its arm's own, nor
a broadcast row, nor named there, is a fault of the check `reference rows`.

**What the check counts** (`build`):

- a row of a per-trace score file that is none of: a reading of the file's arm, a broadcast
  row, or a reference row the table names (a row the import took out by name is not in a
  carried score at all);
- a reference row the table names that a score file of its scenario does not hold. A
  per-trace file that holds no row but its arm's own is one scored for the arm alone, and
  is not asked for them;
- a row that does not state what the table says of it (its mode);
- two copies of a row on one corpus at one context length that differ at all;
- two copies of a row on one corpus at two context lengths that differ in a field the table
  does not list as following the window;
- a broadcast row whose ranking is not the case-level prediction of the roster entry it
  names, on that corpus.

The dry run adds: a record its own reader refuses, and a second writing that does not
reproduce a record byte for byte.

A score file that is no entry's is read in one case, which the owner approved with the
form: the `floor_topology` block of a validation scoring of the service graph, so that the
corpus a cut was chosen on has a reference record too. Its copy names the score file the
import lists as not imported.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from .. import canon
from ..record import reference
from . import entries as writing
from . import rootcause, targets
from .source import IMPORTS, ImportRefused

FILE = "reference-rows.toml"
CHECK = "reference rows"
ROW, BLOCK = "row", "block"
NO_READING = "none"
ROW_FIELDS = ("scenario", "name", "landed_as", "held_as", "mode", "reading", "follows_the_window")
BROADCAST_FIELDS = ("scenario", "prefix", "mode", "ranking", "follows_the_window")
_NAME = re.compile(r"[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9.-]*)*")
_LANDED = re.compile(r"[a-z0-9_][a-z0-9_.-]*(/[a-z0-9][a-z0-9.-]*)*")
# What a per-trace row states of how it was computed, beside its mode: the whole selection
# it was computed on but for the context length, which is the key it is held under.
SELECTION = ("select", "cap", "max_len")
BOOTSTRAP = ("b", "seed", "level")
OBJECT_OF = {targets.SCENARIOS[axis]: targets.OBJECTS[axis] for axis in targets.SCENARIOS}
VALIDATION_SCENARIO = targets.SCENARIOS["graph"]  # whose validation scorings are read


def load(root, name):
    """The table of reference rows of the import called `name`, as `{"rows": [...],
    "broadcast": [...]}`. Refused if it does not exist, if a row or a broadcast holds a
    field that is not one or lacks one, if a name or a landed name is given twice in a
    scenario, or if a scenario has two kinds of broadcast row."""
    where = Path(root) / IMPORTS / name / FILE
    if not where.is_file():
        raise ImportRefused(f"{where} does not exist")
    with open(where, "rb") as handle:
        table = tomllib.load(handle)
    table.setdefault("rows", [])
    table.setdefault("broadcast", [])
    if set(table) != {"rows", "broadcast"} or not all(isinstance(v, list) for v in table.values()):
        raise ImportRefused(f"{where} holds two lists, 'rows' and 'broadcast'")
    seen, landed, prefixes = set(), set(), set()

    def fields(found, expected, what):
        if not isinstance(found, dict) or set(found) != set(expected):
            raise ImportRefused(f"{what} does not hold exactly the fields {expected}")
        if found["scenario"] not in OBJECT_OF:
            raise ImportRefused(f"{what}: {found['scenario']!r} is no root-cause scenario")
        follows = found["follows_the_window"]
        if not isinstance(follows, list) or not all(isinstance(f, str) and f for f in follows):
            raise ImportRefused(f"{what}: follows_the_window is a list of field names")
        if len(set(follows)) != len(follows):
            raise ImportRefused(f"{what}: follows_the_window names a field twice")
        if not isinstance(found["mode"], str) or not found["mode"]:
            raise ImportRefused(f"{what}: its mode is missing")

    for number, row in enumerate(table["rows"]):
        what = f"{where}: row {number + 1}"
        fields(row, ROW_FIELDS, what)
        if not isinstance(row["name"], str) or not _NAME.fullmatch(row["name"]):
            raise ImportRefused(f"{what}: {row['name']!r} is not a reference row's name")
        what = f"{where}: {row['name']}"
        if not isinstance(row["landed_as"], str) or not _LANDED.fullmatch(row["landed_as"]):
            raise ImportRefused(f"{what}: landed_as is not a row's or a block's name")
        if row["held_as"] not in (ROW, BLOCK):
            raise ImportRefused(f"{what}: held_as is {ROW!r} or {BLOCK!r}")
        if not isinstance(row["reading"], str) or not row["reading"]:
            raise ImportRefused(f"{what}: its reading is a name, or {NO_READING!r}")
        if row["held_as"] == BLOCK and (row["follows_the_window"] or row["reading"] != NO_READING):
            raise ImportRefused(f"{what}: a block has no window and no reading")
        for kind, value in (("name", row["name"]), ("landed name", row["landed_as"])):
            key = (kind, row["scenario"], value)
            if key in seen | landed:
                raise ImportRefused(f"{what}: the {kind} {value!r} is given twice in its scenario")
            (seen if kind == "name" else landed).add(key)
    for number, found in enumerate(table["broadcast"]):
        what = f"{where}: broadcast {number + 1}"
        fields(found, BROADCAST_FIELDS, what)
        for field in ("prefix", "ranking"):
            if not isinstance(found[field], str) or not found[field]:
                raise ImportRefused(f"{what}: {field!r} is missing")
        if found["scenario"] in prefixes:
            raise ImportRefused(f"{what}: its scenario has broadcast rows already")
        prefixes.add(found["scenario"])
    return table


def without(value, names):
    """A row, or any part of one, with every field of those names dropped, at any depth."""
    if isinstance(value, dict):
        return {k: without(v, names) for k, v in value.items() if k not in names}
    if isinstance(value, list):
        return [without(item, names) for item in value]
    return value


def _differing(one, other):
    """The top-level fields in which two rows differ."""
    return sorted(
        name
        for name in set(one) | set(other)
        if canon.canonical(one.get(name)) != canon.canonical(other.get(name))
    )


class _Held:
    """The copies of one row on one corpus, by context length."""

    def __init__(self):
        self.by_context = {}

    def add(self, context, path, digest, output):
        self.by_context.setdefault(context, []).append((path, digest, output))

    def settle(self, what, follows, faults):
        """`(by_context, copies)` of the record, with the faults of copies that differ."""
        by_context, copies = {}, []
        for context, found in sorted(self.by_context.items()):
            found.sort(key=lambda copy: copy[0])
            contents = {canon.canonical(output) for _, _, output in found}
            if len(contents) != 1:
                faults.append(
                    f"{what}: its {len(found)} copies at context {context} have "
                    f"{len(contents)} contents"
                )
            by_context[context] = found[0][2]
            copies += [{"path": p, "sha256": d, "context": context} for p, d, _ in found]
        first_context = min(by_context)
        first = without(by_context[first_context], follows)
        for context in sorted(by_context):
            fields = _differing(first, without(by_context[context], follows))
            if fields:
                faults.append(
                    f"{what}: its copies at contexts {first_context} and {context} differ in "
                    f"{', '.join(fields)}, which the table does not list as following the window"
                )
        return by_context, sorted(copies, key=lambda copy: copy["path"])


def _corpus_of(importing, path):
    """`(rung, variant, seed)` of a root-cause score file, from where it sits in the tag."""
    tree = importing.tree(rootcause.TREE)
    _, rung, variant, seed_folder = (importing.exported / path).relative_to(tree).parts[:4]
    if not seed_folder.startswith("seed=") or not seed_folder[5:].isdecimal():
        raise ImportRefused(f"{path} does not sit in a corpus's folder of the root-cause tree")
    return rung, variant, int(seed_folder[5:])


def build(importing, table, written, validation_scorings):
    """`(records, faults, examined, counts)` over the written entries, each `(document,
    facts)`: the reference records of the import, one per corpus and scenario, in order;
    what the check `reference rows` counts, each named; how many copies of a row were
    examined; and what the dry run reports of them. `validation_scorings` names the
    service-graph score files the import lists as not imported because they are steps of a
    freeze: their topology block is read."""
    readings = importing.targets_table
    rows_of, broadcast_of = {}, {}
    for row in table["rows"]:
        rows_of.setdefault(row["scenario"], []).append(row)
    for found in table["broadcast"]:
        broadcast_of[found["scenario"]] = found
    scenarios = set(rows_of) | set(broadcast_of)

    # the case-level predictions, by roster entry and corpus: what a broadcast row names
    rankings, files, benchmarks, imported_from = {}, {}, set(), set()
    for document, _ in written:
        where = document["coordinates"]
        if where["scenario"] not in OBJECT_OF:
            continue
        benchmarks.add(where["benchmark"])
        imported_from.add(
            (document["imported_from"]["repository"], document["imported_from"]["commit"])
        )
        corpus = (where["rung"], where["variant"], where["seed"])
        if where["scenario"] == targets.SCENARIOS["case"]:
            held = rankings.setdefault((where["entry"], *corpus), set())
            held |= {p["hash"] for p in document["predictions"].values() if "hash" in p}
        if where["scenario"] not in scenarios:
            continue
        score = document["scores"][OBJECT_OF[where["scenario"]]]
        unscored = document["unscored"]
        found = files.setdefault(
            score["source"]["path"],
            {
                "scenario": where["scenario"],
                "corpus": corpus,
                "sha256": score["source"]["sha256"],
                "output": score["output"],
                "own": set(),
            },
        )
        # one score file may be two roster entries': its own rows are those of both
        found["own"] |= {unscored.get("row"), *unscored.get("other_readings", {}).values()}
        found["own"].discard(None)
    if len(benchmarks) > 1 or len(imported_from) > 1:
        raise ImportRefused(
            f"root-cause entries of {sorted(benchmarks)} from {len(imported_from)} imports: "
            "a reference record is of one benchmark version and one import"
        )
    for path in sorted(validation_scorings):
        files[path] = {
            "scenario": VALIDATION_SCENARIO,
            "corpus": _corpus_of(importing, path),
            "sha256": rootcause._sha(importing.exported / path),
            "output": writing._json(importing.exported / path),
            "own": set(),
        }

    faults, examined = [], 0
    held = {}  # (scenario, corpus) -> {"rows": {landed name: _Held}, "broadcast": {...}}
    for path, found in sorted(files.items()):
        scenario, output = found["scenario"], found["output"]
        into = held.setdefault((scenario, found["corpus"]), {"rows": {}, "broadcast": {}})
        named = {row["landed_as"]: row for row in rows_of.get(scenario, [])}
        for row in named.values():
            if row["held_as"] != BLOCK:
                continue
            if not isinstance(output.get(row["landed_as"]), dict):
                faults.append(f"{path}: holds no block {row['landed_as']} ({row['name']})")
                continue
            examined += 1
            into["rows"].setdefault(row["landed_as"], _Held()).add(
                reference.NO_WINDOW, path, found["sha256"], output[row["landed_as"]]
            )
        landed_rows = {name: row for name, row in named.items() if row["held_as"] == ROW}
        spread = broadcast_of.get(scenario)
        if not landed_rows and spread is None:
            continue
        rows = output.get("rows", {})
        others = {name: row for name, row in rows.items() if name not in found["own"]}
        for name in sorted(set(found["own"]) & set(rows)):
            if rows[name].get("mode") != rootcause.ARM_ROW:
                faults.append(f"{path}: its arm's row {name} is not of mode {rootcause.ARM_ROW}")
        if not others:
            continue  # scored for the arm alone
        for name in sorted(set(landed_rows) - set(others)):
            faults.append(f"{path}: holds no row {name} ({landed_rows[name]['name']})")
        for name, row in sorted(others.items()):
            is_broadcast = spread is not None and name.startswith(spread["prefix"])
            if not is_broadcast and name not in landed_rows:
                faults.append(
                    f"{path}: the row {name} is no reading of its arm, no broadcast row "
                    "and no reference row the table names"
                )
                continue
            expected = spread["mode"] if is_broadcast else landed_rows[name]["mode"]
            if row.get("mode") != expected:
                faults.append(f"{path}: the row {name} is of mode {row.get('mode')!r}")
                continue
            reading = NO_READING if is_broadcast else landed_rows[name]["reading"]
            if reading != NO_READING and name.rpartition("/")[2] != targets.reading_earlier(
                readings, reading
            ):
                faults.append(
                    f"{path}: the row {name} is not named after the reading {reading}, "
                    "which the table gives it"
                )
                continue
            if type(row.get("c")) is not int:
                faults.append(f"{path}: the row {name} states no context length")
                continue
            examined += 1
            into["broadcast" if is_broadcast else "rows"].setdefault(name, _Held()).add(
                reference.context_of(row["c"]), path, found["sha256"], row
            )

    records, counts = [], _counts()
    benchmark = next(iter(benchmarks), None)
    source = next(iter(imported_from), (None, None))
    for (scenario, corpus), found in sorted(held.items()):
        rung, variant, seed = corpus
        what = f"{scenario} · {rung} · {variant} · seed {seed}"
        named = {row["landed_as"]: row for row in rows_of.get(scenario, [])}
        rows, broadcast = [], []
        for landed, copies in sorted(found["rows"].items()):
            row = named[landed]
            by_context, listed = copies.settle(
                f"{what}: {row['name']}", row["follows_the_window"], faults
            )
            first = next(iter(by_context.values()))
            computed = {"mode": row["mode"]}
            if row["held_as"] == ROW:
                computed |= {name: first.get(name) for name in SELECTION}
                computed["bootstrap"] = {
                    name: first.get("bootstrap", {}).get(name) for name in BOOTSTRAP
                }
            rows.append(
                {
                    "name": row["name"],
                    "reading": None if row["reading"] == NO_READING else row["reading"],
                    "landed_as": landed,
                    "computed": computed,
                    "by_context": by_context,
                    "copies": listed,
                }
            )
            counts["rows"] += 1
            counts["copies of a row"] += len(listed)
            if row["held_as"] == ROW:
                contents = str(len(by_context))
                tally = counts["per-trace rows by how many context lengths hold them"]
                tally[contents] = tally.get(contents, 0) + 1
        spread = broadcast_of.get(scenario)
        for landed, copies in sorted(found["broadcast"].items()):
            entry = landed.removeprefix(spread["prefix"])
            by_context, listed = copies.settle(
                f"{what}: {landed}", spread["follows_the_window"], faults
            )
            stated = {output.get(spread["ranking"]) for output in by_context.values()}
            ranking = next(iter(stated))
            if len(stated) != 1 or not isinstance(ranking, str):
                faults.append(f"{what}: {landed}: its copies do not name one ranking")
                continue
            ranking = canon.PREFIX + ranking
            if not canon.is_hash(ranking) or ranking not in rankings.get((entry, *corpus), ()):
                faults.append(
                    f"{what}: {landed}: the ranking it names is not the case-level "
                    f"prediction of {entry} on that corpus"
                )
            broadcast.append(
                {
                    "entry": entry,
                    "ranking": ranking,
                    "landed_as": landed,
                    "by_context": by_context,
                    "copies": listed,
                }
            )
            counts["broadcast rows"] += 1
            counts["copies of a broadcast row"] += len(listed)
        if not rows and not broadcast:
            continue
        counts["records"][scenario] = counts["records"].get(scenario, 0) + 1
        records.append(
            {
                "format": reference.FORMAT,
                "scenario": scenario,
                "benchmark": benchmark,
                "corpus": {"rung": rung, "variant": variant, "seed": seed},
                "scored_object": OBJECT_OF[scenario],
                "imported_from": {"repository": source[0], "commit": source[1]},
                "rows": sorted(rows, key=lambda row: row["name"]),
                "broadcast": sorted(broadcast, key=lambda row: row["entry"]),
                "supersedes": None,
            }
        )
    return records, faults, examined, counts


def _counts():
    return {
        "records": {},
        "rows": 0,
        "copies of a row": 0,
        "per-trace rows by how many context lengths hold them": {},
        "broadcast rows": 0,
        "copies of a broadcast row": 0,
    }


def by_corpus(records):
    """`{(scenario, rung, variant, seed): record}`."""
    found = {}
    for record in records:
        corpus = record["corpus"]
        found[(record["scenario"], corpus["rung"], corpus["variant"], corpus["seed"])] = record
    return found


def held_row(record, landed_as):
    """The item of a record that landed under a name: a reference row or a broadcast row,
    or None."""
    for item in (*record["rows"], *record["broadcast"]):
        if item["landed_as"] == landed_as:
            return item
    return None


def context_of_file(record, path):
    """The context length at which a record's rows were read from a score file, or None
    where the file is no copy of any of them."""
    for item in (*record["rows"], *record["broadcast"]):
        for copy in item["copies"]:
            if copy["path"] == path:
                return copy["context"]
    return None
