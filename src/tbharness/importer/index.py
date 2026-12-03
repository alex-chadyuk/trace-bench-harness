"""The index of the earlier harness's run records.

A run record is a folder with three files: `arguments.json` (the command, and every argument
it was given), `results.json` and `run_meta.json`. The index lists every one found in an
exported tag, and for every command, every argument with how many records carry it and how
many distinct values it took.

The index is what the classification is checked against: an argument that is in the index
and not in the table stops the import. It holds values of the earlier harness's arguments,
local paths among them, so it is written to a scratch folder and never tracked.
"""

from __future__ import annotations

import json
from pathlib import Path

from .source import ImportRefused

ARGUMENTS, RESULTS, META = "arguments.json", "results.json", "run_meta.json"
KEPT_VALUES = 12  # distinct values kept per argument, as examples


def records(tree):
    """Every run record under an exported tree, as sorted folders."""
    return sorted(path.parent for path in Path(tree).rglob(ARGUMENTS))


def read(folder):
    """One run record: `(command, arguments)`. Refused unless it is whole."""
    for name in (ARGUMENTS, RESULTS, META):
        if not (folder / name).is_file():
            raise ImportRefused(f"{folder}: a run record without its {name}")
    with open(folder / ARGUMENTS, encoding="utf-8") as handle:
        document = json.load(handle)
    command, arguments = document.get("command"), document.get("arguments")
    if not isinstance(command, str) or not isinstance(arguments, dict):
        raise ImportRefused(f"{folder / ARGUMENTS} does not hold a command and its arguments")
    return command, arguments


def build(trees):
    """The index of exported trees (`{scenario: folder}`, as `source.export` returns):

        {scenario: {command: {"records": n,
                              "arguments": {name: {"records": n, "distinct": n,
                                                   "values": [a few, as JSON text]}}}}}
    """
    index = {}
    for scenario in sorted(trees):
        commands = index.setdefault(scenario, {})
        for folder in records(trees[scenario]):
            command, arguments = read(folder)
            entry = commands.setdefault(command, {"records": 0, "arguments": {}})
            entry["records"] += 1
            for name, value in arguments.items():
                seen = entry["arguments"].setdefault(name, {"records": 0, "values": set()})
                seen["records"] += 1
                seen["values"].add(json.dumps(value, sort_keys=True))
    for commands in index.values():
        for entry in commands.values():
            for seen in entry["arguments"].values():
                values = sorted(seen["values"])
                seen["distinct"] = len(values)
                seen["values"] = values[:KEPT_VALUES]
            entry["arguments"] = dict(sorted(entry["arguments"].items()))
    return {scenario: dict(sorted(commands.items())) for scenario, commands in index.items()}


def arguments(index):
    """Every `(scenario, command, argument)` of an index, sorted."""
    return sorted(
        (scenario, command, name)
        for scenario, commands in index.items()
        for command, entry in commands.items()
        for name in entry["arguments"]
    )


def values(trees, scenario, command, name):
    """Every distinct value an argument took in one command's records, as Python values."""
    found = {}
    for folder in records(trees[scenario]):
        recorded, given = read(folder)
        if recorded == command and name in given:
            found.setdefault(json.dumps(given[name], sort_keys=True), given[name])
    return [found[key] for key in sorted(found)]
