"""Reference records: the reference rows of one corpus under one scenario.

A reference row is a number the benchmark's scorer computes with no prediction: a chance
level, the expectation of naming everything below a failure, the reading of the true call
tree. It is a property of a corpus under a scorer, so it is no roster entry, and it is
recorded once per corpus and not once per result (`docs/reference-records.md`; the form was
approved by the owner on 2026-12-18):

    record/_reference/<scenario>/<benchmark>/<rung>/<variant>/seed=<k>/r0-<sha8>.json

A record holds every reference row of its scored object, and under `broadcast` the rows that
were computed from another roster entry's ranking, each under the entry it belongs to. A row
is held whole at each context length it was computed at, as the scorer wrote it
(`by_context`: the context length as a string, or `none` for a row with no window), with the
landed score files it was read from (`copies`: path, SHA-256 and context length). The
record states no conditions, no freeze and no prediction.

A record is never edited. A later one for the same corpus names the one it replaces by
content hash (`supersedes`), and the one nothing supersedes is the current one.

The reader knows no scenario and no row by name: which rows a scenario has, and which of
their fields follow the window, is a tracked table of the import and its check.

This format (`reference-0.json`) can change until the first record of it lands.
"""

from __future__ import annotations

import json
from pathlib import Path

from .. import canon, coords
from ..errors import Refusal
from . import schema

FOLDER = coords.RECORD / "_reference"
FORMAT = 0
PREFIX = f"r{FORMAT}-"
SCHEMA_FILE = Path(__file__).with_name("reference-0.json")
SCHEMA = schema.load(SCHEMA_FILE)
NO_WINDOW = "none"  # the context of a row that is computed with no window


class ReferenceRefused(Refusal):
    """A reference record is not one, or may not stand where it was put."""


def context_of(length):
    """A context length as a record writes it: the key of `by_context`."""
    if length is None:
        return NO_WINDOW
    if isinstance(length, bool) or not isinstance(length, int) or length < 0:
        raise ReferenceRefused(f"a context length is a whole number, not {length!r}")
    return str(length)


def _check_held(item, what):
    """One row, or one broadcast row: held whole at each context length it has a copy at."""
    by_context, copies = item["by_context"], item["copies"]
    if not by_context:
        raise ReferenceRefused(f"{what}.by_context is empty: a row is held at a context length")
    for context, output in sorted(by_context.items()):
        if context == NO_WINDOW:
            if len(by_context) != 1:
                raise ReferenceRefused(
                    f"{what}.by_context holds {NO_WINDOW!r} beside a context length"
                )
            continue
        if not context.isdecimal() or context != str(int(context)):
            raise ReferenceRefused(
                f"{what}.by_context.{context} is neither a context length nor {NO_WINDOW!r}"
            )
        if type(output.get("c")) is not int or output["c"] != int(context):
            raise ReferenceRefused(
                f"{what}.by_context.{context} does not state that context length (c)"
            )
    paths = [copy["path"] for copy in copies]
    if paths != sorted(set(paths)):
        raise ReferenceRefused(f"{what}.copies are not in order of path, each once")
    for index, copy in enumerate(copies):
        if copy["context"] not in by_context:
            raise ReferenceRefused(
                f"{what}.copies[{index}] is at context {copy['context']}, at which the row "
                "is not held"
            )
    without = sorted(set(by_context) - {copy["context"] for copy in copies})
    if without:
        raise ReferenceRefused(
            f"{what}.by_context.{without[0]} names no landed score file it was read from"
        )


def check(document, what):
    """Refuse a document that is not a complete, consistent reference record, naming the
    first fault."""
    try:
        schema.check(document, SCHEMA, what)
    except schema.EntryRefused as fault:
        raise ReferenceRefused(str(fault)) from None
    for part in (document["scenario"], document["benchmark"]):
        coords._segment(part, f"{what}: the part")
    for name in ("rung", "variant"):
        coords._segment(document["corpus"][name], f"{what}.corpus.{name}")
    if document["corpus"]["seed"] < 0:
        raise ReferenceRefused(f"{what}.corpus.seed is negative")
    rows, broadcast = document["rows"], document["broadcast"]
    if not rows and not broadcast:
        raise ReferenceRefused(f"{what} holds no row")
    for field, items, key in (("rows", rows, "name"), ("broadcast", broadcast, "entry")):
        names = [item[key] for item in items]
        if names != sorted(set(names)):
            raise ReferenceRefused(f"{what}.{field} are not in order of {key}, each once")
        landed = [item["landed_as"] for item in items]
        if len(set(landed)) != len(landed):
            raise ReferenceRefused(f"{what}.{field}: two of them landed under one name")
        for index, item in enumerate(items):
            _check_held(item, f"{what}.{field}[{index}] ({item[key]})")
    return document


