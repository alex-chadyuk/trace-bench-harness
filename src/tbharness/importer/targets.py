"""The root-cause roster of version 0, and each roster entry's target configuration.

Under one arm the earlier harness landed several separately scored configurations: three
readings of a sample graph, each with and without a subtraction, beside a per-trace score.
The owner's ruling of 2026-12-05 gives each roster entry one target configuration per axis.
It is the entry's benchmarking conditions at version 0; every other landed configuration of
the entry is the same roster entry at other conditions, in the record and in no comparison
table.

Since the owner's ruling of 2026-12-17 a sample-graph arm is two roster entries, one for
each of two readings of its sample graph: `rca/<arm>`, which reads the services upstream of
a failed position with that position's own (`upstream-closure`), and `rca/<arm>/source`,
which reads the failed positions with no failed parent (`source`). The third reading, the
upstream services alone (`upstream-only`), is not migrated: its configurations are named
here, so that the table still covers every landed score file, and no entry is written for
one. The earlier harness called the first and the third reading `hop0` and `hop1`; the
table states both names of each.

`imports/<import>/rootcause-targets.toml` states the roster and the targets:

    [readings]
             the readings the earlier harness named otherwise: `<its name> = "<the name
             here>"`. A setting of the table states the name here; a record's value is read
             through this table

    [[entries]]
    name     the roster entry
    arm      the earlier arm's folder under a corpus's results
    grain    `time-series` for an entry that reads the exported series of each service,
             `request` for one that reads traces (owner's ruling, 2026-12-05)
    names    arguments that name the entry, which its rank records must state
    case, trace, graph
             its configurations on each axis, each `{folder, is, settings}`: the folder of
             its score file under the arm's folder; `target`, `other`, `validation`, or
             `not-migrated`; and its values of the root-cause arguments that are settings.
             A configuration may also state `shares`, the roster entry whose score file its
             own is: per failed trace one run of an arm scores every reading into one file,
             so the `source` entry's row is in the file of its arm's first entry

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
# A landed configuration that no entry is written for (owner's ruling, 2026-12-17).
NOT_MIGRATED = "not-migrated"
ROLES = (TARGET, OTHER, VALIDATION, NOT_MIGRATED)
READINGS = "readings"  # the table of the readings the earlier harness named otherwise
READING = "reading"  # the setting
SHARES = "shares"  # a configuration whose score file is another roster entry's too
# The grains of the root-cause scenarios at version 0 (owner's ruling, 2026-12-05): an entry
# reads the series the export bins requests into, or it reads the requests' traces.
TIME_SERIES, REQUEST = "time-series", "request"
GRAINS = (TIME_SERIES, REQUEST)
ENTRY_FIELDS = ("name", "arm", "grain", "names", *AXES)
CONFIGURATION_FIELDS = ("folder", "is", "settings")
HERE = "."
_NAME = re.compile(r"[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9-]*)+")
_FOLDER = re.compile(r"[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9-]*)*")
_WORD = re.compile(r"[a-z0-9][a-z0-9-]*")


def load(root, name):
    """The targets table of the import called `name`, as `{"entries": [...], "readings":
    {...}}`: an empty list for a table that names no entry, and an empty table for one that
    renames no reading. Refused if an entry or a configuration holds a field that is not
    one, names nothing, or is named twice; if an axis of an entry does not hold exactly one
    target; if a setting states a reading by the name the table renames; or if a
    configuration shares a score file with an entry that does not list that file as its
    own, or differs from it in more than the reading."""
    where = Path(root) / IMPORTS / name / FILE
    if not where.is_file():
        raise ImportRefused(f"{where} does not exist")
    with open(where, "rb") as handle:
        table = tomllib.load(handle)
    # a table with no entry is that of an import with no root-cause result: `check` then
    # refuses the first landed score file it finds
    table.setdefault("entries", [])
    table.setdefault(READINGS, {})
    if set(table) != {"entries", READINGS} or not isinstance(table["entries"], list):
        raise ImportRefused(f"{where} holds one list, 'entries', and one table, '{READINGS}'")
    renames = table[READINGS]
    if not isinstance(renames, dict) or not all(
        isinstance(word, str) and _WORD.fullmatch(word) for pair in renames.items() for word in pair
    ):
        raise ImportRefused(f"{where}: {READINGS} gives a reading's earlier name its name here")
    if len(set(renames.values())) != len(renames):
        raise ImportRefused(f"{where}: {READINGS} gives two readings one name")
    renamed_away = {old for old, new in renames.items() if old != new} - set(renames.values())
    names, folders, owners, sharing = set(), set(), {}, []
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
                if not isinstance(item, dict) or set(item) - {SHARES} != set(CONFIGURATION_FIELDS):
                    raise ImportRefused(
                        f"{what}: a {axis} configuration holds {CONFIGURATION_FIELDS}, and "
                        f"{SHARES!r} where its score file is another entry's too"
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
                if item["settings"].get(READING) in renamed_away:
                    raise ImportRefused(
                        f"{what}: the {axis} configuration {folder} states the reading "
                        f"{item['settings'][READING]!r}, which is called "
                        f"{renames[item['settings'][READING]]!r} here"
                    )
                key = (entry["arm"], axis, folder)
                if SHARES in item:
                    if (entry["name"], key) in folders:
                        raise ImportRefused(f"{what}: the {axis} folder {folder} is listed twice")
                    folders.add((entry["name"], key))
                    sharing.append((what, key, entry, item))
                    continue
                if key in owners:
                    raise ImportRefused(f"{what}: the {axis} folder {folder} is listed twice")
                owners[key] = (entry, item)
            targets = sum(item["is"] == TARGET for item in listed)
            if targets != 1:
                raise ImportRefused(
                    f"{what}: {targets} target configurations on the {axis} axis; a roster "
                    "entry has exactly one on each axis it landed on"
                )
    for what, key, entry, item in sharing:
        owner, owned = owners.get(key, (None, None))
        if owner is None or owner["name"] != item[SHARES] or owner["name"] == entry["name"]:
            raise ImportRefused(
                f"{what}: the {key[1]} configuration {key[2]} shares the score file of "
                f"{item[SHARES]!r}, which does not list that folder of the arm as its own"
            )
        roles = {item["is"], owned["is"]}
        apart = {name for name in {*item["settings"], *owned["settings"]} if name != READING}
        if (
            roles - {TARGET, OTHER}
            or item["settings"].get(READING) == owned["settings"].get(READING)
            or any(
                canon.canonical(item["settings"].get(name))
                != canon.canonical(owned["settings"].get(name))
                for name in apart
            )
        ):
            raise ImportRefused(
                f"{what}: the {key[1]} configuration {key[2]} and that of {owner['name']} "
                "are two readings of one score file: two results, at settings that differ "
                "in the reading alone"
            )
    return table


def reading_here(table, earlier):
    """The name here of a reading, given the earlier harness's name of it."""
    return table[READINGS].get(earlier, earlier)


