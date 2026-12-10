"""The root-cause roster of version 0, and each roster entry's target configuration.

Under one arm the earlier harness landed several separately scored configurations: three
readings of a sample graph, each with and without a subtraction, beside a per-trace score.
The owner's ruling of 2026-12-05 gives each roster entry one target configuration per axis.
It is the entry's benchmarking conditions at version 0; every other landed configuration of
the arm is the same roster entry at other conditions, in the record and in no comparison
table.

`imports/<import>/rootcause-targets.toml` states the roster and the targets:

    [[entries]]
    name     the roster entry
    arm      the earlier arm's folder under a corpus's results
    grain    `time-series` for an entry that reads the exported series of each service,
             `request` for one that reads traces (owner's ruling, 2026-12-05)
    names    arguments that name the entry, which its rank records must state
    case, trace, graph
             its configurations on each axis, each `{folder, is, settings}`: the folder of
             its score file under the arm's folder, `target`, `other` or `validation`, and
             its values of the root-cause arguments that are settings

`check` holds the table against the exported tag and fails closed, naming the fault: a
landed score file in a folder the table does not name, so that an arm with several landed
configurations and no word on them stops the import; a folder the table names that is
landed nowhere; an axis without exactly one target; and a rank record that states another
value of a setting, or of a naming argument, than the table gives its configuration. A
record may be silent on a setting: the earlier harness's first sample-graph arms landed
before the arguments existed. The table then states what the earlier source shows, and
`check` counts those configurations.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from .. import canon
from . import classify
from . import index as indexing
from .source import IMPORTS, ImportRefused

FILE = "rootcause-targets.toml"
TREE = "rootcause"  # the earlier harness's root-cause result tree, as the import's source names it
RESULTS = "results"
RUN, RANK = "run", "rank"
# An axis, and the landed score file that is a configuration's on it.
AXES = {"case": "score-rca.json", "trace": "score-trace.json", "graph": "score-service.json"}
# An axis of the earlier tree is a scenario of this harness (owner's rulings, 2026-12-06 and
# 2026-12-07): the score command says which truth and which scorer a result is for.
SCENARIOS = {
    "case": "rootcause-case",
    "trace": "rootcause-trace",
    "graph": "rootcause-servicegraph",
}
# The one scored object of each of those scenarios (plan D6).
OBJECTS = {"case": "case-level", "trace": "per-trace", "graph": "graph"}
TARGET, OTHER, VALIDATION = "target", "other", "validation"
ROLES = (TARGET, OTHER, VALIDATION)
# The grains of the root-cause scenarios at version 0 (owner's ruling, 2026-12-05): an entry
# reads the series the export bins requests into, or it reads the requests' traces.
TIME_SERIES, REQUEST = "time-series", "request"
GRAINS = (TIME_SERIES, REQUEST)
ENTRY_FIELDS = ("name", "arm", "grain", "names", *AXES)
CONFIGURATION_FIELDS = ("folder", "is", "settings")
HERE = "."
_NAME = re.compile(r"[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9-]*)+")
_FOLDER = re.compile(r"[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9-]*)*")


def load(root, name):
    """The targets table of the import called `name`, as `{"entries": [...]}`, which is an
    empty list for a table that names no entry. Refused if an entry or a configuration
    holds a field that is not one, names nothing, or is named twice; or if an axis of an
    entry does not hold exactly one target."""
    where = Path(root) / IMPORTS / name / FILE
    if not where.is_file():
        raise ImportRefused(f"{where} does not exist")
    with open(where, "rb") as handle:
        table = tomllib.load(handle)
    # a table with no entry is that of an import with no root-cause result: `check` then
    # refuses the first landed score file it finds
    table.setdefault("entries", [])
    if set(table) != {"entries"} or not isinstance(table["entries"], list):
        raise ImportRefused(f"{where} holds one list, 'entries'")
    names, folders = set(), set()
    for number, entry in enumerate(table["entries"]):
        what = f"{where}: entry {number + 1}"
        if not isinstance(entry, dict) or set(entry) - set(ENTRY_FIELDS):
            raise ImportRefused(f"{what} holds a field that is not one of {ENTRY_FIELDS}")
        for field in ("name", "arm"):
            if not isinstance(entry.get(field), str):
                raise ImportRefused(f"{what}: {field!r} is missing")
        what = f"{where}: {entry['name']}"
        if not _NAME.fullmatch(entry["name"]) or not _FOLDER.fullmatch(entry["arm"]):
            raise ImportRefused(f"{what}: not a roster entry's name and an arm's folder")
        if entry["name"] in names:
            raise ImportRefused(f"{what} is listed twice")
        names.add(entry["name"])
        if entry.get("grain") not in GRAINS:
            raise ImportRefused(f"{what}: its grain is one of {GRAINS}")
        if not isinstance(entry.get("names", {}), dict):
            raise ImportRefused(f"{what}: names is not a table")
        if not any(axis in entry for axis in AXES):
            raise ImportRefused(f"{what} has no configuration on any axis")
        for axis in AXES:
            if axis not in entry:
                continue
            listed = entry[axis]
            if not isinstance(listed, list) or not listed:
                raise ImportRefused(f"{what}: {axis} is not a list of configurations")
            for item in listed:
                if not isinstance(item, dict) or set(item) != set(CONFIGURATION_FIELDS):
                    raise ImportRefused(
                        f"{what}: a {axis} configuration holds exactly {CONFIGURATION_FIELDS}"
                    )
                folder = item["folder"]
                if folder != HERE and (
                    not isinstance(folder, str) or not _FOLDER.fullmatch(folder)
                ):
                    raise ImportRefused(f"{what}: {folder!r} is not a folder under the arm's")
                if item["is"] not in ROLES or not isinstance(item["settings"], dict):
                    raise ImportRefused(
                        f"{what}: the {axis} configuration {folder} is one of {ROLES} and has "
                        "a table of settings"
                    )
                if (entry["arm"], axis, folder) in folders:
                    raise ImportRefused(f"{what}: the {axis} folder {folder} is listed twice")
                folders.add((entry["arm"], axis, folder))
            targets = sum(item["is"] == TARGET for item in listed)
            if targets != 1:
                raise ImportRefused(
                    f"{what}: {targets} target configurations on the {axis} axis; a roster "
                    "entry has exactly one on each axis it landed on"
                )
    return table


def configurations(table):
    """Every configuration of a targets table: `{(arm, axis, folder): (entry, the
    configuration)}`."""
    return {
        (entry["arm"], axis, item["folder"]): (entry, item)
        for entry in table["entries"]
        for axis in AXES
        for item in entry.get(axis, [])
    }


def landed(tree):
    """Every landed score file of an exported root-cause tree: `{(arm, axis, folder): [the
    file]}`, a file being `results/<rung>/<variant>/seed=<k>/<arm>/<folder>/<score file>`."""
    found = {}
    axis_of = {file: axis for axis, file in AXES.items()}
    for path in sorted((Path(tree) / RESULTS).rglob("*.json")):
        if path.name not in axis_of:
            continue
        parts = path.relative_to(Path(tree) / RESULTS).parts
        folder = "/".join(parts[4:-1]) or HERE
        found.setdefault((parts[3], axis_of[path.name], folder), []).append(path)
    return found


def _stated(classification, record):
    """What a rank record states: `(its settings, its arguments that name the entry)`, by the
    classification."""
    with open(record / indexing.ARGUMENTS, encoding="utf-8") as handle:
        document = json.load(handle)
    by_class = {"setting": {}, "entry": {}}
    for name, value in document["arguments"].items():
        kind = classify.class_of(classification, TREE, document["command"], name)
        if kind is None:
            raise ImportRefused(
                f"argument {name!r} of the {TREE} command {document['command']!r} is not "
                "classified; the import stops at an argument its table does not name"
            )
        if kind in by_class:
            by_class[kind][name] = value
    return by_class["setting"], by_class["entry"]


def check(table, classification, tree):
    """Hold a targets table against an exported root-cause tree, and refuse what does not
    fit. Returns the counts: roster entries, configurations by axis and by what each is,
    landed score files covered, and the configurations whose settings some record does not
    state and the table alone does."""
    listed, found = configurations(table), landed(tree)
    for arm, axis, folder in sorted(set(found) - set(listed)):
        raise ImportRefused(
            f"the tag holds {len(found[(arm, axis, folder)])} {AXES[axis]} under {arm}/{folder}, "
            "a configuration the targets table does not name; an arm's landed configuration "
            "is its target or is listed beside it"
        )
    for arm, axis, folder in sorted(set(listed) - set(found)):
        raise ImportRefused(
            f"the targets table names the {axis} configuration {arm}/{folder}, which is "
            "landed nowhere in the tag"
        )
    silent = set()
    for key in sorted(listed):
        entry, item = listed[key]
        for file in found[key]:
            record = file.parent / RANK / RUN
            if not (record / indexing.ARGUMENTS).is_file():
                continue  # a service-graph scoring: its rank run is its series' case-level one
            settings, naming = _stated(classification, record)
            what = f"{file.relative_to(tree).as_posix()}: its rank record"
            for name, value in sorted(settings.items()):
                expected = item["settings"].get(name)
                if name not in item["settings"] or canon.canonical(value) != canon.canonical(
                    expected
                ):
                    raise ImportRefused(
                        f"{what} states {name} = {value!r} where the targets table gives "
                        f"{entry['name']} ({key[1]}, {key[2]}) "
                        + (f"{expected!r}" if name in item["settings"] else "no such setting")
                    )
            for name, value in sorted(entry.get("names", {}).items()):
                if canon.canonical(naming.get(name)) != canon.canonical(value):
                    raise ImportRefused(
                        f"{what} states {name} = {naming.get(name)!r} where {entry['name']} "
                        f"is named by {value!r}"
                    )
            if set(item["settings"]) - set(settings):
                silent.add(key)
    by_axis = {axis: dict.fromkeys(ROLES, 0) for axis in AXES}
    for (_, axis, _), (_, item) in listed.items():
        by_axis[axis][item["is"]] += 1
    return {
        "entries": len(table["entries"]),
        "arms": len({entry["arm"] for entry in table["entries"]}),
        "configurations": by_axis,
        "score_files": {axis: sum(len(found[k]) for k in found if k[1] == axis) for axis in AXES},
        "stated by the table alone": sorted(
            f"{arm}/{folder} ({axis})" for arm, axis, folder in silent
        ),
    }
