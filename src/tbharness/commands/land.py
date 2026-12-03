"""`tbh land`: add a result to the record, or refuse, naming the fault."""

import json
from datetime import UTC, datetime
from pathlib import Path

from ..record import store
from ..transfer.local import FolderStore


def _run(args):
    with open(args.entry, encoding="utf-8") as handle:
        document = json.load(handle)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    path, landed = store.land(args.root, document, FolderStore(args.staging), args.rerun, now)
    print(f"{'landed' if landed else 'already landed, nothing changed'}: {path}")
    return 0


def register(commands):
    parser = commands.add_parser(
        "land",
        help="add a result to the record, or refuse, naming the fault",
        description=(
            "Checks a proposed entry and writes it into the record of a harness checkout. The "
            "entry's prediction files are first fetched from the staging store and hashed "
            "again. Refused, naming the fault: a missing field; a broken link between steps or "
            "between the freeze and the test read; a prediction file that is not staged or does "
            "not match its hash; a step that does not say where it ran; a second current entry "
            "at occupied coordinates; a re-run the plan does not declare. A landed entry is "
            "proposed to the owner in a pull request; it has landed for the record when that "
            "is merged."
        ),
    )
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.add_argument("--entry", required=True, type=Path, help="the proposed entry (JSON)")
    parser.add_argument(
        "--staging", required=True, type=Path, help="the folder store its prediction files are in"
    )
    parser.add_argument(
        "--rerun",
        required=True,
        choices=[store.RERUN_DECLARED, store.RERUN_NOT_DECLARED],
        help="whether the plan declares a re-run at the entry's coordinates",
    )
    parser.set_defaults(handler=_run)
