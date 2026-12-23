"""Plans: what will be run, stated before any run.

A plan is a dated file, `plans/<YYYY-MM-DD>-<slug>.toml`. It states the scenario and benchmark
version, the rungs and variants, how its method work is split across hosts and how long a
host may wait for another, and for each roster entry it runs:

    entry, adapter_version      the roster entry and the adapter version that will run it
    mode                        benchmark | study
    grains, seeds, data         grains; corpus seeds; "whole", or a share of the corpus
    budget                      "no budget stated", or {amount, unit}
    [fixed]                     the settings the plan fixes: with the grain and the data
                                condition, the entry's conditions
    [sweep]                     the settings chosen on validation, each with its values
    cut                         "none", or {rule, values}: the cut of an entry that emits scores
    select                      "none", or {rule, object, metric, ties}: how the winner is picked
    [rerun]                     the re-runs the plan declares: {versions, entries}
    replaces_benchmarking_conditions
    [caps], [estimates]         the limits of each method process, and what it is expected to use

Every field is required, and a missing one is refused by name. Nothing in a plan has a value
written in code (PRD Non-Negotiable 9).

`resolve` turns a plan into points, one per rung, variant, grain and seed of each entry, and
gives each a label and a route:

    run                    nothing has landed at its coordinates
    reuse                  a result of the plan's adapter version has landed, or a record
                           that the point was not run under that version; it is not run
                           again, and a later plan declares the re-run by the entry's hash
    rerun                  a result has landed and the plan declares the re-run
    needs-declared-rerun   a result of another adapter version has landed and the plan
                           declares nothing; the point is not run, and the others are
    refuse                 a result of a later adapter version has landed

    route A                something is chosen on validation: a swept setting, or the cut
    route B                nothing is chosen

A plan is refused, naming the setting, if it leaves a declared setting neither fixed nor
swept, or states no rule for the cut of an entry that emits scores (acceptance scenario 11);
and if it is a benchmarking plan that names other conditions than an entry's block has
declared, without saying that it replaces them (scenario 30). Nobody writes a route or a host
list by hand: both follow from the plan and the adapter's declaration.
"""

from __future__ import annotations

import itertools
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from . import canon, conditions, coords, declare, scenarios
from . import select as selection
from .bench import pins
from .corpus import Corpus
from .errors import Refusal
from .record import chains, declared

PLANS = "plans"
FIELDS = (
    "scenario",
    "benchmark",
    "rungs",
    "variants",
    "require_committed_freeze",
    "method_hosts",
    "longest_wait_minutes",
    "poll_seconds",
    "environment_build",
    "entries",
)
ENTRY_FIELDS = (
    "entry",
    "adapter_version",
    "mode",
    "grains",
    "seeds",
    "data",
    "budget",
    "fixed",
    "sweep",
    "cut",
    "select",
    "rerun",
    "replaces_benchmarking_conditions",
    "caps",
    "estimates",
)
BUILD_FIELDS = ("memory_gib", "processes", "minutes")
CAP_FIELDS = ("memory_gib", "processes", "seconds", "threads")
ESTIMATE_FIELDS = ("memory_gib", "seconds")
CUT_FIELDS = ("rule", "values")
SELECT_FIELDS = ("rule", "object", "metric", "ties")
RERUN_FIELDS = ("versions", "entries")
BUDGET_FIELDS = ("amount", "unit")
NONE = "none"
NO_BUDGET = "no budget stated"
BENCHMARK, STUDY = "benchmark", "study"
MODES = (BENCHMARK, STUDY)
ONE, SPLIT = "one", "split"
METHOD_HOSTS = (ONE, SPLIT)
RUN, REUSE, RERUN = "run", "reuse", "rerun"
NEEDS_DECLARED_RERUN, REFUSE = "needs-declared-rerun", "refuse"
LABELS = (RUN, REUSE, RERUN, NEEDS_DECLARED_RERUN, REFUSE)
ROUTE_A, ROUTE_B = "A", "B"

