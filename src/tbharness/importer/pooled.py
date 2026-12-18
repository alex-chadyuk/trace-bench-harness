"""Table parity of the root-cause entries: the earlier harness's pooled tables, made again
from the entries (plan D7).

An earlier root-cause table holds no per-seed number. A row is one pooled table over the
cases of a rung's corpora, made from their score files by the benchmark's own pooling (the
cases concatenated, one bootstrap), or by the lab's counterpart of it for the methods that
rank each case several times. A table's folder holds a summary of its rows, one pooled file
a row and rung, and one a row across the table's rungs; a case-level summary also holds a
row for each service graph, the mean over the cases of its test seeds. The folder's run
record names every file with its hash.

An entry carries its score file, so a row is made again from the entries of its seeds, with
no truth and no prediction. The pooling runs in the scenario's scoring environment, since
the landed numbers were made under its interpreter: `differences` is given a function for
it, as the dry run is given its re-scorer, and a test passes a stand-in.

**How a row is matched (owner's ruling, 2026-12-17).** By what the row states, never by a
file's name: the arm (the targets table's folder of the arm is the row's arm with `/` as
`-`), the rung, the arguments that name the roster entry where the arm has several (the
series), and the reading and the subtraction, a reading being stated by the earlier
harness's name of it. A per-trace row states the name of the row of a score file it pools
(`<arm>/<reading>`) and what computed it (`mode`); it is matched to the entries that name
that row as their own. A pooled file is tied to its row by its content: the pooled table
made again is a file of the folder, numbers compared as the bits of their double.

**What is compared, bit for bit.** Every file a table's record names has the hash the
record states. Every row of a migrated reading has the entries of its seeds, and its pooled
numbers are those the entries give; a per-trace row's whole-number counts are the sums
over its seeds' rows. Every row's pooled table is a file of the folder, and
so is the table of each row across the table's rungs. Every pooled file of a case-level
folder is given back so.

**The reading that is not migrated (owner's ruling, 2026-12-17).** A table holds rows of it
and their pooled files, and no entry carries a score of it. So that every file of a table
is still accounted for by its content, such a row is made again from the landed score files
the import lists as not migrated (at the case level), or from the rows it took out of a
carried score (per trace). Those are reported and are no entry's numbers.

**What is reported and not counted (owner's ruling, 2026-12-17):** the groups of entries
that no earlier table reads.

**The rows that are no run of an arm** (the reference rows and the broadcast rows of a
per-trace table, and the deployment topology's row beside a service graph's) are made
again from the reference records (`referencerows`). The earlier report read every such row
of a per-trace table from the score files of one arm: the first arm its arguments name
whose file carries them. A row of the corpus is therefore pooled at the context length of
that arm's file, which the reference record states for each of its copies. A row of the
reading that is not migrated is in no reference record; it is made again from what the
import took out of that same arm's carried score, and reported with the others of its
reading. The topology row beside a service graph is the mean of each corpus's row over
its cases, as the earlier report took it.

Every pooled file of a per-trace folder is given back, as every one of a case-level
folder is.

A table's registered hypotheses and their verdicts are no number of an entry and are never
read.
"""

from __future__ import annotations

import hashlib
import json

from . import entries as writing
from . import index as indexing
from . import referencerows, rootcause, targets
from .source import ImportRefused

CHECK = "table parity of root cause"
REPORTED = "the earlier root-cause tables"
TABLES = "tables"
SUMMARY = "summary.json"
POOLED = "pooled-"
# The earlier commands that wrote a root-cause table, and the axis each pooled.
COMMANDS = {"report": "case", "report-trace": "trace"}
# The fields of a row that the pooling gives: a row's other fields name it, or are counts
# the earlier report summed from the rank records, which no pooled table holds.
CASE_FIELDS = ("metrics", "bootstrap", "random", "n_missing", "by_fault_kind")
TRACE_FIELDS = ("mode", "hop0", "metrics", "bootstrap", "random", "by_fault_kind")
# A per-trace row's counts are no part of a pooled table: the earlier report summed them
# over the seeds' rows, and took the mean of this one in floating point.
COUNTS, MEAN_COUNT = "counts", "mean_n_services"
GRAPH_FIELDS = ("tau", "n_cases", "mean")
REQUIRED = {"case": ("metrics",), "trace": ("metrics", "mode"), "graph": GRAPH_FIELDS}
TOPOLOGY_ROW = "floor_topology"  # beside a service graph's row: a reference row


