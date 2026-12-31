"""The rows of a comparison table, and what a cell may show.

A comparison table is of one scenario, benchmark version and rung. It has one block per
variant and grain, and in a block one row for every roster entry that has benchmarking
conditions there, at those conditions (PRD, Output 2). So the rows are read from the
declarations under `record/_declared/`, never from what happens to have landed: an entry
with no declared conditions for a block has no row in it, and an entry with declared
conditions and nothing landed has its row all the same.

A row's results are the current `test` entries at its conditions, one a seed. A seed whose
current entry records a point that was not run has no value and counts as no seed; the row
keeps the reason.

A cell is one row under one axis of one scored object. What it may show is decided here, in
one place, for every table:

- five seeds or more, all of one algorithm version: the five-seed summary (`summary`);
- fewer than five: no number, and how many seeds there are (Non-Negotiable 7; acceptance
  scenario 17);
- seeds of more than one algorithm version: no mean, and why (acceptance scenario 29). This
  is asked first, so such a cell never shows a number however many seeds it has.

The values of a cell are summarised in the order of their seeds: the mean of a float array
can differ in its last digit with the order of the values.

A row hands its entries on as the readers gave them, so a field that an entry's format did
not carry is still `NOT_RECORDED` when a table comes to print it (acceptance scenario 35).
Nothing here renders, sorts by a metric or compares two rows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .. import coords, summary
from ..errors import Refusal
from ..record import chains, declared
from ..scenarios import base

_SEED_FOLDER = re.compile(r"seed=(0|[1-9]\d*)")
TEST = base.TEST
NOT_RUN = "not_run"  # what a score of a point that was not run holds, with the reason


class ReportRefused(Refusal):
    """A table, a row or a cell that the record does not support was asked for."""


@dataclass(frozen=True)
class Table:
    """One comparison table: a scenario at a benchmark version on a rung."""

    scenario: str
    benchmark: str
    rung: str

    @property
    def folder(self):
        """Where the declarations of this table's blocks are kept."""
        return declared.FOLDER / self.scenario / self.benchmark / self.rung

    def named(self):
        return f"{self.scenario} · {self.benchmark} · {self.rung}"


@dataclass(frozen=True)
class Row:
    """One roster entry in one block, at its benchmarking conditions."""

    block: declared.Block
    conditions: dict
    digest: str
    declaration: str  # the content hash of the declaration the row is read at
    source: dict  # what declared the conditions: a plan, or the import
    seeds: dict  # {seed: Entry}: the current test entry of every seed that has one

    def named(self):
        return f"{self.block.named()} at {self.digest}"

    def results(self):
        """`{seed: Entry}` for the seeds that hold a scored result."""
        return {seed: entry for seed, entry in self.seeds.items() if not _not_run(entry)}

    def not_run(self):
        """`{seed: reason}` for the seeds whose current entry records a point not run."""
        return {
            seed: sorted({score[NOT_RUN] for score in entry.scores.values()})
            for seed, entry in self.seeds.items()
            if _not_run(entry)
        }

    def versions(self):
        """The algorithm versions the row's results carry, in order."""
        return sorted({entry.versions["adapter_version"] for entry in self.results().values()})

    def scored_objects(self):
        """Every scored object a result of the row holds, in order."""
        return sorted({name for entry in self.results().values() for name in entry.scores})

    def values(self, scored_object, axis):
        """`{seed: value}` of one axis of one scored object, for the seeds that hold a
        result. `axis` is a dotted path into the scoring call's output (`directed.f1`).
        Refused where no result of the row holds that scored object: a table is of one
        scenario, and a number of another scenario's object has no place in it."""
        results = self.results()
        if results and scored_object not in self.scored_objects():
            raise ReportRefused(
                f"{self.named()} holds no scored object {scored_object!r}: its results hold "
                f"{self.scored_objects()}, and a number of another scenario's scored object "
                "is in no column, row or aggregate with them"
            )
        found = {}
        for seed, entry in sorted(results.items()):
            if scored_object not in entry.scores:
                raise ReportRefused(
                    f"{self.named()}: seed {seed} holds no scored object {scored_object!r}"
                )
            what = f"{self.named()}, seed {seed}, {scored_object}"
            try:
                found[seed] = base.number_at(entry.scores[scored_object]["output"], axis, what)
            except KeyError as fault:
                raise ReportRefused(str(fault.args[0])) from None
        return found