def folder(document):
    """Where the records of a document's corpus and scenario sit, relative to a checkout."""
    corpus = document["corpus"]
    return (
        FOLDER
        / document["scenario"]
        / document["benchmark"]
        / corpus["rung"]
        / corpus["variant"]
        / f"seed={corpus['seed']}"
    )


def file_name(document):
    return f"{PREFIX}{canon.hash_of(document).removeprefix(canon.PREFIX)[:8]}.json"


def named(document):
    corpus = document["corpus"]
    return (
        f"{document['scenario']} · {document['benchmark']} · {corpus['rung']} · "
        f"{corpus['variant']} · seed {corpus['seed']}"
    )


def chain(root, like):
    """The reference records of one corpus and scenario (those of the document `like`),
    oldest first, as `(content hash, document)` pairs. Refused unless they form one chain."""
    where = Path(root) / folder(like)
    found = {}
    for path in sorted(where.glob("*.json")) if where.is_dir() else []:
        relative = path.relative_to(root)
        data = path.read_bytes()
        document = json.loads(data.decode("utf-8"))
        check(document, str(relative))
        if data != canon.canonical(document):
            raise ReferenceRefused(f"{relative} is not written in canonical JSON")
        if folder(document) != folder(like) or path.name != file_name(document):
            raise ReferenceRefused(f"{relative} does not sit where its content says")
        found[canon.content_hash(data)] = document
    replaced = [document["supersedes"] for document in found.values() if document["supersedes"]]
    first = [name for name, document in found.items() if document["supersedes"] is None]
    if found and (
        len(first) != 1 or len(set(replaced)) != len(replaced) or set(replaced) - set(found)
    ):
        raise ReferenceRefused(f"the reference records of {named(like)} do not form one chain")
    successor = {document["supersedes"]: name for name, document in found.items()}
    ordered = list(first)
    while ordered and ordered[-1] in successor:
        ordered.append(successor[ordered[-1]])
    if len(ordered) != len(found):
        raise ReferenceRefused(f"the reference records of {named(like)} do not form one chain")
    return [(name, found[name]) for name in ordered]


def current(root, like):
    """`(content hash, document)` of the current record of a corpus and scenario, or None."""
    ordered = chain(root, like)
    return ordered[-1] if ordered else None


def land(root, document):
    """Add a reference record. Returns `(its path relative to the checkout, landed)`;
    `landed` is False when the same record is already the current one, which changes
    nothing. Refused: a document that is not a record; one that supersedes nothing where a
    record is current, or supersedes another than the current one."""
    check(document, "the reference record")
    data = canon.canonical(document)
    head = current(root, document)
    path = folder(document) / file_name(document)
    if head is not None and head[0] == canon.content_hash(data):
        return path, False
    if (head[0] if head else None) != document["supersedes"]:
        raise ReferenceRefused(
            f"{named(document)}: the current reference record is "
            f"{head[0] if head else 'none'}, and this one says it supersedes "
            f"{document['supersedes'] or 'none'}"
        )
    (Path(root) / path.parent).mkdir(parents=True, exist_ok=True)
    with open(Path(root) / path, "xb") as handle:
        handle.write(data)
    return path, True


def problems(root):
    """Everything wrong with the reference records under `root`, one line each. An empty
    list for sound records, and for none at all."""
    base = Path(root) / FOLDER
    found, seen = [], set()
    for path in sorted(base.rglob("*.json")) if base.is_dir() else []:
        relative = path.relative_to(root)
        try:
            document = json.loads(path.read_bytes().decode("utf-8"))
            check(document, str(relative))
            if relative.parent != folder(document):
                raise ReferenceRefused(f"{relative} does not sit where its content says")
            if relative.parent not in seen:
                seen.add(relative.parent)
                chain(root, document)
        except (Refusal, ValueError) as fault:
            found.append(str(fault) if str(relative) in str(fault) else f"{relative}: {fault}")
    return found