_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*\.toml")
_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class PlanRefused(Refusal):
    """A plan is faulty, or asks for something the harness will not run."""


@dataclass(frozen=True)
class PlanEntry:
    entry: str
    adapter_version: int
    mode: str
    grains: tuple
    seeds: tuple
    data: object
    budget: object
    fixed: dict
    sweep: dict  # setting -> the values the plan lists, in its order
    cut: object  # None, or {"rule", "values"}
    select: object  # None, or {"rule", "object", "metric", "ties"}
    rerun_versions: tuple
    rerun_entries: tuple
    replaces_benchmarking_conditions: bool
    caps: dict
    estimates: dict


@dataclass(frozen=True)
class Plan:
    path: str  # relative to the checkout, as an entry records it
    hash: str  # the content hash of the plan file's bytes
    scenario: str
    benchmark: str
    rungs: tuple
    variants: tuple
    require_committed_freeze: bool
    method_hosts: str
    longest_wait_minutes: int
    poll_seconds: int
    environment_build: dict
    entries: tuple


def _require(table, fields, where):
    if not isinstance(table, dict):
        raise PlanRefused(f"{where} is not a table")
    for field in fields:
        if field not in table:
            raise PlanRefused(f"{where}: {field!r} is missing")
    unknown = sorted(set(table) - set(fields))
    if unknown:
        raise PlanRefused(f"{where}: unknown field(s) {unknown}")
    return table


def _names(value, where, pattern):
    if not isinstance(value, list) or not value:
        raise PlanRefused(f"{where} is not a non-empty list")
    for item in value:
        if not isinstance(item, str) or not pattern.fullmatch(item):
            raise PlanRefused(f"{where}: {item!r} is not a name")
    if len(set(value)) != len(value):
        raise PlanRefused(f"{where} names something twice")
    return tuple(value)


def _positive(table, field, where, kinds):
    value = table[field]
    if isinstance(value, bool) or not isinstance(value, kinds) or not value > 0:
        raise PlanRefused(f"{where}.{field} is {value!r}, not a positive number")
    return value


def _numbers(table, fields, integers, where):
    _require(table, fields, where)
    return {
        field: _positive(table, field, where, int if field in integers else (int, float))
        for field in fields
    }


def _budget(value, where):
    if value == NO_BUDGET:
        return NO_BUDGET
    if not isinstance(value, dict):
        raise PlanRefused(f"{where} is neither {NO_BUDGET!r} nor a table of amount and unit")
    _require(value, BUDGET_FIELDS, where)
    if not isinstance(value["unit"], str) or not value["unit"]:
        raise PlanRefused(f"{where}.unit is not a name")
    return {"amount": float(_positive(value, "amount", where, (int, float))), "unit": value["unit"]}


