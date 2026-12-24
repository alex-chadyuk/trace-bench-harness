"""The append-only store: where entries sit, which one is current, and landing.

The entries at one set of coordinates sit in one folder (`coords.split_folder`) and form one
chain: each names the entry it supersedes by content hash, and the entry that nothing
supersedes is *current*. Two entries that differ only in their conditions sit in different
folders, are both current, and neither supersedes the other (acceptance scenario 22).

`land` adds an entry or refuses, naming the fault. `problems` checks a whole record, and
`edited_since` and `changed_schemas_since` check a proposed change against the branch it is
proposed to: nothing landed may be modified, deleted or renamed, and the schema of a format
that has landed entries may not change (Non-Negotiable 13; scenarios 12, 28, 35).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .. import canon, coords, declare, envlock, hygiene
from ..errors import Refusal
from ..transfer import store as transfer
from . import formats, reference
from .schema import EntryRefused

RERUN_DECLARED = "declared"
RERUN_NOT_DECLARED = "not-declared"
# top-level folders of the record that hold something other than entries
_OTHER_FOLDERS_PREFIX = "_"


class LandingRefused(Refusal):
    """A result may not land where and as it was proposed."""


def _read(path):
    data = Path(path).read_bytes()
    return data, json.loads(data.decode("utf-8"))


def entry_files(root):
    """Every entry file of the record, as sorted paths relative to the checkout."""
    record = Path(root) / coords.RECORD
    if not record.is_dir():
        return []
    found = []
    for path in record.rglob("*.json"):
        relative = path.relative_to(root)
        if relative.parts[1].startswith(_OTHER_FOLDERS_PREFIX):
            continue
        if path.name != coords.CONDITIONS_FILE:
            found.append(relative)
    return sorted(found)


def chain(entries, where):
    """The entries of one folder, oldest first. Refused, naming the coordinates, unless they
    form one chain: one entry that supersedes nothing, and each other entry superseding a
    different one of them."""
    if not entries:
        return []
    by_hash = {entry.hash: entry for entry in entries}
    successors = {}
    for entry in entries:
        if entry.supersedes is None:
            continue
        if entry.supersedes not in by_hash:
            raise LandingRefused(
                f"{where}: {entry.file_name} supersedes {entry.supersedes}, which is not an "
                "entry at these coordinates"
            )
        if entry.supersedes in successors:
            raise LandingRefused(
                f"{where}: {successors[entry.supersedes].file_name} and {entry.file_name} both "
                f"supersede {by_hash[entry.supersedes].file_name}; an entry has one successor"
            )
        successors[entry.supersedes] = entry
    first = [entry for entry in entries if entry.supersedes is None]
    heads = [entry for entry in entries if entry.hash not in successors]
    if len(first) != 1 or len(heads) != 1:
        names = sorted(entry.file_name for entry in (heads if len(heads) != 1 else first))
        raise LandingRefused(
            f"{where}: {len(heads)} current entries ({', '.join(names)}); one set of "
            "coordinates has one"
        )
    ordered = [first[0]]
    while ordered[-1].hash in successors:
        ordered.append(successors[ordered[-1].hash])
    if len(ordered) != len(entries):
        raise LandingRefused(f"{where}: the entries do not form one chain")
    return ordered


def _folder_entries(root, folder):
    """`[(document, entry)]` for the entry files in one split folder."""
    found = []
    for path in sorted((Path(root) / folder).glob("*.json")):
        _, document = _read(path)
        found.append((document, formats.read(document, str(folder / path.name))))
    return found


def ordered(root, coordinates, digest):
    """The entries that have landed at these coordinates, oldest first: one chain."""
    folder = coords.split_folder(coordinates, digest)
    entries = [entry for _, entry in _folder_entries(root, folder)]
    return chain(entries, coordinates.named(digest))


def current(root, coordinates, digest):
    """The current entry at these coordinates, or None if none has landed."""
    landed = ordered(root, coordinates, digest)
    return landed[-1] if landed else None


def _write_conditions(root, coordinates, digest, conditions):
    path = Path(root) / coords.point_folder(coordinates, digest) / coords.CONDITIONS_FILE
    written = canon.canonical(conditions)
    if path.exists():
        if path.read_bytes() != written:
            raise LandingRefused(f"{path.relative_to(root)} does not hold these conditions")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(written)


def check_declared_settings(root, document, what):
    """An entry this harness ran names exactly the settings its adapter declares: each one
    fixed in its conditions, chosen in its freeze, or bound by its roster entry.

    Checked against the adapter declarations of the checkout at `root`, for an entry whose
    adapter version is the declared one. An entry of an earlier version is left alone: its
    list is the one that version declared, which this checkout no longer holds. A checkout
    with no `adapters/` folder is not a harness checkout, and nothing is checked there."""
    if document.get("format") != 1 or not (Path(root) / declare.ADAPTERS).is_dir():
        return
    name = document["coordinates"]["entry"]
    adapter = declare.declaring(root, name)
    if adapter is None:
        raise EntryRefused(f"{what}: no adapter of this checkout registers the entry {name!r}")
    version = document["versions"]["adapter_version"]
    if version > adapter.version:
        raise EntryRefused(
            f"{what}: names version {version} of adapter {adapter.name}, which declares "
            f"version {adapter.version}"
        )
    if version < adapter.version:
        return
    freeze = document["freeze"]
    chosen = freeze["chosen_settings"]["chosen"] if freeze else {}
    try:
        declare.check_landed_settings(adapter, name, document["conditions"]["settings"], chosen)
    except declare.DeclarationRefused as fault:
        raise EntryRefused(f"{what}: {fault}") from None


def staged_locks(document, staging, what):
    """The lock of every environment a result's steps name, fetched from the staging store
    and hashed again: `[its text, ...]`. A step names its environment by the content hash of
    its lock, and the lock has to arrive with the result: the host that built the environment
    is gone by the time the result is landed."""
    texts = []
    for step in document.get("steps", []):
        environment = step.get("environment") if isinstance(step, dict) else None
        if not canon.is_hash(environment):
            continue
        held = staging.fetch(environment)
        if held is None:
            raise LandingRefused(
                f"{what}: step {step.get('step')!r} names environment {environment}, and its "
                "lock is not staged"
            )
        text = canon.read_verified(held, environment).decode("utf-8")
        if envlock.lock_hash(text) != environment:
            raise LandingRefused(f"{what}: the staged lock {environment} is not a lock as written")
        texts.append(text)
    return texts


def land(root, document, staging, rerun, now):
    """Land a proposed entry. Returns `(path relative to the checkout, landed)`; `landed` is
    False when the same result is already in the record, which changes nothing.

    Refused, naming the fault: an entry that states no format or an unknown one; a prediction
    file that is not staged or does not match its hash; a missing field; a broken link between
    steps, or between the freeze and the test read; a step that does not say where it ran; an
    environment lock that is not staged; a setting its adapter does not declare, or a declared one it does not name; a private
    identifier; and, by where it would sit: a second current entry at occupied
    coordinates, a second successor of one entry, or a re-run that the plan does not declare.

    `rerun` says whether the plan declares a re-run at these coordinates (`RERUN_DECLARED` or
    `RERUN_NOT_DECLARED`). The caller states it: `tbh job collect` prints it from the
    description's label, and landing does not read the plan. The owner approved that as
    the standing arrangement on 2026-12-18 and reversed it on 2026-12-22 (landing is to
    read the plan the entry names); the reversal is not built yet."""
    if rerun not in (RERUN_DECLARED, RERUN_NOT_DECLARED):
        raise LandingRefused(
            f"rerun is {rerun!r}, not {RERUN_DECLARED!r} or {RERUN_NOT_DECLARED!r}"
        )
    what = "the entry"
    reader = formats.reader(document, what)
    staged = transfer.stage(document, staging, now)
    entry = reader.read(staged, what)
    check_declared_settings(root, staged, what)
    locks = staged_locks(staged, staging, what) if staged["format"] == 1 else []
    private = hygiene.identifier_offences(canon.canonical_text(staged))
    if private:
        _, kind, matched = private[0]
        raise LandingRefused(f"{what} holds a private identifier: {kind} ({matched!r})")

    coordinates, digest = entry.coordinates, entry.conditions_digest
    where = coordinates.named(digest)
    folder = coords.split_folder(coordinates, digest)
    existing = _folder_entries(root, folder)
    ordered = chain([e for _, e in existing], where)
    proposed = transfer.without_receipts(staged)
    for landed_document, landed_entry in existing:
        if transfer.without_receipts(landed_document) == proposed:
            return folder / landed_entry.file_name, False

    if ordered:
        head = ordered[-1]
        if entry.supersedes is None:
            raise LandingRefused(
                f"{where}: {head.file_name} is current there and the entry supersedes nothing; "
                "landing it would leave a second current entry"
            )
        if entry.supersedes != head.hash:
            raise LandingRefused(
                f"{where}: the entry supersedes {entry.supersedes}, which is not the current "
                f"entry ({head.file_name}, {head.hash}); an entry has one successor"
            )
        if rerun != RERUN_DECLARED:
            raise LandingRefused(
                f"{where}: a result has landed there and the plan declares no re-run"
            )
    elif entry.supersedes is not None:
        raise LandingRefused(
            f"{where}: the entry supersedes {entry.supersedes}, but nothing has landed there"
        )

    _write_conditions(root, coordinates, digest, entry.conditions)
    for text in locks:
        envlock.store(root, text)
    path = folder / entry.file_name
    (Path(root) / folder).mkdir(parents=True, exist_ok=True)
    with open(Path(root) / path, "xb") as handle:
        handle.write(canon.canonical(staged))
    return path, True


def problems(root):
    """Everything wrong with the record under `root`, one line each, each naming its file or
    its coordinates. An empty list for a sound record, and for no record at all."""
    found, folders = [], {}
    for relative in entry_files(root):
        try:
            coordinates, digest, stamp, sha8 = coords.parse(relative)
            data, document = _read(Path(root) / relative)
            entry = formats.read(document, str(relative))
            check_declared_settings(root, document, str(relative))
            if data != canon.canonical(document):
                raise EntryRefused(f"{relative} is not written in canonical JSON")
            if canon.content_hash(data).removeprefix(canon.PREFIX)[:8] != sha8:
                raise EntryRefused(f"{relative}: its name does not carry the hash of its content")
            if (entry.coordinates, entry.conditions_digest, entry.stamp) != (
                coordinates,
                digest,
                stamp,
            ):
                raise EntryRefused(f"{relative} does not sit at the coordinates it states")
            kept = Path(root) / coords.point_folder(coordinates, digest) / coords.CONDITIONS_FILE
            if not kept.is_file() or kept.read_bytes() != canon.canonical(entry.conditions):
                raise EntryRefused(
                    f"{relative}: {coords.CONDITIONS_FILE} does not hold its conditions"
                )
            private = hygiene.identifier_offences(data.decode("utf-8"))
            if private:
                raise EntryRefused(f"{relative} holds a private identifier: {private[0][1]}")
        except (Refusal, ValueError) as fault:
            found.append(str(fault) if str(relative) in str(fault) else f"{relative}: {fault}")
            continue
        folders.setdefault((coordinates, digest), []).append(entry)
    for (coordinates, digest), entries in sorted(folders.items(), key=lambda item: str(item[0])):
        try:
            chain(entries, coordinates.named(digest))
        except LandingRefused as fault:
            found.append(str(fault))
    return found + reference.problems(root)


def _git(root, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=root, check=True, capture_output=True, text=True
    ).stdout


def edited_since(root, base):
    """Every file of the record that a change modifies, deletes or renames, against the commit
    `base`. Only additions are allowed: the record is append-only (acceptance scenario 12)."""
    listed = _git(
        root, "diff", "--name-status", "--no-renames", "-z", base, "--", str(coords.RECORD)
    )
    fields = [field for field in listed.split("\0") if field]
    words = {"M": "modified", "D": "deleted", "T": "changed in type"}
    return [
        f"{path}: {words.get(status[0], 'changed')} since {base[:16]}; a landed file is never edited"
        for status, path in zip(fields[0::2], fields[1::2], strict=True)
        if status != "A"
    ]


REFERENCE_FORMAT = reference.PREFIX.rstrip("-")  # how the reference record's format is named


def schema_files(root):
    """`{format: [its schema files, relative to the checkout]}` for this checkout: every
    entry format by its number, and the reference record's (`r0`)."""
    checkout = Path(root).resolve()
    found = {
        number: [str(Path(path).resolve().relative_to(checkout)) for path in reader.SCHEMA_FILES]
        for number, reader in formats.readers().items()
    }
    found[REFERENCE_FORMAT] = [str(reference.SCHEMA_FILE.resolve().relative_to(checkout))]
    return found


def changed_schemas_since(root, base, schemas):
    """Every schema file that a change alters although entries of its format had landed at the
    commit `base`, or reference records of the reference format. A format's schema is free
    to change only until the first thing written in it lands. `schemas` is
    `schema_files(root)`."""
    landed = set()
    listed = _git(root, "ls-tree", "-r", "--name-only", "-z", base, "--", str(coords.RECORD))
    for name in filter(None, listed.split("\0")):
        parts = Path(name).parts
        if len(parts) == 10 and not parts[1].startswith(_OTHER_FOLDERS_PREFIX):
            landed.add(json.loads(_git(root, "show", f"{base}:{name}")).get("format"))
        elif parts[1] == reference.FOLDER.name and name.endswith(".json"):
            landed.add(REFERENCE_FORMAT)
    found = []
    for number in sorted(set(schemas) & landed, key=str):
        for relative in schemas[number]:
            changed = subprocess.run(
                ["git", "diff", "--quiet", base, "--", relative], cwd=root, check=False
            ).returncode
            if changed:
                what = "reference records" if number == REFERENCE_FORMAT else "entries"
                found.append(
                    f"{relative}: changed since {base[:16]}, where {what} of format {number} "
                    "had already landed"
                )
    return found