@dataclass(frozen=True)
class Cell:
    """What one cell may show. `summary` is the five-seed summary, or None with `why`."""

    n_seeds: int
    versions: tuple
    summary: object
    why: object


def _not_run(entry):
    return bool(entry.scores) and all(NOT_RUN in score for score in entry.scores.values())


def tables(root):
    """Every table that has a declared row, in order: the scenarios, benchmark versions and
    rungs under which benchmarking conditions are declared."""
    top = Path(root) / declared.FOLDER
    found = []
    for rung in sorted(top.glob("*/*/*")) if top.is_dir() else []:
        if rung.is_dir():
            found.append(Table(*rung.relative_to(top).parts))
    return found


def _seeds(root, block, digest):
    """`{seed: its current test entry}` at one roster entry's conditions."""
    like = coords.Coordinates(
        block.scenario, block.entry, block.benchmark, block.rung, block.variant, 0, TEST
    )
    point = Path(root) / coords.point_folder(like, digest)
    found = {}
    for folder in sorted(point.glob("seed=*")) if point.is_dir() else []:
        matched = _SEED_FOLDER.fullmatch(folder.name)
        if not matched or not (folder / TEST).is_dir():
            continue
        seed = int(matched.group(1))
        coordinates = coords.Coordinates(
            block.scenario, block.entry, block.benchmark, block.rung, block.variant, seed, TEST
        )
        entry = chains.current(root, coordinates, digest)
        if entry is not None:
            found[seed] = entry
    return found


def rows(root, table):
    """The rows of one table: `[((variant, grain), [Row, ...]), ...]`, the blocks in order
    and in each the roster entries in order of name."""
    top = Path(root) / table.folder
    blocks = {}
    for folder in sorted(top.glob("*/*/*")) if top.is_dir() else []:
        if not folder.is_dir():
            continue
        variant, grain, slug = folder.relative_to(top).parts
        block = declared.Block(
            table.scenario,
            table.benchmark,
            table.rung,
            variant,
            grain,
            coords.entry_of_slug(slug),
        )
        head = declared.current(root, block)
        if head is None:
            continue
        name, document = head
        if document["conditions"]["grain"] != grain:
            raise ReportRefused(
                f"{block.named()}: its declared conditions are at the grain "
                f"{document['conditions']['grain']!r}, not the block's"
            )
        digest = document["conditions_digest"]
        row = Row(
            block,
            document["conditions"],
            digest,
            name,
            document["source"],
            _seeds(root, block, digest),
        )
        blocks.setdefault((variant, grain), []).append(row)
    return [
        (key, sorted(found, key=lambda row: row.block.entry))
        for key, found in sorted(blocks.items())
    ]


def cell(row, scored_object, axis):
    """What the cell of one row under one axis of one scored object may show."""
    values = row.values(scored_object, axis)
    versions = tuple(sorted({row.seeds[seed].versions["adapter_version"] for seed in values}))
    if len(versions) > 1:
        return Cell(
            len(values),
            versions,
            None,
            "its seeds came from algorithm versions "
            + " and ".join(str(version) for version in versions)
            + ", so no mean is shown",
        )
    if len(values) < summary.MIN_SEEDS:
        return Cell(
            len(values),
            versions,
            None,
            f"{len(values)} of the {summary.MIN_SEEDS} seeds a published number needs",
        )
    return Cell(len(values), versions, summary.five_seed_summary(list(values.values())), None)
