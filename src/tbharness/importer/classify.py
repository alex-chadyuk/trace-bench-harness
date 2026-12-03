"""The classification of the earlier harness's arguments.

`imports/<import>/classification.toml` says, for every argument of every command the
earlier harness recorded, what it is to this harness:

    setting      a fixed setting of the algorithm. Version 0 keeps it, under this name, in
                 the entry's conditions
    chosen       a setting whose value at the test read was chosen on validation. Kept,
                 under this name, among the freeze's chosen values
    cut          the cut, or what names it. Kept in the freeze
    freeze       names the freeze record
    sweep        the values a validation sweep ran over. Not carried by an entry
    coordinate   names the corpus or the split: rung, variant, seed, dataset revision
    grain        the grain, which is one of an entry's conditions
    entry        names the roster entry, the cell or the scored object
    scoring      an argument of a score-side command. Not carried: the score names its file
    provenance   names an earlier record or file. Carried as a source record where the file
                 is tracked in the tag; dropped otherwise
    place        where the step ran: the replica's name
    mechanics    how the run was carried out: folders, interpreters, devices, workers,
                 profiles, ledgers. Dropped

The table lists arguments by name, `[arguments]`, for every command that takes one of that
name, and by command where a command differs, `[commands."<scenario>.<command>"]`.

The import fails closed (plan D7). `check` refuses, naming it: an argument found in the
tag's records that the table does not classify; a row of the table that no record matches,
so that the table holds nothing unreviewed and nothing dead; and a value that would be kept
in an entry and holds a local path or a private identifier.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from .. import hygiene
from . import index as indexing
from .source import IMPORTS, ImportRefused

FILE = "classification.toml"
CLASSES = (
    "setting",
    "chosen",
    "cut",
    "freeze",
    "sweep",
    "coordinate",
    "grain",
    "entry",
    "scoring",
    "provenance",
    "place",
    "mechanics",
)
KEPT = ("setting", "chosen")  # classes whose values an entry carries as they were given
FIELDS = ("arguments", "commands", "review")
# A value kept in an entry is a number, a name or a list of them. Something that reads as a
# place on a disk is not: an absolute path, a path that climbs, a home folder, or a file.
_PATH = re.compile(r"^(/|~|\.\.?/)|/\.\./|\.(json|npz|pt|safetensors|toml|ya?ml|parquet|py)$")


def load(root, name):
    """The classification of the import called `name`, as
    `{"arguments": {name: class}, "commands": {"<scenario>.<command>": {name: class}},
    "review": [...]}`. Refused if it names a class that is not one."""
    where = Path(root) / IMPORTS / name / FILE
    if not where.is_file():
        raise ImportRefused(f"{where} does not exist")
    with open(where, "rb") as handle:
        table = tomllib.load(handle)
    for field in FIELDS:
        if field not in table:
            raise ImportRefused(f"{where}: {field!r} is missing")
    unknown = sorted(set(table) - set(FIELDS))
    if unknown:
        raise ImportRefused(f"{where}: unknown field(s) {unknown}")
    tables = [("arguments", table["arguments"])]
    tables += [(f"commands.{key}", rows) for key, rows in sorted(table["commands"].items())]
    for label, rows in tables:
        if not isinstance(rows, dict):
            raise ImportRefused(f"{where}: {label} is not a table")
        for argument, kind in rows.items():
            if kind not in CLASSES:
                raise ImportRefused(
                    f"{where}: {label}.{argument} is {kind!r}, which is not one of {CLASSES}"
                )
    if not isinstance(table["review"], list):
        raise ImportRefused(f"{where}: review is not a list")
    return table


def class_of(table, scenario, command, argument):
    """The class of one argument of one command, or None if the table does not say."""
    by_command = table["commands"].get(f"{scenario}.{command}", {})
    if argument in by_command:
        return by_command[argument]
    return table["arguments"].get(argument)


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)


def value_fault(value):
    """Why a value may not be kept in an entry, or None."""
    for text in _strings(value):
        private = hygiene.identifier_offences(text)
        if private:
            return f"holds a private identifier ({private[0][1]})"
        if _PATH.search(text):
            return "reads as a path"
    return None


def check(table, index, trees):
    """Refuse a classification that does not cover an index exactly, or under which a kept
    value would carry a path or a private identifier. `trees` are the exported trees the
    index was built from. Returns `{class: the number of (command, argument) rows in it}`."""
    found = indexing.arguments(index)
    counts = dict.fromkeys(CLASSES, 0)
    for scenario, command, argument in found:
        kind = class_of(table, scenario, command, argument)
        if kind is None:
            raise ImportRefused(
                f"argument {argument!r} of the {scenario} command {command!r} is not "
                "classified; the import stops at an argument its table does not name"
            )
        counts[kind] += 1
        if kind in KEPT:
            for value in indexing.values(trees, scenario, command, argument):
                fault = value_fault(value)
                if fault:
                    raise ImportRefused(
                        f"argument {argument!r} of the {scenario} command {command!r} is "
                        f"classified {kind!r} and a value of it {fault}; a kept value is "
                        "never a place on a disk"
                    )
    names = {argument for _, _, argument in found}
    for argument in sorted(table["arguments"]):
        if argument not in names:
            raise ImportRefused(
                f"the table classifies {argument!r}, which no record of the tag carries"
            )
    present = set(found)
    for key in sorted(table["commands"]):
        scenario, _, command = key.partition(".")
        for argument in sorted(table["commands"][key]):
            if (scenario, command, argument) not in present:
                raise ImportRefused(
                    f"the table classifies {argument!r} of {key}, which no record of the "
                    "tag carries"
                )
            if table["arguments"].get(argument) == table["commands"][key][argument]:
                raise ImportRefused(
                    f"the table classifies {argument!r} of {key} as it does by name; a row "
                    "by command is for a command that differs"
                )
    return counts
