"""Proposing the import: writing it into the checkout's record (plan D7).

No entry is proposed before the dry run of the whole import passes, and a dry run passes
only on a host that holds truth: it scores every held prediction file of rungs xs and s
again. The entries are committed from a checkout, which need not be that host. So a dry
run's report names everything it wrote by one hash (`dryrun.written_hash`), and `propose`
writes nothing unless it is given the report of a dry run that passed, made the checks this
checkout's dry run makes, and wrote what this host is about to write, by that hash.

What is written is what the dry run wrote under its own folder, through the same doors:
every entry through the record's landing, which checks its prediction files in the staging
store again and writes their receipts; every reference record; the first benchmarking
conditions; and the list of what is not imported, beside the import's tables
(`imports/<import>/not-imported.json`, in canonical JSON).

The report is a file, and nothing here can tell who wrote it: where it came from is stated
in the pull request that proposes the entries, for the owner to read.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .. import canon, coords, hygiene
from ..errors import Refusal
from ..record import declared, reference, store
from . import dryrun, referencerows, rootcause
from .source import IMPORTS, ImportRefused

NOT_IMPORTED = dryrun.NOT_IMPORTED  # the file's name under `imports/<import>/`


@dataclass(frozen=True)
class Proposal:
    """What a host would write of an import, with nothing written yet."""

    written: list  # `[(entry document, facts)]`, as the writer gives them
    records: list  # the reference records
    declared: dict  # `{declared.Block: conditions}`: the first benchmarking conditions
    not_imported: dict  # the document of `not-imported.json`
    wrote: dict  # `dryrun.written_hash` of the four


def proposal(importing):
    """What this host would write of the import, from the writer alone: nothing is staged,
    landed or scored. It is put together as the dry run puts it together, with every
    written entry taken as landing."""
    written, cell_reasons = dryrun._build(importing)
    imported_cells = {facts["cell"] for _, facts in written}
    sources = dryrun.score_sources(written)
    listed, _, _ = dryrun.accounted(importing, sources, cell_reasons, imported_cells)
    records, _, _, _ = referencerows.build(
        importing, importing.reference_table, written, listed.get(rootcause.VALIDATION_SCORING, [])
    )
    blocks = dryrun.first_conditions(written, written)
    stated = {
        block: next(iter(found.values())) for block, found in blocks.items() if len(found) == 1
    }
    not_imported = dryrun.not_imported_document(importing, listed)
    wrote = dryrun.written_hash(importing, written, records, stated, not_imported)
    return Proposal(written, records, stated, not_imported, wrote)


def _described(wrote):
    return (
        f"{wrote.get('entries')} entries, {wrote.get('reference_records')} reference records, "
        f"{wrote.get('benchmarking_conditions')} first benchmarking conditions and "
        f"{wrote.get('files_not_imported')} score files not imported ({wrote.get('hash')})"
    )


def check_passed(report, importing, wrote):
    """Refuse, naming the fault, unless `report` is the report of a dry run of this import
    that passed, that made exactly the checks this checkout's dry run makes, and that wrote
    what `wrote` names. Every count is read; the report's own `passes` is not taken alone."""
    what = "the report"
    if not isinstance(report, dict) or not isinstance(report.get("checks"), dict):
        raise ImportRefused(f"{what} is not the report of a dry run")
    here = (importing.source.name, importing.source.commit)
    if (report.get("import"), report.get("commit")) != here:
        raise ImportRefused(
            f"{what} is of the import {report.get('import')!r} at {report.get('commit')!r}, "
            f"not of {here[0]!r} at {here[1]!r}"
        )
    made, named = set(report["checks"]), set(dryrun.CHECKS)
    if made != named:
        other = [f"it did not make {name!r}" for name in sorted(named - made)]
        other += [f"it made {name!r}, which is not known here" for name in sorted(made - named)]
        raise ImportRefused(
            f"{what} is of a dry run that made other checks than this checkout's: "
            + "; ".join(other)
        )
    for name in dryrun.CHECKS:
        found = report["checks"][name]
        if not isinstance(found, dict) or type(found.get("count")) is not int:
            raise ImportRefused(f"{what} states no count for {name!r}")
        if found["count"] != 0:
            raise ImportRefused(
                f"{what} counts {found['count']} of {found.get('of')} under {name!r}; a dry "
                "run has passed when every count is zero"
            )
    if report.get("not_run_yet") != [] or report.get("passes") is not True:
        raise ImportRefused(f"{what} does not say that its dry run passed")
    stated = report.get(dryrun.WRITTEN)
    if not isinstance(stated, dict) or not canon.is_hash(stated.get("hash")):
        raise ImportRefused(
            f"{what} does not name what its dry run wrote by a hash: it is of a dry run of "
            "an earlier commit"
        )
    if stated != wrote:
        raise ImportRefused(
            "what this host would write is not what the dry run that passed wrote: here "
            f"{_described(wrote)}; there {_described(stated)}"
        )


def propose(importing, root, staging, now, report):
    """Write the import into the record of the checkout at `root`, given the report of a
    dry run that passed. Returns what was written, by kind, and what was there already.

    Nothing is written unless the report bears the proposal out (`check_passed`), the list
    of what is not imported holds no private identifier, and every prediction file an
    entry names is in the staging store. Then every entry lands through the record's own
    landing, and the record is checked whole. Writing the same import a second time
    changes nothing."""
    root = Path(root)
    found = proposal(importing)
    check_passed(report, importing, found.wrote)

    listing = IMPORTS / importing.source.name / NOT_IMPORTED
    text = canon.canonical(found.not_imported)
    private = hygiene.identifier_offences(text.decode("utf-8"))
    if private:
        _, kind, matched = private[0]
        raise ImportRefused(f"{listing} would hold a private identifier: {kind} ({matched!r})")
    if (root / listing).exists() and (root / listing).read_bytes() != text:
        raise ImportRefused(f"{listing} is there already and holds another list")

    # every prediction file is staged, before anything is written
    not_staged = []
    for document, facts in found.written:
        dryrun._stage(document, facts, staging, not_staged, [])
    if not_staged:
        raise ImportRefused(
            f"{len(not_staged)} prediction files are not in the staging store, so nothing "
            f"is written; the first: {sorted(not_staged)[0]}"
        )

    new = {"entries": 0, "reference_records": 0, "benchmarking_conditions": 0, "lists": 0}
    for document, facts in found.written:
        try:
            new["entries"] += store.land(root, document, staging, now)[1]
        except Refusal as fault:
            raise ImportRefused(
                f"{facts['cell']}: {fault}. {new['entries']} entries were written to "
                f"{root / coords.RECORD} before it, and are no proposal as they stand"
            ) from None
    for record in found.records:
        new["reference_records"] += reference.land(root, record)[1]
    source = dryrun.declared_by(importing)
    for block, entry_conditions in sorted(found.declared.items(), key=lambda i: i[0].named()):
        path = declared.declare(root, block, entry_conditions, source, None)
        new["benchmarking_conditions"] += path is not None
    if not (root / listing).exists():
        (root / listing).write_bytes(text)
        new["lists"] = 1

    problems = store.problems(root)
    if problems:
        raise ImportRefused(
            f"the record as written has {len(problems)} problems; the first: {problems[0]}"
        )
    return {"wrote": found.wrote, "new": new, "not_imported": listing.as_posix()}
