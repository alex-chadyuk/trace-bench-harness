"""Benchmark versions the harness can score against: `benchmarks/pins.toml`.

The file is read and checked by hand, so that a faulty table is refused with the name of the
first field that is missing or wrong.

A version has a scoring environment of its own, and a scenario is scored there unless the
table gives the scenario an environment of its own for that version (owner's ruling,
2026-12-06). Such an environment holds the same benchmark at the same commit and differs in
its interpreter: a landed score is scored again under the Python minor version it was
computed with, because the language's own arithmetic differs between minor versions (the
built-in sum is compensated from 3.12 on).
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ..errors import Refusal

PINS_FILE = Path("benchmarks") / "pins.toml"

# Every field of a version's table, in the order a missing one is reported.
TEXT_FIELDS = (
    "distribution",
    "module",
    "repository",
    "commit",
    "environment",
    "python",
    "dataset",
    "dataset_revision",
    "headline",
)
FIELDS = (*TEXT_FIELDS, "equivalent_commits", "programs", "scenario_environments")
# Every field of a scenario's own environment.
OWN_FIELDS = ("environment", "python")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_MINOR = re.compile(r"[0-9]+\.[0-9]+")


class PinRefused(Refusal):
    """The pin table is faulty, or names no such version or scenario."""


@dataclass(frozen=True)
class Environment:
    """One scoring environment of a benchmark version: the version's own, or the one a
    scenario is scored in where the table gives it another."""

    name: str  # the conda environment's name
    python: str  # its interpreter's minor version, e.g. 3.12
    recipe: Path  # the folder of its recipe, relative to the harness checkout
    pin: Pin


@dataclass(frozen=True)
class Pin:
    version: str
    distribution: str
    module: str
    repository: str
    commit: str
    environment: str
    python: str
    dataset: str
    dataset_revision: str
    headline: str
    equivalent_commits: tuple
    programs: dict
    scenario_environments: dict

    @property
    def folder(self):
        """The version's folder, relative to the harness checkout."""
        return Path("benchmarks") / self.version

    @property
    def own(self):
        """The version's own scoring environment."""
        return Environment(self.environment, self.python, self.folder, self)

    def scored_in(self, scenario):
        """The environment a scenario is scored in: the scenario's own for this version
        where the table names one, the version's otherwise."""
        self.program(scenario)  # a scenario the version has no program for is refused
        given = self.scenario_environments.get(scenario)
        if given is None:
            return self.own
        name = given["environment"]
        return Environment(name, given["python"], self.folder / name, self)

    def environments(self):
        """Every scoring environment of the version, each once: its own first."""
        found = {self.environment: self.own}
        for scenario in sorted(self.scenario_environments):
            environment = self.scored_in(scenario)
            found.setdefault(environment.name, environment)
        return list(found.values())

    def program(self, scenario):
        """The scoring program of a scenario, relative to the harness checkout."""
        if scenario not in self.programs:
            raise PinRefused(
                f"benchmark {self.version} has no scoring program for scenario {scenario!r}; "
                f"it has {sorted(self.programs)}"
            )
        return Path(self.programs[scenario])


def _pin(version, table, where):
    if not isinstance(table, dict):
        raise PinRefused(f"{where}: versions.{version!r} is not a table")
    for field in FIELDS:
        if field not in table:
            raise PinRefused(f"{where}: versions.{version!r} is missing {field!r}")
    unknown = sorted(set(table) - set(FIELDS))
    if unknown:
        raise PinRefused(f"{where}: versions.{version!r} has unknown field(s) {unknown}")
    for field in TEXT_FIELDS:
        if not isinstance(table[field], str) or not table[field]:
            raise PinRefused(f"{where}: versions.{version!r}.{field} is not a non-empty string")
    commits = table["equivalent_commits"]
    if not isinstance(commits, list):
        raise PinRefused(f"{where}: versions.{version!r}.equivalent_commits is not a list")
    for commit in (table["commit"], *commits):
        if not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
            raise PinRefused(
                f"{where}: versions.{version!r} names {commit!r}, which is not a full commit hash"
            )
    programs = table["programs"]
    if not isinstance(programs, dict) or not programs:
        raise PinRefused(f"{where}: versions.{version!r}.programs names no scoring program")
    for scenario, path in programs.items():
        if not isinstance(path, str) or not path:
            raise PinRefused(f"{where}: versions.{version!r}.programs.{scenario} is not a path")
    if not _MINOR.fullmatch(table["python"]):
        raise PinRefused(
            f"{where}: versions.{version!r}.python is {table['python']!r}, which is not a "
            "minor version of Python such as 3.11"
        )
    return Pin(
        version=version,
        equivalent_commits=tuple(commits),
        programs=dict(programs),
        scenario_environments=_scenario_environments(version, table, where),
        **{field: table[field] for field in TEXT_FIELDS},
    )


def _scenario_environments(version, table, where):
    """The scenarios of a version that are scored in an environment of their own, by
    scenario. The table may be empty. An environment two scenarios name is one environment,
    so they must state one interpreter for it; and none may take the version's own name,
    which would say that the scenario has an environment of its own and give it none."""
    given = table["scenario_environments"]
    what = f"{where}: versions.{version!r}.scenario_environments"
    if not isinstance(given, dict):
        raise PinRefused(f"{what} is not a table")
    found, interpreters = {}, {}
    for scenario, own in given.items():
        if scenario not in table["programs"]:
            raise PinRefused(
                f"{what} names scenario {scenario!r}, which the version has no scoring "
                f"program for; it has {sorted(table['programs'])}"
            )
        if not isinstance(own, dict):
            raise PinRefused(f"{what}.{scenario} is not a table")
        for field in OWN_FIELDS:
            if field not in own:
                raise PinRefused(f"{what}.{scenario} is missing {field!r}")
            if not isinstance(own[field], str) or not own[field]:
                raise PinRefused(f"{what}.{scenario}.{field} is not a non-empty string")
        unknown = sorted(set(own) - set(OWN_FIELDS))
        if unknown:
            raise PinRefused(f"{what}.{scenario} has unknown field(s) {unknown}")
        if not _MINOR.fullmatch(own["python"]):
            raise PinRefused(
                f"{what}.{scenario}.python is {own['python']!r}, which is not a minor "
                "version of Python such as 3.12"
            )
        if own["environment"] == table["environment"]:
            raise PinRefused(
                f"{what}.{scenario} names the version's own environment, "
                f"{own['environment']}; a scenario scored there is not listed"
            )
        stated = interpreters.setdefault(own["environment"], own["python"])
        if stated != own["python"]:
            raise PinRefused(
                f"{what}: environment {own['environment']} is given Python {stated} and "
                f"Python {own['python']}"
            )
        found[scenario] = {field: own[field] for field in OWN_FIELDS}
    return found


def load(root):
    """Every pinned version of the harness checkout at `root`, by version."""
    where = Path(root) / PINS_FILE
    with open(where, "rb") as handle:
        document = tomllib.load(handle)
    versions = document.get("versions")
    if not isinstance(versions, dict) or not versions:
        raise PinRefused(f"{where}: no [versions] table")
    return {version: _pin(version, table, where) for version, table in versions.items()}


def pin(root, version):
    """The pin of one benchmark version."""
    pins = load(root)
    if version not in pins:
        raise PinRefused(
            f"benchmark version {version!r} is not pinned in {PINS_FILE}; it pins {sorted(pins)}"
        )
    return pins[version]
