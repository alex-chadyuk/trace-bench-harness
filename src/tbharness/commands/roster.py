"""`tbh roster`: the algorithms this harness can run."""

import json
from pathlib import Path

from .. import declare


def _run(args):
    rows = []
    for adapter in declare.every(args.root).values():
        for entry in adapter.entries:
            rows.append(
                {
                    "entry": entry.name,
                    "scenario": entry.scenario,
                    "information_class": entry.information_class,
                    "emits": entry.emits,
                    "adapter": adapter.name,
                    "version": adapter.version,
                    "form": adapter.form,
                    "licence": adapter.licence,
                }
            )
    print(json.dumps(sorted(rows, key=lambda row: (row["scenario"], row["entry"])), indent=1))
    return 0


def register(commands):
    parser = commands.add_parser(
        "roster",
        help="list the algorithms this harness can run",
        description=(
            "Every roster entry that an adapter under adapters/ registers, read from the "
            "adapters' declarations. Adding an algorithm adds a folder there and edits "
            "nothing else."
        ),
    )
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.set_defaults(handler=_run)
