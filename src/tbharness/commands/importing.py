"""`tbh import`: the import of the earlier harness's landed results."""

import hashlib
import json
import shutil
from pathlib import Path

from .. import coords
from ..bench import call, pins
from ..cli import add_group
from ..importer import (
    classify,
    dryrun,
    entries,
    index,
    proposing,
    referencerows,
    reruns,
    rootcause,
    source,
    targets,
)
from ..scenarios import structure_population as structure
from ..transfer import local, objectstore


def _exported(args):
    """The exported trees of the import's source, under `--tree`."""
    found = source.load(args.root, args.name)
    trees = {tree: args.tree / folder for tree, folder in found.trees.items()}
    for tree, folder in trees.items():
        if not folder.is_dir():
            raise source.ImportRefused(
                f"{args.tree} holds no {tree} tree ({folder.relative_to(args.tree)}); "
                "export the tag first: tbh import export"
            )
    return trees


def _run_export(args):
    found = source.load(args.root, args.name)
    trees = source.export(found, args.clone, args.tree)
    print(f"exported {found.tag} ({found.commit[:16]}) to {args.tree}: {sorted(trees)}")
    return 0


def _run_index(args):
    built = index.build(_exported(args))
    if args.out.exists():
        raise source.ImportRefused(f"{args.out} already exists")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(built, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    for tree, commands in built.items():
        records = sum(entry["records"] for entry in commands.values())
        print(f"{tree}: {records} run records of {len(commands)} commands")
    print(f"{len(index.arguments(built))} pairs of command and argument; written to {args.out}")
    return 0


def _run_classify(args):
    trees = _exported(args)
    table = classify.load(args.root, args.name)
    counts = classify.check(table, index.build(trees), trees)
    print(json.dumps({"classified": sum(counts.values()), "by_class": counts}, sort_keys=True))
    still_open = classify.open_questions(table)
    print(
        f"{len(table['review'])} review items: {len(table['review']) - len(still_open)} ruled, "
        f"{len(still_open)} open"
    )
    return 0


def _run_targets(args):
    trees = _exported(args)
    table = targets.load(args.root, args.name)
    counts = targets.check(table, classify.load(args.root, args.name), trees[targets.TREE])
    print(json.dumps(counts, sort_keys=True))
    return 0


def _rescorer(args):
    """Scores a held prediction file again, in the scoring environment its scenario is
    scored in at the entry's benchmark version, against the corpus's truth under `--truth`. None where that corpus is
    not there with the truth its scenario's scorer reads: the scoring target for structure,
    the labelled cases for root cause, and per trace also the trace labels and the request
    view. A corpus fetched for one scenario holds a part of the
    other's folders, so the file is asked for and not its folder."""
    work = args.out / "rescored"
    scored = {}  # a prediction that two entries hold is scored once

    def rescore(document, scored_object, file):
        where = document["coordinates"]
        truth = args.truth / where["rung"] / where["variant"] / f"seed={where['seed']}"
        if where["scenario"] in rootcause.SCENARIOS.values():
            if not rootcause.truth_held(truth, scored_object):
                return None
            name, arguments = rootcause.call(document, scored_object, file)
        else:
            if not (truth / "graphs" / "scoring-target.json").is_file():
                return None
            name, arguments = structure.call(
                scored_object, file.name, document["conditions"]["grain"]
            )
        once = (str(truth), where["scenario"], name, json.dumps(arguments, sort_keys=True))
        once += (str(file),)
        if once in scored:
            return json.loads(scored[once])
        folder = work / file.parent.name / where["rung"] / f"seed={where['seed']}"
        folder.mkdir(parents=True, exist_ok=True)
        given = folder / f"{file.stem}.args.json"
        given.write_text(json.dumps(arguments, sort_keys=True), encoding="utf-8")
        result = call.score(
            args.root,
            pins.pin(args.root, where["benchmark"]),
            where["scenario"],
            name,
            file.parent,
            truth,
            given,
            folder / f"{file.stem}.score.json",
        )
        scored[once] = json.dumps(result["output"])
        return result["output"]

    return rescore


def _pooler(args):
    """Pools groups of carried scores as the earlier root-cause tables did, by a call of
    the scenario's scoring program in its scoring environment. Each score is written to a
    file named by its hash, the call is given the groups as lists of those names, and no
    truth: the folder it is told to read truth from is empty."""
    work = args.out / "pooled"
    calls = []

    def pool(benchmark, scenario, name, groups, more):
        for folder in ("scores", "no-truth"):
            (work / folder).mkdir(parents=True, exist_ok=True)
        named = {}
        for group, scores in groups.items():
            named[group] = []
            for score in scores:
                data = json.dumps(score, sort_keys=True).encode()
                file = hashlib.sha256(data).hexdigest() + ".json"
                if not (work / "scores" / file).exists():
                    (work / "scores" / file).write_bytes(data)
                named[group].append(file)
        calls.append(name)
        given = work / f"call-{len(calls)}.args.json"
        given.write_text(json.dumps({"groups": named, **more}, sort_keys=True), encoding="utf-8")
        result = call.score(
            args.root,
            pins.pin(args.root, benchmark),
            scenario,
            name,
            work / "scores",
            work / "no-truth",
            given,
            work / f"call-{len(calls)}.pooled.json",
        )
        return result["output"]

    return pool


def _reference_scorer(args):
    """Runs one call of a root-cause scoring program against a corpus's truth under
    `--truth`, for a reference row: the files it is given are copied, under the names the
    call's arguments use, into a folder of their own, which is what the call reads as its
    predictions. None where the corpus is not there with the truth the scored object's
    scorer reads."""
    work = args.out / "rescored-reference"
    calls = []

    def score(benchmark, scenario, corpus, scored_object, name, files, arguments):
        truth = args.truth / corpus["rung"] / corpus["variant"] / f"seed={corpus['seed']}"
        if not rootcause.truth_held(truth, scored_object):
            return None
        calls.append(name)
        folder = work / scenario / corpus["rung"] / f"seed={corpus['seed']}" / f"call-{len(calls)}"
        (folder / "predictions").mkdir(parents=True)
        for file_name, path in files.items():
            shutil.copyfile(path, folder / "predictions" / file_name)
        given = folder / "args.json"
        given.write_text(json.dumps(arguments, sort_keys=True), encoding="utf-8")
        result = call.score(
            args.root,
            pins.pin(args.root, benchmark),
            scenario,
            name,
            folder / "predictions",
            truth,
            given,
            folder / "score.json",
        )
        return result["output"]

    return score


def _importing(args):
    """The import a command writes: its tables, the exported tag and the held files."""
    _exported(args)
    if not coords.is_time(args.now):
        raise source.ImportRefused(f"--now {args.now!r} is not a UTC time, YYYY-MM-DDTHH:MM:SSZ")
    if not args.held.is_dir():
        raise source.ImportRefused(f"{args.held} is not a folder")
    return entries.Import(
        source.load(args.root, args.name),
        classify.load(args.root, args.name),
        reruns.load(args.root, args.name),
        targets.load(args.root, args.name),
        referencerows.load(args.root, args.name),
        args.tree,
        args.held,
    )


def _staging(args, scratch):
    """The staging store a command was given: a folder, or an object-store location whose
    fetched files are kept under `scratch`."""
    if objectstore.is_location(args.staging):
        return objectstore.ObjectArea(args.staging, scratch)
    return local.FolderStore(Path(args.staging))


def _run_dry_run(args):
    importing = _importing(args)
    staging = _staging(args, args.out / "staged")
    report = dryrun.run(
        importing,
        args.out,
        staging,
        args.now,
        _rescorer(args),
        _pooler(args),
        _reference_scorer(args),
    )
    print(
        f"{report['cells']} landed cells, {report['per_sequence_scores']} per-sequence scores "
        f"under the scenario's truth rule and {report['configurations']} landed root-cause "
        f"configurations; {report['entries']} entries written to {args.out}; "
        f"{report['score_files']['listed as not imported']} of "
        f"{report['score_files']['in the tag']} score files listed as not imported"
    )
    for name, found in report["checks"].items():
        print(f"{found['count']:6d}  {name} (of {found['of']})")
        for example in found["examples"]:
            print(f"        {example}")
    for name, found in report["reported"].items():
        print(f"reported, not a check: {name}: {json.dumps(found, sort_keys=True)}")
    for name in report["not_run_yet"]:
        print(f"not run yet: {name}")
    print(_written(report[dryrun.WRITTEN]))
    return 0 if report["passes"] else 1


def _run_propose(args):
    importing = _importing(args)
    try:
        report = json.loads(args.passed.read_text(encoding="utf-8"))
    except (OSError, ValueError) as fault:
        raise source.ImportRefused(f"{args.passed} cannot be read as a report: {fault}") from None
    if args.work.exists() and any(args.work.iterdir()):
        raise source.ImportRefused(f"{args.work} is not empty; --work is a new folder")
    args.work.mkdir(parents=True, exist_ok=True)
    done = proposing.propose(importing, args.root, _staging(args, args.work), args.now, report)
    new = done["new"]
    print(_written(done["wrote"]))
    print(
        f"new under {coords.RECORD}/: {new['entries']} entries, {new['reference_records']} "
        f"reference records and {new['benchmarking_conditions']} first benchmarking "
        f"conditions; {done['not_imported']}: {'written' if new['lists'] else 'there already'}"
    )
    return 0


def _written(wrote):
    return (
        f"written: {wrote['entries']} entries, {wrote['reference_records']} reference records, "
        f"{wrote['benchmarking_conditions']} first benchmarking conditions and "
        f"{wrote['files_not_imported']} score files listed as not imported; together "
        f"{wrote['hash']}"
    )


def _common(parser):
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.add_argument("--name", required=True, help="the import, a folder under imports/")
    parser.add_argument(
        "--tree", required=True, type=Path, help="the folder the tag is exported to"
    )


def register(commands):
    parser = commands.add_parser(
        "import",
        help="the import of the earlier harness's landed results",
        description=(
            "The earlier harness's results are imported from one tagged commit of its "
            "repository, as entries at adapter version 0. The import reads tracked files of "
            "that commit only, and stops at anything its classification does not name."
        ),
    )
    group = add_group(parser, "import_command")

    export = group.add_parser(
        "export",
        help="write the tag's tracked result files to a new folder",
        description=(
            "Exports the result trees of the import's source commit from a local clone that "
            "holds it. The clone's working tree is not read."
        ),
    )
    _common(export)
    export.add_argument(
        "--clone", required=True, type=Path, help="a local clone that holds the commit"
    )
    export.set_defaults(handler=_run_export)

    indexed = group.add_parser(
        "index",
        help="list every run record of the exported tag, by command and argument",
        description=(
            "Writes the index to --out, outside the repository: it holds values of the "
            "earlier harness's arguments, local paths among them, and is never tracked."
        ),
    )
    _common(indexed)
    indexed.add_argument("--out", required=True, type=Path, help="where to write the index")
    indexed.set_defaults(handler=_run_index)

    classified = group.add_parser(
        "classify",
        help="check the classification against the exported tag; refuse what it does not cover",
        description=(
            "Refuses, naming it: an argument of the tag's records that the classification "
            "does not name; a row of the classification that no record matches; and a value "
            "that would be kept in an entry and holds a path or a private identifier."
        ),
    )
    _common(classified)
    classified.set_defaults(handler=_run_classify)

    targeted = group.add_parser(
        "targets",
        help="check the root-cause roster and its target configurations against the tag",
        description=(
            "Refuses, naming it: a landed root-cause score file in a folder the targets "
            "table does not name; a configuration the table names that is landed nowhere; "
            "an axis of a roster entry without exactly one target; and a rank record that "
            "states another value of a setting than the table gives its configuration."
        ),
    )
    _common(targeted)
    targeted.set_defaults(handler=_run_targets)

    dry = group.add_parser(
        "dry-run",
        help="write the whole import to a new scratch folder and check it",
        description=(
            "Writes every entry the import would propose under --out, through the record's "
            "own landing, with not-imported.json and report.json beside them, and prints one "
            "count per check. Every count must be zero before an entry is proposed; the "
            "exit status is 1 until then. Nothing is written into the repository. Held "
            "prediction files are scored again where --truth holds their corpus, and one of "
            "rung xs or s that is not scored again is counted. The "
            "earlier root-cause tables are pooled again from the entries' scores, so the "
            "host that runs this holds truth and has built the scoring environment of each "
            "scenario."
        ),
    )
    _common(dry)
    dry.add_argument(
        "--held",
        required=True,
        type=Path,
        help="the folder that holds prediction files, laid out as the earlier work folders",
    )
    dry.add_argument(
        "--staging",
        required=True,
        help=(
            "the staging store the held files are put in and the others are looked for in: "
            "a folder, or an object-store location"
        ),
    )
    dry.add_argument(
        "--truth",
        required=True,
        type=Path,
        help="corpora with their truth, as <rung>/<variant>/seed=<k>; others are not re-scored",
    )
    dry.add_argument("--out", required=True, type=Path, help="a new folder for the dry run")
    dry.add_argument(
        "--now", required=True, help="the time the staged files' receipts carry (UTC, ...Z)"
    )
    dry.set_defaults(handler=_run_dry_run)

    proposed = group.add_parser(
        "propose",
        help="write the import into this checkout's record, given a dry run that passed",
        description=(
            "Writes every entry of the import into the record of this checkout through the "
            "record's own landing, with the reference records, the first benchmarking "
            "conditions and, under imports/, the list of what is not imported. It is given "
            "the report of a dry run that passed, and refuses unless that dry run made the "
            "checks this checkout's makes and wrote what this host is about to write: a "
            "report names that by one hash, which does not depend on the host or the time. "
            "So the dry run may have passed on another host, one that holds truth. Nothing "
            "is scored here. What is written is proposed in a pull request."
        ),
    )
    _common(proposed)
    proposed.add_argument(
        "--held",
        required=True,
        type=Path,
        help="the folder that holds prediction files, laid out as the earlier work folders",
    )
    proposed.add_argument(
        "--staging",
        required=True,
        help="the staging store the prediction files are in: a folder, or an object-store location",
    )
    proposed.add_argument(
        "--passed",
        required=True,
        type=Path,
        help="report.json of a dry run of this import that passed",
    )
    proposed.add_argument(
        "--work",
        required=True,
        type=Path,
        help="a new folder, for files fetched from an object-store staging store",
    )
    proposed.add_argument(
        "--now", required=True, help="the time the staged files' receipts carry (UTC, ...Z)"
    )
    proposed.set_defaults(handler=_run_propose)
