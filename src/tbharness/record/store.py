"""The append-only store: landing, and checking a whole record.

The entries at one set of coordinates sit in one folder and form one chain, with one
*current* entry (`chains`, whose names are also this module's: `chain`, `ordered`,
`current`, `LandingRefused`).

`land` adds an entry or refuses, naming the fault. It reads the plan an entry names, and
keeps what the entry's freeze names of its choice (`chosen`). `problems` checks a whole
record, and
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
from . import chosen, formats, reference
from .chains import LandingRefused, chain, current, folder_entries, ordered
from .chains import read as _read
from .schema import EntryRefused

__all__ = ["LandingRefused", "chain", "current", "ordered"]  # as before the chains moved

# top-level folders of the record that hold something other than entries
_OTHER_FOLDERS_PREFIX = "_"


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


def land(root, document, staging, now):
    """Land a proposed entry. Returns `(path relative to the checkout, landed)`; `landed` is
    False when the same result is already in the record, which changes nothing.

    Refused, naming the fault: an entry that states no format or an unknown one; a prediction
    file that is not staged or does not match its hash; a missing field; a broken link between
    steps, or between the freeze and the test read; a step that does not say where it ran; an
    environment lock that is not staged; a setting its adapter does not declare, or a declared
    one it does not name; a private identifier; a plan the entry names that the checkout does
    not hold as named; a sweep table or a validation score document the freeze names that is
    not staged or is not that content; a choice the plan's rule, applied again to the sweep
    table, does not give; and, by where it would sit: a second current entry at occupied
    coordinates, a second successor of one entry, or a re-run that the plan does not declare.

    Landing reads the plan an entry names (`chosen.plan_of`) and takes from it whether a
    re-run at the entry's point is declared, and the rule of the choice. Nobody states
    either to it (owner's ruling, 2026-12-22, which reversed the arrangement of 2026-12-18
    that the caller stated the declaration). An entry that names no plan, as every imported
    one does, has none read and cannot be a re-run. What the freeze names of its choice is
    kept under `record/_chosen_on/` (`chosen`)."""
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
    existing = folder_entries(root, folder)
    landed = chain([e for _, e in existing], where)
    proposed = transfer.without_receipts(staged)
    for landed_document, landed_entry in existing:
        if transfer.without_receipts(landed_document) == proposed:
            return folder / landed_entry.file_name, False

    # the plan the entry names: an entry of this harness names one, an imported one none
    plan, plan_entry = chosen.plan_of(root, staged, what) if staged["format"] == 1 else (None, None)
    kept = {}
    if plan_entry is not None:
        kept = chosen.kept(staged, plan_entry, chosen.from_staging(staging), what)

    if landed:
        head = landed[-1]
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
        if plan_entry is None:
            raise LandingRefused(
                f"{where}: a result has landed there and the entry names no plan; a re-run is "
                "declared by the plan its entry names"
            )
        if not chosen.rerun_declared(root, plan_entry, coordinates, digest):
            raise LandingRefused(
                f"{where}: a result has landed there and the plan the entry names "
                f"({plan.path}) declares no re-run of what has landed at its point"
            )
    elif entry.supersedes is not None:
        raise LandingRefused(
            f"{where}: the entry supersedes {entry.supersedes}, but nothing has landed there"
        )

    _write_conditions(root, coordinates, digest, entry.conditions)
    for text in locks:
        envlock.store(root, text)
    chosen.keep(root, kept)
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
            if document["format"] == 1:
                # the plan it names is in `plans/` as named, and what its freeze names of
                # its choice is kept and bears the choice out
                _, plan_entry = chosen.plan_of(root, document, str(relative))
                chosen.kept(document, plan_entry, chosen.from_record(root), str(relative))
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


def _blobs(root, identifiers):
    """The content of each named blob, in the order asked, read by one `git cat-file --batch`
    process. The process answers each name with a line `<name> blob <bytes>`, the content,
    and a line feed."""
    if not identifiers:
        return []
    answered = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=root,
        check=True,
        capture_output=True,
        input="".join(f"{identifier}\n" for identifier in identifiers).encode("ascii"),
    ).stdout
    contents, at = [], 0
    for identifier in identifiers:
        end = answered.index(b"\n", at)
        said = answered[at:end].decode("ascii").split(" ")
        if said[:2] != [identifier, "blob"] or len(said) != 3:
            raise ValueError(f"git answered {' '.join(said)!r} where blob {identifier} was asked")
        start, size = end + 1, int(said[2])
        contents.append(answered[start : start + size])
        at = start + size + 1
    if at != len(answered):
        raise ValueError(f"git answered {len(answered) - at} bytes more than was asked for")
    return contents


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
    landed, entries = set(), []
    listed = _git(root, "ls-tree", "-r", "-z", base, "--", str(coords.RECORD))
    for line in filter(None, listed.split("\0")):
        about, name = line.split("\t", 1)  # `<mode> <type> <object>`, a tab, the path
        blob = about.split(" ")[2]
        parts = Path(name).parts
        if len(parts) == 10 and not parts[1].startswith(_OTHER_FOLDERS_PREFIX):
            entries.append(blob)
        elif parts[1] == reference.FOLDER.name and name.endswith(".json"):
            landed.add(REFERENCE_FORMAT)
    landed.update(json.loads(content).get("format") for content in _blobs(root, entries))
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
