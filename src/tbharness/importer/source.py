"""What is imported: one commit of the earlier harness's repository, and where its two
result trees sit in it (`imports/<import>/source.toml`).

The import reads tracked files of that commit only. `export` writes them to a folder with
`git archive`, from a local clone that holds the commit: not the clone's working tree, which
may hold untracked run folders and uncommitted edits.
"""

from __future__ import annotations

import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ..errors import Refusal

IMPORTS = Path("imports")
SOURCE_FILE = "source.toml"
FIELDS = ("repository", "commit", "tag", "trees", "exported")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_NAME = re.compile(r"[a-z][a-z0-9-]*")


class ImportRefused(Refusal):
    """The import's source or classification is faulty, or does not cover what was found."""


@dataclass(frozen=True)
class Source:
    name: str  # the import's folder name under imports/
    repository: str
    commit: str
    tag: str
    trees: dict  # scenario -> the folder of its result tree in the repository
    exported: tuple  # the folders of each tree that hold what is imported


def load(root, name):
    """The source of the import called `name` in the checkout at `root`."""
    where = Path(root) / IMPORTS / name / SOURCE_FILE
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
    if not isinstance(table["commit"], str) or not _COMMIT.fullmatch(table["commit"]):
        raise ImportRefused(f"{where}: commit is not a full commit hash")
    trees = table["trees"]
    if not isinstance(trees, dict) or not trees:
        raise ImportRefused(f"{where}: trees names no result tree")
    for scenario, folder in trees.items():
        if not _NAME.fullmatch(scenario) or not isinstance(folder, str) or ".." in folder:
            raise ImportRefused(f"{where}: trees.{scenario} is not a scenario and its folder")
    exported = table["exported"]
    if not isinstance(exported, list) or not all(isinstance(f, str) and f for f in exported):
        raise ImportRefused(f"{where}: exported is not a list of folder names")
    return Source(
        name=name,
        repository=str(table["repository"]),
        commit=table["commit"],
        tag=str(table["tag"]),
        trees=dict(trees),
        exported=tuple(exported),
    )


def export(source, clone, to):
    """Write the tracked files of the source commit's result trees under `to`, which must
    not exist yet. `clone` is a local clone of the repository that holds the commit. Returns
    `{scenario: its tree's folder under to}`."""
    clone, to = Path(clone), Path(to)
    if to.exists():
        raise ImportRefused(f"{to} already exists; the tag is exported to a new folder")
    held = subprocess.run(
        ["git", "cat-file", "-e", f"{source.commit}^{{commit}}"],
        cwd=clone,
        check=False,
        capture_output=True,
    )
    if held.returncode != 0:
        raise ImportRefused(f"{clone} holds no commit {source.commit}")
    paths = [
        f"{folder}/{name}" for folder in sorted(source.trees.values()) for name in source.exported
    ]
    listed = subprocess.run(
        ["git", "ls-tree", "-d", "--name-only", source.commit, "--", *paths],
        cwd=clone,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    to.mkdir(parents=True)
    archive = subprocess.Popen(
        ["git", "archive", "--format=tar", source.commit, "--", *sorted(listed)],
        cwd=clone,
        stdout=subprocess.PIPE,
    )
    unpacked = subprocess.run(["tar", "-x", "-C", str(to)], stdin=archive.stdout, check=False)
    archive.stdout.close()
    if archive.wait() != 0 or unpacked.returncode != 0:
        raise ImportRefused(f"the commit's result trees could not be exported from {clone}")
    return {scenario: to / folder for scenario, folder in source.trees.items()}
