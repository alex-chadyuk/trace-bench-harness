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
    fixed        changes the result and has one value in every record of its command: a
                 fact of version 0, stated under `[fixed]`. In no entry's conditions; an
                 entry that depends on it names it in its unscored block
    entry        names the roster entry, the cell or the scored object
    scoring      an argument of a score-side command. Not carried: the score names its file
    provenance   names an earlier record or file. Carried as a source record where the file
                 is tracked in the tag; dropped otherwise
    place        where the step ran: the replica's name
    mechanics    how the run was carried out: folders, interpreters, devices, workers,
                 profiles, ledgers. Dropped

The table lists arguments by name, `[arguments]`, for every command that takes one of that
name, and by command where a command differs, `[commands."<scenario>.<command>"]`.

`[validation]` holds one list, `differs`: the settings that a cell's validation read was
given another value of than its test read. The test read's value is the setting, and the
validation read's value is kept in the entry's freeze. A setting that differs between the
two reads and is not in the list keeps the import from passing.

`[fixed]` holds, for each command, the one value of every argument that is classified
`fixed` there. A record of the tag that holds another value, or does not carry the argument,
stops the import. An argument is `fixed` for a command, never by name alone.

`[[review]]` items are the owner's: each names arguments and says what a reading of the
earlier source `found`, then either what was `ruled` or the `question` still open, with what
is `proposed` for it.

The import fails closed (plan D7). `check` refuses, naming it: an argument found in the
tag's records that the table does not classify; a row of the table that no record matches,
so that the table holds nothing unreviewed and nothing dead; a value that would be kept in an
entry and holds a local path or a private identifier; and a record whose value of a `fixed`
argument is not the one the table states.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from .. import canon, hygiene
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
    "fixed",
    "entry",
    "scoring",
    "provenance",
    "place",
    "mechanics",
)
KEPT = ("setting", "chosen")  # classes whose values an entry carries as they were given
FIXED = "fixed"
FIELDS = ("arguments", "commands", "validation", FIXED, "review")
REVIEW_FIELDS = ("arguments", "found", "question", "proposed", "ruled")
# A value kept in an entry is a number, a name or a list of them. Something that reads as a
# place on a disk is not: anything with a path separator in it, a home folder, or a file.
_PATH = re.compile(r"[/\\]|^~|\.(json|npz|pt|safetensors|toml|ya?ml|parquet|py)$")


def load(root, name):
    """The classification of the import called `name`, as
    `{"arguments": {name: class}, "commands": {"<scenario>.<command>": {name: class}},
    "validation": {"differs": [name]}, "fixed": {"<scenario>.<command>": {name: value}},
    "review": [...]}`. Refused if it names a class that is not one, classifies an argument
    `fixed` without stating its value (or states a value for one that is not), or holds a
    review item that is neither ruled nor open."""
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
    validation = table["validation"]
    if (
        not isinstance(validation, dict)
        or set(validation) != {"differs"}
        or not isinstance(validation["differs"], list)
    ):
        raise ImportRefused(f"{where}: validation holds one list, 'differs'")
    for argument in validation["differs"]:
        if table["arguments"].get(argument) != "setting":
            raise ImportRefused(
                f"{where}: validation.differs names {argument!r}, which is not classified "
                "a setting by name"
            )
    fixed = table[FIXED]
    if not isinstance(fixed, dict) or not all(isinstance(rows, dict) for rows in fixed.values()):
        raise ImportRefused(f"{where}: {FIXED} is not a table of commands with their arguments")
    by_name = sorted(a for a, kind in table["arguments"].items() if kind == FIXED)
    if by_name:
        raise ImportRefused(
            f"{where}: arguments.{by_name[0]} is {FIXED!r}; an argument is fixed for one "
            f"command, in a row by command, with its value under [{FIXED}]"
        )
    classed = {
        (key, argument)
        for key, rows in table["commands"].items()
        for argument, kind in rows.items()
        if kind == FIXED
    }
    stated = {(key, argument) for key, rows in fixed.items() for argument in rows}
    for key, argument in sorted(classed - stated):
        raise ImportRefused(
            f"{where}: {argument!r} of {key} is classified {FIXED!r} and [{FIXED}] states no "
            "value for it"
        )
    for key, argument in sorted(stated - classed):
        raise ImportRefused(
            f"{where}: [{FIXED}] states a value for {argument!r} of {key}, which is not "
            f"classified {FIXED!r}"
        )
    if not isinstance(table["review"], list):
        raise ImportRefused(f"{where}: review is not a list")
    for number, item in enumerate(table["review"]):
        what = f"{where}: review item {number + 1}"
        if not isinstance(item, dict) or set(item) - set(REVIEW_FIELDS):
            raise ImportRefused(f"{what} holds a field that is not one of {REVIEW_FIELDS}")
        if "arguments" not in item or ("ruled" in item) == ("question" in item):
            raise ImportRefused(
                f"{what} names its arguments and holds either what was ruled or the question "
                "still open, not both and not neither"
            )
    return table


def open_questions(table):
    """The review items the owner has not ruled on."""
    return [item for item in table["review"] if "question" in item]


def class_of(table, scenario, command, argument):
    """The class of one argument of one command, or None if the table does not say."""
    by_command = table["commands"].get(f"{scenario}.{command}", {})
    if argument in by_command:
        return by_command[argument]
    return table["arguments"].get(argument)


def fixed_value(table, scenario, command, argument):
    """The one value the table states for a `fixed` argument of a command."""
    return table[FIXED][f"{scenario}.{command}"][argument]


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
    index was built from. A `fixed` argument must be carried by every record of its command,
    with the value the table states. Returns `{class: the number of (command, argument) rows
    in it}`."""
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
        if kind == FIXED:
            stated = fixed_value(table, scenario, command, argument)
            fault = value_fault(stated)
            if fault:
                raise ImportRefused(
                    f"the value stated for the fixed argument {argument!r} of the {scenario} "
                    f"command {command!r} {fault}"
                )
            of_command = index[scenario][command]
            without = of_command["records"] - of_command["arguments"][argument]["records"]
            if without:
                raise ImportRefused(
                    f"argument {argument!r} of the {scenario} command {command!r} is "
                    f"classified {FIXED!r} and {without} of its records do not carry it"
                )
            for value in indexing.values(trees, scenario, command, argument):
                if canon.canonical(value) != canon.canonical(stated):
                    raise ImportRefused(
                        f"argument {argument!r} of the {scenario} command {command!r} is "
                        f"classified {FIXED!r} at {stated!r} and a record holds {value!r}; a "
                        "fixed argument has one value in every record of its command"
                    )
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