def _entry(table, where):
    _require(table, ENTRY_FIELDS, where)
    name = table["entry"]
    if not isinstance(name, str) or not all(_SEGMENT.fullmatch(p) for p in name.split("/")):
        raise PlanRefused(f"{where}: entry {name!r} is not a roster entry's name")
    where = f"{where} ({name})"
    version = table["adapter_version"]
    if type(version) is not int or version < 1:
        raise PlanRefused(
            f"{where}: adapter_version {version!r} is not an integer from 1; version 0 is the "
            "import's and is never run"
        )
    if table["mode"] not in MODES:
        raise PlanRefused(f"{where}: mode is not one of {MODES}")
    seeds = table["seeds"]
    if (
        not isinstance(seeds, list)
        or not seeds
        or not all(type(seed) is int and seed >= 0 for seed in seeds)
        or len(set(seeds)) != len(seeds)
    ):
        raise PlanRefused(f"{where}: seeds is not a list of distinct non-negative integers")
    for field in ("fixed", "sweep"):
        if not isinstance(table[field], dict):
            raise PlanRefused(f"{where}: {field} is not a table")
    for setting, values in table["sweep"].items():
        if not isinstance(values, list) or not values:
            raise PlanRefused(f"{where}: sweep.{setting} is not a non-empty list of values")
    cut = table["cut"]
    if cut != NONE:
        _require(cut, CUT_FIELDS, f"{where}: cut")
        if cut["rule"] not in selection.CUT_RULES:
            raise PlanRefused(f"{where}: cut.rule is not one of {selection.CUT_RULES}")
        values = cut["values"]
        if not isinstance(values, list) or not values:
            raise PlanRefused(f"{where}: cut.values is not a non-empty list")
        for value in values:
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise PlanRefused(f"{where}: cut value {value!r} is not a number")
        coerced = [canon.coerce(value, "float", f"{where}: cut.values") for value in values]
        if len(set(coerced)) != len(coerced):
            raise PlanRefused(f"{where}: cut.values lists a value twice")
        cut = {"rule": cut["rule"], "values": coerced}
    chosen = table["select"]
    if chosen != NONE:
        _require(chosen, SELECT_FIELDS, f"{where}: select")
        if chosen["rule"] not in selection.RULES:
            raise PlanRefused(f"{where}: select.rule is not one of {selection.RULES}")
        for field in ("object", "metric"):
            if not isinstance(chosen[field], str) or not chosen[field]:
                raise PlanRefused(f"{where}: select.{field} is not a name")
    rerun = _require(table["rerun"], RERUN_FIELDS, f"{where}: rerun")
    versions, entries = rerun["versions"], rerun["entries"]
    if not isinstance(versions, list) or not all(type(v) is int and v >= 0 for v in versions):
        raise PlanRefused(f"{where}: rerun.versions is not a list of adapter versions")
    if not isinstance(entries, list) or not all(canon.is_hash(e) for e in entries):
        raise PlanRefused(f"{where}: rerun.entries is not a list of entry hashes")
    if not isinstance(table["replaces_benchmarking_conditions"], bool):
        raise PlanRefused(f"{where}: replaces_benchmarking_conditions is not true or false")
    caps = _numbers(
        table["caps"], CAP_FIELDS, ("processes", "seconds", "threads"), f"{where}: caps"
    )
    estimates = _numbers(table["estimates"], ESTIMATE_FIELDS, ("seconds",), f"{where}: estimates")
    for field in ESTIMATE_FIELDS:
        if estimates[field] > caps[field]:
            raise PlanRefused(
                f"{where}: the estimate of {field} ({estimates[field]}) is above its cap "
                f"({caps[field]}); a run that cannot fit is not planned"
            )
    return PlanEntry(
        entry=name,
        adapter_version=version,
        mode=table["mode"],
        grains=_names(table["grains"], f"{where}: grains", _SEGMENT),
        seeds=tuple(seeds),
        data=table["data"],
        budget=_budget(table["budget"], f"{where}: budget"),
        fixed=dict(table["fixed"]),
        sweep={setting: list(values) for setting, values in table["sweep"].items()},
        cut=None if cut == NONE else cut,
        select=None if chosen == NONE else dict(chosen),
        rerun_versions=tuple(versions),
        rerun_entries=tuple(entries),
        replaces_benchmarking_conditions=table["replaces_benchmarking_conditions"],
        caps=caps,
        estimates=estimates,
    )


