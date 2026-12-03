"""`tbh hygiene`: check a repository tree against the public-repository rules."""

from pathlib import Path

from .. import hygiene


def _run(args):
    offences = hygiene.check_tree(args.root)
    for offence in offences:
        print(offence)
    return 1 if offences else 0


def register(commands):
    parser = commands.add_parser(
        "hygiene",
        help="check a repository tree against the public-repository rules",
        description=(
            "Report every private identifier, patch file, generated-data file and infrastructure "
            "definition among the files git tracks or would not ignore. Exit status 1 if any."
        ),
    )
    parser.add_argument("--root", required=True, type=Path, help="the repository to check")
    parser.set_defaults(handler=_run)