def reading_earlier(table, here):
    """The earlier harness's name of a reading, given its name here: what a row of an
    earlier score file and a folder of the tag are called by."""
    for earlier, renamed in table[READINGS].items():
        if renamed == here:
            return earlier
    return here


def configurations(table):
    """Every configuration of a targets table, by the folder of its score file: `{(arm,
    axis, folder): [(entry, the configuration)]}`. A folder has one, or, where roster
    entries share its score file, the entry whose file it is and then the others."""
    found = {}
    for entry in table["entries"]:
        for axis in AXES:
            for item in entry.get(axis, []):
                found.setdefault((entry["arm"], axis, item["folder"]), []).append((entry, item))
    for listed in found.values():
        listed.sort(key=lambda pair: SHARES in pair[1])  # stable: the file's own entry first
    return found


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
    pairs = [(key, entry, item) for key in sorted(listed) for entry, item in listed[key]]
    for key, entry, item in pairs:
        for file in found[key]:
            record = file.parent / RANK / RUN
            if not (record / indexing.ARGUMENTS).is_file():
                continue  # a service-graph scoring: its rank run is its series' case-level one
            settings, naming = _stated(classification, record)
            what = f"{file.relative_to(tree).as_posix()}: its rank record"
            for name, value in sorted(settings.items()):
                here = value
                if name == READING:
                    if SHARES in item:
                        # the record names the reading the run called primary, which is the
                        # row of the entry whose file this is; the writer finds this one's
                        continue
                    here = reading_here(table, value)
                expected = item["settings"].get(name)
                if name not in item["settings"] or canon.canonical(here) != canon.canonical(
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
    for (_, axis, _), _, item in pairs:
        by_axis[axis][item["is"]] += 1
    return {
        "entries": len(table["entries"]),
        "arms": len({entry["arm"] for entry in table["entries"]}),
        "configurations": by_axis,
        "score_files": {axis: sum(len(found[k]) for k in found if k[1] == axis) for axis in AXES},
        "sharing a score file": sum(SHARES in item for _, _, item in pairs),
        "stated by the table alone": sorted(
            f"{arm}/{folder} ({axis})" for arm, axis, folder in silent
        ),
    }
