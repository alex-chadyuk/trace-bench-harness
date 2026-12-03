"""`tbh record check`: is the record of a harness checkout sound?"""

from pathlib import Path

from ..cli import add_group
from ..record import store


def _run_check(args):
    found = store.problems(args.root)
    for problem in found:
        print(problem)
    print(f"{len(store.entry_files(args.root))} entries, {len(found)} problems")
    return 1 if found else 0


def register(commands):
    record = commands.add_parser("record", help="the results record")
    group = add_group(record, "record_command")
    check = group.add_parser(
        "check",
        help="check every entry of the record, and every chain of entries",
        description=(
            "Reports every entry that states no format or is missing a field of its format, "
            "that is not written canonically, whose name does not carry the hash of its "
            "content or that does not sit at the coordinates it states; and every set of "
            "coordinates with two current entries or an entry with two successors. Exit "
            "status 1 if any."
        ),
    )
    check.add_argument("--root", required=True, type=Path, help="the harness checkout")
    check.set_defaults(handler=_run_check)
