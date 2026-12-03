"""`tbh import`: the import of the earlier harness's landed results."""

import json
from pathlib import Path

from ..cli import add_group
from ..importer import classify, index, source


def _exported(args):
    """The exported trees of the import's source, under `--tree`."""
    found = source.load(args.root, args.name)
    trees = {scenario: args.tree / folder for scenario, folder in found.trees.items()}
    for scenario, folder in trees.items():
        if not folder.is_dir():
            raise source.ImportRefused(
                f"{args.tree} holds no {scenario} tree ({folder.relative_to(args.tree)}); "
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
    for scenario, commands in built.items():
        records = sum(entry["records"] for entry in commands.values())
        print(f"{scenario}: {records} run records of {len(commands)} commands")
    print(f"{len(index.arguments(built))} pairs of command and argument; written to {args.out}")
    return 0


def _run_classify(args):
    trees = _exported(args)
    table = classify.load(args.root, args.name)
    counts = classify.check(table, index.build(trees), trees)
    print(json.dumps({"classified": sum(counts.values()), "by_class": counts}, sort_keys=True))
    print(f"{len(table['review'])} rows are marked for the owner's review")
    return 0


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