def load(root, path):
    """The plan at `path`, which is inside the checkout's `plans/` folder and dated."""
    root = Path(root).resolve()
    where = Path(path)
    resolved = (where if where.is_absolute() else Path.cwd() / where).resolve()
    try:
        relative = PurePosixPath(resolved.relative_to(root).as_posix())
    except ValueError:
        raise PlanRefused(f"{path} is not inside the harness checkout") from None
    if len(relative.parts) != 2 or relative.parts[0] != PLANS or not _NAME.fullmatch(relative.name):
        raise PlanRefused(
            f"{relative} is not a plan: plans are dated files, {PLANS}/<YYYY-MM-DD>-<slug>.toml"
        )
    if not resolved.is_file():
        raise PlanRefused(f"{relative} does not exist")
    data = resolved.read_bytes()
    try:
        table = tomllib.loads(data.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as fault:
        raise PlanRefused(f"{relative} is not a TOML file: {fault}") from None
    _require(table, FIELDS, str(relative))
    for field in ("scenario", "benchmark"):
        if not isinstance(table[field], str) or not _SEGMENT.fullmatch(table[field]):
            raise PlanRefused(f"{relative}: {field} is not a name")
    if not isinstance(table["require_committed_freeze"], bool):
        raise PlanRefused(f"{relative}: require_committed_freeze is not true or false")
    if table["method_hosts"] not in METHOD_HOSTS:
        raise PlanRefused(f"{relative}: method_hosts is not one of {METHOD_HOSTS}")
    entries = table["entries"]
    if not isinstance(entries, list) or not entries:
        raise PlanRefused(f"{relative}: no [[entries]]")
    return Plan(
        path=str(relative),
        hash=canon.content_hash(data),
        scenario=table["scenario"],
        benchmark=table["benchmark"],
        rungs=_names(table["rungs"], f"{relative}: rungs", _SEGMENT),
        variants=_names(table["variants"], f"{relative}: variants", _SEGMENT),
        require_committed_freeze=table["require_committed_freeze"],
        method_hosts=table["method_hosts"],
        longest_wait_minutes=_positive(table, "longest_wait_minutes", str(relative), int),
        poll_seconds=_positive(table, "poll_seconds", str(relative), int),
        environment_build=_numbers(
            table["environment_build"],
            BUILD_FIELDS,
            ("processes", "minutes"),
            f"{relative}: environment_build",
        ),
        entries=tuple(
            _entry(entry, f"{relative}: entries[{index}]") for index, entry in enumerate(entries)
        ),
    )


@dataclass(frozen=True)
class Point:
    """One thing a plan asks for: a roster entry on one corpus, at one grain."""

    plan_entry: PlanEntry
    adapter: object
    corpus: Corpus
    grain: str
    coordinates: coords.Coordinates  # of its test read
    conditions: dict
    digest: str
    route: str
    label: str
    reason: str
    supersedes: dict  # {split: the hash of the entry a re-run's entry supersedes there, or None}

    @property
    def name(self):
        """The point's name in a run: its place, read as a path."""
        c = self.coordinates
        return (
            f"{coords.entry_slug(c.entry)}/{c.rung}/{c.variant}/{self.grain}/"
            f"{self.digest}/seed={c.seed}"
        )

    @property
    def entry(self):
        return self.adapter.entry(self.plan_entry.entry)

    def candidates(self):
        """Every combination of the swept settings' values, in the plan's order; one empty
        combination where nothing is swept."""
        names = sorted(self.plan_entry.sweep)
        return [
            dict(zip(names, values, strict=True))
            for values in itertools.product(*(self.plan_entry.sweep[name] for name in names))
        ]

    def listed(self):
        """What the rule chooses among: each swept setting's values, and the cut's."""
        listed = {name: list(values) for name, values in self.plan_entry.sweep.items()}
        if self.plan_entry.cut is not None:
            listed[selection.CUT] = list(self.plan_entry.cut["values"])
        return listed


@dataclass(frozen=True)
class Resolution:
    plan: Plan
    pin: object
    method_hosts: str  # as resolved: a plan that requires committed freezes is split
    points: tuple

    def labelled(self, *labels):
        return [point for point in self.points if point.label in labels]


def _check_entry(plan, plan_entry, adapter, scenario, where):
    """Everything about a plan's entry that needs its adapter's declaration."""
    entry = adapter.entry(plan_entry.entry)
    if entry.scenario != plan.scenario:
        raise PlanRefused(
            f"{where}: is an entry of scenario {entry.scenario}, the plan is for {plan.scenario}"
        )
    if plan_entry.adapter_version != adapter.version:
        raise PlanRefused(
            f"{where}: the plan names version {plan_entry.adapter_version} of adapter "
            f"{adapter.name}, and this checkout holds version {adapter.version}"
        )
    if adapter.fetch:
        raise PlanRefused(
            f"{where}: adapter {adapter.name} declares files to fetch before it runs; that is "
            "not built yet"
        )
    for grain in plan_entry.grains:
        if grain not in scenario.GRAINS:
            raise PlanRefused(f"{where}: grain {grain!r} is not one of {scenario.GRAINS}")
    if plan_entry.data != conditions.WHOLE:
        raise PlanRefused(
            f"{where}: a share of the corpus is not built yet; data is {conditions.WHOLE!r}"
        )
    places = {"fixed": plan_entry.fixed, "sweep": plan_entry.sweep, "entry": entry.bound}
    seen = {}
    for place, names in places.items():
        for name in sorted(names):
            if name not in adapter.settings:
                raise PlanRefused(
                    f"{where}: setting {name!r} is not one adapter {adapter.name} declares "
                    f"({sorted(adapter.settings)})"
                )
            if name in seen:
                raise PlanRefused(
                    f"{where}: setting {name!r} is given by the plan's {seen[name]} and by "
                    f"{'the roster entry' if place == 'entry' else 'its ' + place}"
                )
            seen[name] = place
    for name in sorted(adapter.settings):
        if name not in seen:
            raise PlanRefused(
                f"{where}: setting {name!r}, which adapter {adapter.name} declares, is neither "
                "fixed by the plan nor covered by its sweep; a test read is not run until the "
                "plan states the rule for every choice"
            )
    for name, values in plan_entry.sweep.items():
        kind = adapter.settings[name]
        coerced = [canon.coerce(value, kind, f"{where}: sweep.{name}") for value in values]
        if len({canon.canonical(value) for value in coerced}) != len(coerced):
            raise PlanRefused(f"{where}: sweep.{name} lists a value twice")
        plan_entry.sweep[name] = coerced
    if entry.emits == "scores" and plan_entry.cut is None:
        raise PlanRefused(
            f"{where}: emits scores, and the plan states no rule for the cut; a test read is "
            "not run until the plan states the rule for every choice"
        )
    if entry.emits != "scores" and plan_entry.cut is not None:
        raise PlanRefused(f"{where}: emits a graph, which has no cut; cut is {NONE!r}")
    chooses = bool(plan_entry.sweep) or plan_entry.cut is not None
    if chooses and plan_entry.select is None:
        raise PlanRefused(
            f"{where}: the plan sweeps a setting or the cut and states no rule that picks the "
            "winner (select)"
        )
    if not chooses and plan_entry.select is not None:
        raise PlanRefused(f"{where}: nothing is swept, so there is nothing to select")
    if plan_entry.select is not None:
        chosen = plan_entry.select
        if chosen["object"] not in scenario.objects(entry.emits):
            raise PlanRefused(
                f"{where}: select.object {chosen['object']!r} is not a scored object of this "
                f"entry {list(scenario.objects(entry.emits))}"
            )
        if chosen["metric"] not in scenario.METRICS:
            raise PlanRefused(
                f"{where}: select.metric {chosen['metric']!r} is not one of {list(scenario.METRICS)}"
            )
        listed = dict(plan_entry.sweep)
        if plan_entry.cut is not None:
            listed[selection.CUT] = plan_entry.cut["values"]
        selection.check_ties(chosen["ties"], listed, f"{where}: select")
    if plan_entry.adapter_version in plan_entry.rerun_versions:
        raise PlanRefused(
            f"{where}: rerun.versions names the plan's own adapter version; a re-run of a "
            "result of that version is declared by the entry's hash (rerun.entries)"
        )
    return entry


def _landed(root, coordinates, digest):
    """The current entry of each split folder of a point, `{split: entry or None}`. Split
    `val` holds only a point that stopped before a freeze could be written."""
    validation = coords.Coordinates(**{**coordinates.as_document(), "split": "val"})
    return {
        "test": chains.current(root, coordinates, digest),
        "val": chains.current(root, validation, digest),
    }


# what `reuse` says of a landed entry that records a point not run
NOT_RUN_AND_NOT_RUN_AGAIN = (
    "records that the point was not run; it is not run again unless a plan declares the "
    "re-run by the entry's hash (rerun.entries)"
)


def _records_not_run(entry):
    """Whether a landed entry is a record of a point that was not run: every score says so."""
    scores = entry.scores
    return bool(scores) and all(
        isinstance(score, dict) and "not_run" in score for score in scores.values()
    )


def declares(plan_entry, landed):
    """Whether a plan's entry declares the re-run of a landed entry: by its content hash,
    or by the adapter version it came from."""
    return (
        landed.hash in plan_entry.rerun_entries
        or landed.versions["adapter_version"] in plan_entry.rerun_versions
    )


def _declared_under(root, entry, state):
    """Whether the plan a landed entry names declares the re-run of `state`: the entry is
    then what an attempt at that re-run left. A plan that is no longer in `plans/` as the
    entry names it is asked nothing."""
    named = entry.plan
    if not isinstance(named, dict):
        return False
    try:
        plan = load(root, Path(root) / named["path"])
    except PlanRefused:
        return False
    return plan.hash == named["hash"] and any(
        found.entry == state.coordinates.entry and declares(found, state) for found in plan.entries
    )


def tried_before(root, plan, state, at_validation):
    """What the reason of a `rerun` label adds where the re-run was tried before and failed
    at validation. `state` is the point's state and `at_validation` the entries of its
    `val` folder, oldest first.

    A declared re-run of a scored point that fails at validation lands a record at split
    `val` and leaves the scored `test` entry the point's state, so the plan that named that
    entry labels the point `rerun` again each time it is resolved. The records such
    attempts left are those whose own plan declares the re-run of the state; a record of a
    point not run that was there before the scored entry is none of them."""
    if state.coordinates.split != "test":
        return ""
    this = {"path": plan.path, "hash": plan.hash}
    attempts = [entry for entry in at_validation if _declared_under(root, entry, state)]
    if not attempts:
        return ""
    last = attempts[-1]
    why = sorted({score["not_run"] for score in last.scores.values() if "not_run" in score})
    mine = sum(entry.plan == this for entry in attempts)
    times = "once" if len(attempts) == 1 else f"{len(attempts)} times"
    return (
        f"; the re-run was tried {times} before and failed at validation ({mine} under this "
        f"plan), last recorded in {last.file_name}: {'; '.join(why)}. The scored entry is "
        "still the point's state, so the re-run is tried again"
    )


def _label(plan_entry, current):
    """A point's label, why, and what a re-run of it supersedes. A point's state is its
    current `test` entry where there is one and its current `val` entry otherwise. Each
    entry a re-run writes supersedes the current entry of its own split folder; no link is
    made across split folders."""
    nothing = {split: None for split in current}
    landed = current["test"] if current["test"] is not None else current["val"]
    if landed is None:
        return RUN, "nothing has landed at these coordinates", nothing
    version = landed.versions["adapter_version"]
    what = f"{landed.file_name} (adapter version {version})"
    if declares(plan_entry, landed):
        supersedes = {
            split: None if entry is None else entry.hash for split, entry in current.items()
        }
        return RERUN, f"{what} has landed and the plan declares the re-run", supersedes
    if version == plan_entry.adapter_version:
        if _records_not_run(landed):
            return REUSE, f"{what} {NOT_RUN_AND_NOT_RUN_AGAIN}", nothing
        return REUSE, f"{what} has landed and is reused", nothing
    if version > plan_entry.adapter_version:
        return REFUSE, f"{what} has landed, from a later adapter version than the plan's", nothing
    return (
        NEEDS_DECLARED_RERUN,
        f"{what} has landed, from another adapter version; the plan declares no re-run",
        nothing,
    )


def resolve(root, plan):
    """The plan's points, each with its label and its route. Refuses a plan that cannot be
    run as written, naming what is wrong."""
    scenario = scenarios.of(plan.scenario)
    if plan.benchmark not in scenario.BENCHMARKS:
        raise PlanRefused(
            f"{plan.path}: scenario {plan.scenario} is not scored on benchmark version "
            f"{plan.benchmark!r}; it supports {list(scenario.BENCHMARKS)}"
        )
    pin = pins.pin(root, plan.benchmark)
    adapters = declare.every(root)
    points, benchmarked = [], {}
    for index, plan_entry in enumerate(plan.entries):
        where = f"{plan.path}: entries[{index}] ({plan_entry.entry})"
        adapter = next(
            (a for a in adapters.values() if any(e.name == plan_entry.entry for e in a.entries)),
            None,
        )
        if adapter is None:
            raise PlanRefused(f"{where}: no adapter of this checkout registers that entry")
        _check_entry(plan, plan_entry, adapter, scenario, where)
        route = ROUTE_A if plan_entry.sweep or plan_entry.cut is not None else ROUTE_B
        for rung, variant, grain, seed in itertools.product(
            plan.rungs, plan.variants, plan_entry.grains, plan_entry.seeds
        ):
            entry_conditions = conditions.build(
                plan_entry.fixed, adapter.settings, grain, plan_entry.data
            )
            digest = conditions.digest(entry_conditions)
            coordinates = coords.Coordinates(
                plan.scenario, plan_entry.entry, plan.benchmark, rung, variant, seed, "test"
            )
            if plan_entry.mode == BENCHMARK:
                block = declared.Block(
                    plan.scenario, plan.benchmark, rung, variant, grain, plan_entry.entry
                )
                if benchmarked.setdefault(block, digest) != digest:
                    raise PlanRefused(
                        f"{where}: the plan names two sets of conditions for {block.named()}; "
                        "a block has one set of benchmarking conditions per entry"
                    )
                current = declared.current(root, block)
                if (
                    current is not None
                    and current[1]["conditions_digest"] != digest
                    and not plan_entry.replaces_benchmarking_conditions
                ):
                    raise PlanRefused(
                        f"{where}: the benchmarking conditions of {block.named()} are "
                        f"{current[1]['conditions_digest']}, and the plan names {digest} without "
                        "declaring that it replaces them (replaces_benchmarking_conditions)"
                    )
            landed = _landed(root, coordinates, digest)
            label, reason, supersedes = _label(plan_entry, landed)
            if label == RERUN and landed["test"] is not None and landed["val"] is not None:
                validation = coords.Coordinates(**{**coordinates.as_document(), "split": "val"})
                reason += tried_before(
                    root, plan, landed["test"], chains.ordered(root, validation, digest)
                )
            points.append(
                Point(
                    plan_entry=plan_entry,
                    adapter=adapter,
                    corpus=Corpus(pin.dataset, rung, variant, seed),
                    grain=grain,
                    coordinates=coordinates,
                    conditions=entry_conditions,
                    digest=digest,
                    route=route,
                    label=label,
                    reason=reason,
                    supersedes=supersedes,
                )
            )
    names = [point.name for point in points]
    if len(set(names)) != len(names):
        raise PlanRefused(f"{plan.path}: two of its entries name the same point")
    method_hosts = SPLIT if plan.require_committed_freeze else plan.method_hosts
    return Resolution(plan=plan, pin=pin, method_hosts=method_hosts, points=tuple(points))
