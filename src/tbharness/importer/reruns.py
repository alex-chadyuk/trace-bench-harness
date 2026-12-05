"""Prediction files from a run that was made again (owner's ruling, 2026-12-05).

A landed result whose prediction files are held nowhere cannot be re-scored or published.
Where the owner allows it, the earlier harness's own command is run again, at the commit the
landed read recorded and with every argument it recorded. A re-run is not the landed run.
Its file is taken into an entry only if, scored again by the benchmark's scorer, it gives the
landed score exactly, and its ranking cut at the frozen cut is its prediction: the dry run
counts every re-run's file that it did not show both of (`re-runs`), and passes with none.
The entry then says that the file is a re-run's (`hashed: "from a re-run"`) and carries a
step that names the replica the re-run ran on.

The import reads tracked files of one commit of the earlier repository, and a re-run is not
among them. `imports/<import>/reruns.toml` states what the import knows of each:

    [[reruns]]
    name             the re-run
    replica          the replica it ran on, as a step's place names one
    command          the earlier harness's command it ran
    harness_commit   the commit of the earlier harness it ran at
    manifest_sha256  the hash of the manifest it wrote of its output folder
    why              why the run was made again

    [[reruns.reads]]
    results, corpus  the result folder and the corpus of the landed read it repeats
    landed           the folder the landed read recorded writing to
    wrote            the folder the re-run wrote to
    started, finished
                     the times the re-run's own record states
    files            [{name, sha256, bytes}], as the re-run's manifest states them
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from .. import coords, manifest
from .source import IMPORTS, ImportRefused

FILE = "reruns.toml"
FROM_A_RERUN = "from a re-run"  # what an entry says of a prediction file a re-run wrote
STEP = "re-run"
MANIFEST_HASH = "manifest_sha256"
RERUN_FIELDS = ("name", "replica", "command", "harness_commit", MANIFEST_HASH, "why", "reads")
READ_FIELDS = ("results", "corpus", "landed", "wrote", "started", "finished", "files")
FILE_FIELDS = ("name", "sha256", "bytes")
_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
_HEX40, _HEX64 = re.compile(r"[0-9a-f]{40}"), re.compile(r"[0-9a-f]{64}")
_FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._=-]*")


def _folder(value):
    """Whether a value names a folder as a run record of the earlier harness does: a path
    relative to its work folder, with no step upwards."""
    return (
        isinstance(value, str)
        and bool(value)
        and not value.startswith("/")
        and all(_FILE_NAME.fullmatch(part) and part != ".." for part in value.split("/"))
    )


def load(root, name):
    """The re-runs of the import called `name`, as `{"reruns": [...]}`. Refused if a re-run,
    a read or a file holds a field that is not one, or a value that is not what the field
    is; if a re-run or a file is named twice; or if two reads repeat one landed read."""
    where = Path(root) / IMPORTS / name / FILE
    if not where.is_file():
        raise ImportRefused(f"{where} does not exist")
    with open(where, "rb") as handle:
        table = tomllib.load(handle)
    if set(table) - {"reruns"} or not isinstance(table.get("reruns", []), list):
        raise ImportRefused(f"{where} holds one list, 'reruns'")
    table = {"reruns": table.get("reruns", [])}
    names, repeated = set(), set()
    for number, rerun in enumerate(table["reruns"]):
        what = f"{where}: re-run {number + 1}"
        if not isinstance(rerun, dict) or set(rerun) != set(RERUN_FIELDS):
            raise ImportRefused(f"{what} holds exactly {RERUN_FIELDS}")
        if not isinstance(rerun["name"], str) or not _NAME.fullmatch(rerun["name"]):
            raise ImportRefused(f"{what}: {rerun['name']!r} is not a name")
        what = f"{where}: {rerun['name']}"
        if rerun["name"] in names:
            raise ImportRefused(f"{what} is listed twice")
        names.add(rerun["name"])
        if not isinstance(rerun["replica"], str) or not manifest.is_place(
            f"replica:{rerun['replica']}", imported=True
        ):
            raise ImportRefused(f"{what}: {rerun['replica']!r} cannot be written as a place")
        for field in ("command", "why"):
            if not isinstance(rerun[field], str) or not rerun[field]:
                raise ImportRefused(f"{what}: {field!r} is missing")
        if not isinstance(rerun["harness_commit"], str) or not _HEX40.fullmatch(
            rerun["harness_commit"]
        ):
            raise ImportRefused(f"{what}: harness_commit is not a commit, 40 hex characters")
        if not isinstance(rerun[MANIFEST_HASH], str) or not _HEX64.fullmatch(rerun[MANIFEST_HASH]):
            raise ImportRefused(f"{what}: {MANIFEST_HASH} is not a SHA-256, 64 hex characters")
        if not isinstance(rerun["reads"], list) or not rerun["reads"]:
            raise ImportRefused(f"{what} repeats no read")
        for read in rerun["reads"]:
            if not isinstance(read, dict) or set(read) != set(READ_FIELDS):
                raise ImportRefused(f"{what}: a read holds exactly {READ_FIELDS}")
            for field in ("results", "corpus", "landed", "wrote"):
                if not _folder(read[field]):
                    raise ImportRefused(
                        f"{what}: {field} = {read[field]!r} is not a folder of the earlier "
                        "harness, relative and with no step upwards"
                    )
            key = (read["results"], read["corpus"], read["landed"])
            if key in repeated:
                raise ImportRefused(f"{what}: the landed read {read['landed']} is repeated twice")
            repeated.add(key)
            for field in ("started", "finished"):
                if not isinstance(read[field], str) or not coords.is_time(read[field]):
                    raise ImportRefused(f"{what}: {field} of {read['wrote']} is not a UTC time")
            if not isinstance(read["files"], list) or not read["files"]:
                raise ImportRefused(f"{what}: {read['wrote']} lists no file")
            listed = set()
            for item in read["files"]:
                if not isinstance(item, dict) or set(item) != set(FILE_FIELDS):
                    raise ImportRefused(
                        f"{what}: a file of {read['wrote']} holds exactly {FILE_FIELDS}"
                    )
                if not isinstance(item["name"], str) or not _FILE_NAME.fullmatch(item["name"]):
                    raise ImportRefused(f"{what}: {item['name']!r} is not a file's name")
                if item["name"] in listed:
                    raise ImportRefused(f"{what}: {read['wrote']}/{item['name']} is listed twice")
                listed.add(item["name"])
                if not isinstance(item["sha256"], str) or not _HEX64.fullmatch(item["sha256"]):
                    raise ImportRefused(f"{what}: the hash of {item['name']} is not a SHA-256")
                if type(item["bytes"]) is not int or item["bytes"] < 0:
                    raise ImportRefused(f"{what}: the size of {item['name']} is not a count")
    return table


def repeating(table, results, corpus, landed):
    """The re-run that repeats one landed read, and its read: `(re-run, read)`, or None. A
    landed read is named by its result folder, its corpus and the folder it recorded
    writing to."""
    for rerun in table["reruns"]:
        for read in rerun["reads"]:
            if (read["results"], read["corpus"], read["landed"]) == (results, corpus, landed):
                return rerun, read
    return None


def stated(read, name):
    """What a re-run's manifest states of one file its read wrote: `(sha256, bytes)`, or
    None for a file it does not list."""
    for item in read["files"]:
        if item["name"] == name:
            return item["sha256"], item["bytes"]
    return None


def step(rerun, read):
    """The step an entry carries for a re-run's file: the re-run's command, where and when
    it ran, at which commit, and the hash of the manifest that states its files."""
    return {
        "step": STEP,
        "command": rerun["command"],
        "place": f"replica:{rerun['replica']}",
        "started": read["started"],
        "finished": read["finished"],
        "harness_commit": rerun["harness_commit"],
        "hashes": {MANIFEST_HASH: rerun[MANIFEST_HASH]},
    }
