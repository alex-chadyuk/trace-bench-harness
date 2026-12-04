"""Benchmarking conditions: the conditions a roster entry's row in a comparison table is at.

A comparison table has one block per variant and grain, and in a block a roster entry has at
most one set of benchmarking conditions (PRD, Behavior, rules about comparison). A
benchmarking plan declares them; a later one that names other conditions for the same entry
and block must say that it replaces them, and is refused otherwise (acceptance scenario 30).

Declarations are kept in the record, one small file each, and never edited:

    record/_declared/<scenario>/<benchmark>/<rung>/<variant>/<grain>/<entry slug>/<digest>-<sha8>.json

The declarations of one entry and block form a chain: each names the one it replaces by content
hash, and the one that nothing replaces is the current one.

This module is the chain: reading it, and adding to it. The plan resolver reads it to refuse.
Which command writes a declaration, and how a table shows one, arrive with the reporter.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .. import canon, conditions, coords
from ..errors import Refusal

FOLDER = coords.RECORD / "_declared"
FORMAT = 1
FIELDS = ("format", "block", "conditions", "conditions_digest", "source", "replaces")


class DeclarationConflict(Refusal):
    """A declaration of benchmarking conditions cannot stand where it was put."""


@dataclass(frozen=True)
class Block:
    """One roster entry in one block of one table."""

    scenario: str
    benchmark: str
    rung: str
    variant: str
    grain: str
    entry: str

    def as_document(self):
        return dict(self.__dict__)

    @property
    def folder(self):
        return (
            FOLDER
            / self.scenario
            / self.benchmark
            / self.rung
            / self.variant
            / self.grain
            / coords.entry_slug(self.entry)
        )

    def named(self):
        return (
            f"{self.entry} in the {self.variant} · {self.grain} block of "
            f"{self.scenario} · {self.benchmark} · {self.rung}"
        )


def chain(root, block):
    """The declarations of one entry and block, oldest first, as `(content hash, document)`
    pairs. Refused unless they form one chain."""
    folder = Path(root) / block.folder
    found = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        data = path.read_bytes()
        document = json.loads(data.decode("utf-8"))
        if sorted(document) != sorted(FIELDS) or document["block"] != block.as_document():
            raise DeclarationConflict(f"{path.relative_to(root)} is not a declaration of its block")
        if conditions.digest(document["conditions"]) != document["conditions_digest"]:
            raise DeclarationConflict(
                f"{path.relative_to(root)}: its digest is not its conditions'"
            )
        found[canon.content_hash(data)] = document
    replaced = [document["replaces"] for document in found.values() if document["replaces"]]
    first = [name for name, document in found.items() if document["replaces"] is None]
    if found and (len(first) != 1 or len(set(replaced)) != len(replaced)):
        raise DeclarationConflict(f"the declarations for {block.named()} do not form one chain")
    successor = {document["replaces"]: name for name, document in found.items()}
    ordered = list(first)
    while ordered and ordered[-1] in successor:
        ordered.append(successor[ordered[-1]])
    if len(ordered) != len(found):
        raise DeclarationConflict(f"the declarations for {block.named()} do not form one chain")
    return [(name, found[name]) for name in ordered]


def current(root, block):
    """`(content hash, document)` of the current declaration, or None where there is none."""
    ordered = chain(root, block)
    return ordered[-1] if ordered else None


def declare(root, block, entry_conditions, source, replaces):
    """Add a declaration; return its path relative to the checkout, or None if these are
    already the block's conditions. `source` says what declared them (a plan's path and
    hash, or the import). `replaces` is the content hash of the declaration this one
    replaces, which must be the current one; None where the block has none yet."""
    digest = conditions.digest(entry_conditions)
    head = current(root, block)
    if head is not None and head[1]["conditions_digest"] == digest:
        return None
    if (head[0] if head else None) != replaces:
        raise DeclarationConflict(
            f"{block.named()}: the current declaration is {head[0] if head else 'none'}, and "
            f"this one says it replaces {replaces or 'none'}"
        )
    document = {
        "format": FORMAT,
        "block": block.as_document(),
        "conditions": entry_conditions,
        "conditions_digest": digest,
        "source": source,
        "replaces": replaces,
    }
    data = canon.canonical(document)
    name = f"{digest}-{canon.content_hash(data).removeprefix(canon.PREFIX)[:8]}.json"
    path = block.folder / name
    (Path(root) / block.folder).mkdir(parents=True, exist_ok=True)
    with open(Path(root) / path, "xb") as handle:
        handle.write(data)
    return path