def bits(value):
    """A document with every number as the bits of its double, so that 25 and 25.0 are one
    number: an earlier table holds a count as a float where the scorer wrote an integer."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, int | float):
        return float(value).hex()
    if isinstance(value, list):
        return [bits(item) for item in value]
    return {key: bits(item) for key, item in value.items()}


def _content(value):
    return json.dumps(bits(value), sort_keys=True)


def _same(found, stated, fields, required):
    """Whether a pooled table gives a row's numbers: every field of the row that the
    pooling gives, the required ones among them."""
    if any(name not in found or name not in stated for name in required):
        return False
    return all(
        _content(found[name]) == _content(stated[name])
        for name in fields
        if name in stated and name in found
    )


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class _Groups:
    """The entries of the root-cause scenarios, by what an earlier table row states."""

    def __init__(self, importing, written):
        self.table = importing.targets_table
        self.tree = importing.tree(rootcause.TREE)
        self.named = {entry["name"]: entry for entry in self.table["entries"]}
        # the arguments that name a roster entry, by the arm's folder
        self.naming = {}
        for entry in self.table["entries"]:
            self.naming.setdefault(entry["arm"], set()).update(entry.get("names", {}))
        self.case, self.trace, self.graph = {}, {}, {}
        self.dropped_case, self.dropped_trace = {}, {}
        # the per-trace entries by roster entry, and what was taken out of each one's score
        self.by_entry, self.taken_out_of = {}, {}
        self.benchmarks = set()
        for document, facts in written:
            where = document["coordinates"]
            if where["scenario"] not in rootcause.SCENARIOS.values():
                continue
            self.benchmarks.add(where["benchmark"])
            row, settings = self.named[where["entry"]], document["conditions"]["settings"]
            results = facts["results"].partition(":")[0]
            named = self._named(row["arm"], row.get("names", {}))
            if where["scenario"] == rootcause.SCENARIOS["case"]:
                key = (results, where["rung"], row["arm"], named)
                key += (self._earlier(settings.get(rootcause.READING)), settings.get("subtract"))
                self._add(self.case, key, where["seed"], document)
            elif where["scenario"] == rootcause.SCENARIOS["trace"]:
                key = (results, where["rung"], document["unscored"]["row"])
                self._add(self.trace, key, where["seed"], document)
                self._add(
                    self.by_entry, (results, where["rung"], where["entry"]), where["seed"], document
                )
                self._taken_out(importing, results, document)
            else:
                key = (results, where["rung"], row["arm"], named)
                self._add(self.graph, key, where["seed"], document)
        # the landed case-level score files of the reading that is not migrated
        for row, axis, item, file in rootcause.configurations(importing):
            if item["is"] != targets.NOT_MIGRATED or axis != "case":
                continue
            results, rung, _, seed_folder = file.relative_to(self.tree).parts[:4]
            key = (results, rung, row["arm"], self._named(row["arm"], row.get("names", {})))
            key += (self._earlier(item["settings"].get(rootcause.READING)),)
            key += (item["settings"].get("subtract"),)
            scored = writing._json(file.parent / writing.RUN / indexing.RESULTS)
            found = {"output": writing._json(file), "averaged": rootcause.AGGREGATION in scored}
            self._add(self.dropped_case, key, int(seed_folder.removeprefix("seed=")), found)

    def _earlier(self, reading):
        return None if reading is None else targets.reading_earlier(self.table, reading)

    def _named(self, arm, stated):
        return tuple((name, stated.get(name)) for name in sorted(self.naming.get(arm, ())))

    @staticmethod
    def _add(groups, key, seed, found):
        if seed in groups.setdefault(key, {}):
            raise ImportRefused(
                f"two root-cause results at seed {seed} of {key}: an earlier table's row "
                "states one result a seed"
            )
        groups[key][seed] = found

    def _taken_out(self, importing, results, document):
        """The rows the import took out of a carried per-trace score, read in the landed
        file: those of the reading that is not migrated."""
        scored_object = rootcause.PER_TRACE
        taken_out = document["unscored"].get(writing.DEPRECATED, {}).get(scored_object, [])
        if not taken_out:
            return
        where = document["coordinates"]
        landed = writing._json(
            importing.exported / document["scores"][scored_object]["source"]["path"]
        )
        for found in taken_out:
            name = found["field"].removeprefix("rows.")
            key = (results, where["rung"], name)
            # one score file is two roster entries': its rows are taken once
            self.dropped_trace.setdefault(key, {})[where["seed"]] = landed["rows"][name]
            # a row that is no run of the arm is in several arms' files, each at its window
            key = (results, where["rung"], where["entry"], name)
            self.taken_out_of.setdefault(key, {})[where["seed"]] = landed["rows"][name]

    def case_key(self, results, row):
        arm = row["arm"].replace("/", "-")
        return (
            results,
            row["rung"],
            arm,
            self._named(arm, row),
            row.get("reading"),
            row.get("subtract"),
        )

    def graph_key(self, results, row):
        arm = row["arm"].replace("/", "-")
        return (results, row["rung"], arm, self._named(arm, row))


def _result_folder(importing, recorded):
    """The result folder a table's record names: by its name in the earlier tree, or by an
    absolute path of the machine that wrote the record, which ends with the tree's path and
    that name."""
    recorded = str(recorded).rstrip("/")
    tree = importing.source.trees[rootcause.TREE]
    if recorded.startswith("/") and f"/{tree}/" in recorded:
        return recorded.rpartition(f"/{tree}/")[2]
    return recorded


def differences(importing, written, pool, references):
    """`(differing, compared, reported)` over the earlier root-cause tables of the exported
    tag: what the entries and the reference records do not give back, each named; how many
    things were compared; and what is reported and not counted.
    `pool(benchmark, scenario, call, groups, more)` pools groups of carried scores,
    `{name: [score]}`, by a call of the scenario's scoring program, and returns `{name: the
    pooled table}`; `more` is the bootstrap the table's record states. `references` is the
    import's reference records by corpus (`referencerows.by_corpus`)."""
    found = _Groups(importing, written)
    differing, compared = [], 0
    counts = {
        "table folders": 0,
        "files with the hash their record states": 0,
        "rows made again from entries": {"case-level": 0, "service graph": 0, "per trace": 0},
        "pooled files given back by content": 0,
        "rows made again from reference records": {"per trace": 0, "topology": 0},
        "of the reading that is not migrated": {"rows": 0, "pooled files": 0},
    }
    used = {"case": set(), "trace": set(), "graph": set()}
    folder = found.tree / TABLES
    records = sorted(folder.glob(f"*/{writing.RUN}")) if folder.is_dir() else []
    if len(found.benchmarks) > 1:
        raise ImportRefused(
            f"root-cause entries of the benchmark versions {sorted(found.benchmarks)}: an "
            "earlier table pools one version's scores"
        )
    benchmark = next(iter(found.benchmarks), None)
    for record in records:
        if not (record / indexing.ARGUMENTS).is_file():
            continue
        stated = writing._json(record / indexing.ARGUMENTS)
        axis = COMMANDS.get(stated.get("command"))
        if axis is None or benchmark is None:
            continue
        table, given = record.parent, stated["arguments"]
        what = table.name
        counts["table folders"] += 1
        files = writing._json(record / indexing.RESULTS)["files"]
        for name, digest in sorted(files.items()):
            compared += 1
            if not (table / name).is_file() or _sha(table / name) != digest:
                differing.append(f"{what}: {name} has not the hash the table's record states")
            else:
                counts["files with the hash their record states"] += 1
        if not (table / SUMMARY).is_file() or SUMMARY not in files:
            differing.append(f"{what}: the tag holds no {SUMMARY} that its record names")
            continue
        summary = writing._json(table / SUMMARY)
        by_content = {}
        for name in sorted(files):
            if name.startswith(POOLED) and (table / name).is_file():
                by_content.setdefault(_content(writing._json(table / name)), []).append(name)
        state = {
            "what": what,
            "results": _result_folder(importing, given["results_dir"]),
            "rungs": list(given["rungs"]),
            "seeds": list(given["seeds"]),
            "more": {
                "bootstrap_b": given["bootstrap_b"],
                "bootstrap_seed": given["bootstrap_seed"],
            },
            "arms": list(given.get("arms", [])),
            "references": references,
            "by_content": by_content,
            "given_back": set(),
            "not_migrated": set(),
            "benchmark": benchmark,
        }
        make = _case_table if axis == "case" else _trace_table
        compared += make(found, summary, state, pool, differing, counts, used)
        left = sorted(
            name
            for names in by_content.values()
            for name in names
            if name not in state["given_back"] | state["not_migrated"]
        )
        compared += sum(len(names) for names in by_content.values())
        differing += [f"{what}: {name}: no row of the table gives it back" for name in left]
        counts["pooled files given back by content"] += len(state["given_back"])
        counts["of the reading that is not migrated"]["pooled files"] += len(state["not_migrated"])
    in_no_table = []
    if counts["table folders"]:
        groups = (("case", found.case), ("trace", found.trace), ("graph", found.graph))
        for axis, held in groups:
            for key in sorted(set(held) - used[axis], key=str):
                named = ", ".join(str(part) for part in _flat(key[1:]) if part is not None)
                in_no_table.append(f"{rootcause.SCENARIOS[axis]}: {named}")
    reported = {**counts, "groups of entries that no earlier table reads": in_no_table}
    return differing, compared, reported


def _flat(parts):
    for part in parts:
        if isinstance(part, tuple):
            yield from (value for _, value in part)
        else:
            yield part


def _give_back(state, pooled, to):
    """Whether a pooled table, made again, is a file of the table's folder, by content: one
    that no other row has been given. The file is then given back, to the set `to`. The
    earlier report wrote one file a row, so two rows of one content have two files."""
    taken = state["given_back"] | state["not_migrated"]
    names = [name for name in state["by_content"].get(_content(pooled), []) if name not in taken]
    if names:
        state[to].add(names[0])
    return bool(names)


def _case_table(found, summary, state, pool, differing, counts, used):
    """A case-level table: its rows, their tables across its rungs, and its service-graph
    rows. Returns how many rows were compared."""
    what, results, seeds = state["what"], state["results"], state["seeds"]
    calls = {"pool_rca": {}, "pool_run_averaged": {}}
    rows, series, compared = {}, {}, 0
    for number, row in enumerate(summary["rows"]):
        key = found.case_key(results, row)
        named = f"{what}: row {number + 1} ({', '.join(str(p) for p in _flat(key[2:]) if p)}, {row['rung']})"
        entries, dropped = found.case.get(key), found.dropped_case.get(key)
        if entries is None and dropped is None:
            compared += 1
            differing.append(f"{named}: no entries state what the row states")
            continue
        held = entries if entries is not None else dropped
        if sorted(held) != sorted(seeds):
            compared += 1
            differing.append(f"{named}: the table's seeds are not the entries' seeds")
            continue
        if entries is not None:
            used["case"].add(key)
            scores = [entries[seed]["scores"][rootcause.CASE_LEVEL]["output"] for seed in seeds]
            averaged = rootcause.AGGREGATION in entries[seeds[0]]["unscored"]["score"]
        else:
            scores = [dropped[seed]["output"] for seed in seeds]
            averaged = dropped[seeds[0]]["averaged"]
        call = "pool_run_averaged" if averaged else "pool_rca"
        calls[call][f"row-{number}"] = scores
        rows[f"row-{number}"] = (row, named, entries is not None)
        series.setdefault((key[0], *key[2:]), {})[row["rung"]] = (scores, call, entries is not None)
    pooled = {}
    for call, groups in calls.items():
        if groups:
            pooled |= pool(
                state["benchmark"], rootcause.SCENARIOS["case"], call, groups, state["more"]
            )
    for name, (row, named, migrated) in rows.items():
        to = "given_back" if migrated else "not_migrated"
        if not migrated:
            counts["of the reading that is not migrated"]["rows"] += 1
        else:
            compared += 1
            if not _same(pooled[name], row, CASE_FIELDS, REQUIRED["case"]):
                differing.append(f"{named}: its numbers are not those its entries give")
            else:
                counts["rows made again from entries"]["case-level"] += 1
        if not _give_back(state, pooled[name], to):
            differing.append(f"{named}: its pooled table is no file of the table's folder")
    # across the table's rungs: one pooled table for each row that every rung holds
    if len(state["rungs"]) > 1:
        calls, across = {"pool_run_averaged": {}, "pool_rca": {}}, {}
        for number, (key, by_rung) in enumerate(sorted(series.items(), key=str)):
            if any(rung not in by_rung for rung in state["rungs"]):
                continue
            scores = [score for rung in state["rungs"] for score in by_rung[rung][0]]
            call, migrated = by_rung[state["rungs"][0]][1:]
            calls[call][f"across-{number}"] = scores
            across[f"across-{number}"] = (key, migrated)
        pooled = {}
        for call, groups in calls.items():
            if groups:
                pooled |= pool(
                    state["benchmark"], rootcause.SCENARIOS["case"], call, groups, state["more"]
                )
        for name, (key, migrated) in across.items():
            named = ", ".join(str(part) for part in _flat(key[1:]) if part)
            if not _give_back(state, pooled[name], "given_back" if migrated else "not_migrated"):
                differing.append(
                    f"{what}: {named}: its table across the rungs is no file of the folder"
                )
    # the service graphs: the mean over the cases of the test seeds, at the frozen cut
    groups, graph_rows, topology = {}, {}, {}
    for number, row in enumerate(summary.get("graph_rows", [])):
        key = found.graph_key(results, row)
        named = f"{what}: graph row {number + 1} ({', '.join(str(p) for p in _flat(key[2:]) if p)}, {row['rung']})"
        compared += 1
        entries = found.graph.get(key)
        if entries is None or sorted(entries) != sorted(row["seeds"]):
            differing.append(f"{named}: the row's seeds are not the entries' seeds")
            continue
        used["graph"].add(key)
        groups[f"graph-{number}"] = [
            entries[seed]["scores"][rootcause.GRAPH]["output"] for seed in row["seeds"]
        ]
        graph_rows[f"graph-{number}"] = (row, named)
        if TOPOLOGY_ROW not in row:
            continue
        # the deployment topology's row: each corpus's reference row, once for each of its
        # cases, as the earlier report took the mean
        compared += 1
        held = []
        for seed in row["seeds"]:
            where = entries[seed]["coordinates"]
            corpus = (where["scenario"], where["rung"], where["variant"], seed)
            record = state["references"].get(corpus)
            item = None if record is None else referencerows.held_row(record, TOPOLOGY_ROW)
            if item is None:
                differing.append(f"{named}: seed {seed} has no reference record of {TOPOLOGY_ROW}")
                break
            (output,) = item["by_context"].values()
            n_cases = len(entries[seed]["scores"][rootcause.GRAPH]["output"]["cases"])
            held.append({"n_cases": n_cases, "row": output})
        else:
            topology[f"graph-{number}"] = held
    if groups:
        scenario = rootcause.SCENARIOS["graph"]
        pooled = pool(state["benchmark"], scenario, "pool_service_graphs", groups, {})
        beside = (
            pool(state["benchmark"], scenario, "pool_topology", topology, {}) if topology else {}
        )
        for name, (row, named) in graph_rows.items():
            if not _same(pooled[name], row, GRAPH_FIELDS, REQUIRED["graph"]):
                differing.append(f"{named}: its numbers are not those its entries give")
            else:
                counts["rows made again from entries"]["service graph"] += 1
            if name not in beside:
                continue
            if _content(beside[name]) != _content(row[TOPOLOGY_ROW]):
                differing.append(
                    f"{named}: its {TOPOLOGY_ROW} is not what the reference records give"
                )
            else:
                counts["rows made again from reference records"]["topology"] += 1
    return compared


def _counts_differ(scores, row):
    """Whether a per-trace row's whole-number counts are not the sums over its seeds' rows.
    The one count that is a mean in floating point is not made again."""
    summed = {}
    for score in scores:
        for name, value in score[COUNTS].items():
            if type(value) is int:
                summed[name] = summed.get(name, 0) + value
    stated = {name: value for name, value in row.get(COUNTS, {}).items() if name != MEAN_COUNT}
    return _content(summed) != _content(stated)


def _shared_source(found, state, rung):
    """The roster entry the earlier report read a rung's shared rows from: the first arm the
    table's arguments name whose score file of the first seed carries them, which is to
    say, is a copy in that corpus's reference record. `(the entry's name, its per-trace
    entries by seed)`, or None where no arm of the table carries a shared row."""
    scenario = rootcause.SCENARIOS["trace"]
    for arm in state["arms"]:
        entries = found.by_entry.get((state["results"], rung, arm))
        first = None if entries is None else entries.get(state["seeds"][0])
        if first is None:
            continue
        where = first["coordinates"]
        record = state["references"].get((scenario, rung, where["variant"], where["seed"]))
        path = first["scores"][rootcause.PER_TRACE]["source"]["path"]
        if record is not None and referencerows.context_of_file(record, path) is not None:
            return arm, entries
    return None


def _shared_scores(found, state, row, source):
    """`(the row's score on each seed's corpus, whether it is of a migrated reading)` for a
    row of a per-trace table that is no run of an arm, read where the earlier report read
    it; or a sentence saying why it cannot be."""
    scenario = rootcause.SCENARIOS["trace"]
    arm, entries = source
    taken_out = found.taken_out_of.get((state["results"], row["rung"], arm, row["row"]))
    if taken_out is not None:
        return [taken_out[seed] for seed in sorted(taken_out)], False
    scores = []
    for seed in sorted(entries):
        where = entries[seed]["coordinates"]
        record = state["references"].get((scenario, row["rung"], where["variant"], seed))
        item = None if record is None else referencerows.held_row(record, row["row"])
        if item is None:
            return f"seed {seed} has no reference record of the row", True
        path = entries[seed]["scores"][rootcause.PER_TRACE]["source"]["path"]
        context = referencerows.context_of_file(record, path)
        if context not in item["by_context"]:
            return f"seed {seed}: the row is not held at the context length of {arm}", True
        scores.append(item["by_context"][context])
    return scores, True


def _trace_table(found, summary, state, pool, differing, counts, used):
    """A per-trace table: its rows that are a run of an arm, made again from the entries;
    its rows that are not, from the reference records; and each row's table across the
    table's rungs. Returns how many rows were compared."""
    what, results, seeds = state["what"], state["results"], state["seeds"]
    groups, rows, by_row, compared = {}, {}, {}, 0
    sources = {}
    for number, row in enumerate(summary["rows"]):
        named = f"{what}: row {number + 1} ({row['row']}, {row['rung']})"
        if row["mode"] != rootcause.ARM_ROW:
            if row["rung"] not in sources:
                sources[row["rung"]] = _shared_source(found, state, row["rung"])
            if sources[row["rung"]] is None:
                compared += 1
                differing.append(f"{named}: no arm the table names carries the row")
                continue
            scores, migrated = _shared_scores(found, state, row, sources[row["rung"]])
            if isinstance(scores, str):
                compared += 1
                differing.append(f"{named}: {scores}")
                continue
            if len(scores) != row["n_seeds"]:
                compared += 1
                differing.append(f"{named}: the row's seeds are not the entries' seeds")
                continue
            kind = "reference" if migrated else "not migrated"
        else:
            key = (results, row["rung"], row["row"])
            entries, dropped = found.trace.get(key), found.dropped_trace.get(key)
            held = entries if entries is not None else dropped
            if held is None:
                compared += 1
                differing.append(f"{named}: no entries name the row as their own")
                continue
            if len(held) != row["n_seeds"] or not set(held) <= set(seeds):
                compared += 1
                differing.append(f"{named}: the row's seeds are not the entries' seeds")
                continue
            if entries is not None:
                used["trace"].add(key)
                scores = [
                    entries[seed]["scores"][rootcause.PER_TRACE]["output"]["rows"][row["row"]]
                    for seed in sorted(entries)
                ]
            else:
                scores = [dropped[seed] for seed in sorted(dropped)]
            kind = "entries" if entries is not None else "not migrated"
        groups[f"row-{number}"] = scores
        rows[f"row-{number}"] = (row, named, kind)
        by_row.setdefault(row["row"], {})[row["rung"]] = (scores, kind)
    scenario = rootcause.SCENARIOS["trace"]
    pooled = (
        pool(state["benchmark"], scenario, "pool_rca_trace", groups, state["more"])
        if groups
        else {}
    )
    for name, (row, named, kind) in rows.items():
        to = "not_migrated" if kind == "not migrated" else "given_back"
        if kind == "not migrated":
            counts["of the reading that is not migrated"]["rows"] += 1
        else:
            compared += 1
            source = "entries" if kind == "entries" else "reference records"
            if not _same(pooled[name], row, TRACE_FIELDS, REQUIRED["trace"]):
                differing.append(f"{named}: its numbers are not those its {source} give")
            elif _counts_differ(groups[name], row):
                differing.append(f"{named}: its counts are not the sums its {source} give")
            elif kind == "entries":
                counts["rows made again from entries"]["per trace"] += 1
            else:
                counts["rows made again from reference records"]["per trace"] += 1
        if not _give_back(state, pooled[name], to):
            differing.append(f"{named}: its pooled table is no file of the table's folder")
    if len(state["rungs"]) > 1:
        # across the table's rungs: the earlier report pooled each row over the rungs that
        # hold it, in the table's order of rungs
        groups, across = {}, {}
        for number, (name, by_rung) in enumerate(sorted(by_row.items())):
            held = [rung for rung in state["rungs"] if rung in by_rung]
            groups[f"across-{number}"] = [score for rung in held for score in by_rung[rung][0]]
            across[f"across-{number}"] = (name, by_rung[held[0]][1])
        pooled = (
            pool(state["benchmark"], scenario, "pool_rca_trace", groups, state["more"])
            if groups
            else {}
        )
        for name, (row_name, kind) in across.items():
            to = "not_migrated" if kind == "not migrated" else "given_back"
            if not _give_back(state, pooled[name], to):
                differing.append(
                    f"{what}: {row_name}: its table across the rungs is no file of the folder"
                )
    return compared
