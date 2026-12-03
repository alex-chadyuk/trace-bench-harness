"""Benchmark versions the harness can score against: `benchmarks/pins.toml`.

The file is read and checked by hand, so that a faulty table is refused with the name of the
first field that is missing or wrong.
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
    "dataset",
    "dataset_revision",
    "headline",
)
FIELDS = (*TEXT_FIELDS, "equivalent_commits", "programs")
_COMMIT = re.compile(r"[0-9a-f]{40}")


class PinRefused(Refusal):
    """The pin table is faulty, or names no such version or scenario."""


@dataclass(frozen=True)
class Pin:
    version: str
    distribution: str
    module: str
    repository: str
    commit: str
    environment: str
    dataset: str
    dataset_revision: str
    headline: str
    equivalent_commits: tuple
    programs: dict

    @property
    def folder(self):
        """The version's folder, relative to the harness checkout."""
        return Path("benchmarks") / self.version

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
    return Pin(
        version=version,
        equivalent_commits=tuple(commits),
        programs=dict(programs),
        **{field: table[field] for field in TEXT_FIELDS},
    )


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
