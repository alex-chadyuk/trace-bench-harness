"""`tbh describe`: write what a planned run's hosts must provide and do."""

from pathlib import Path

from .. import canon, describe
from .. import plan as plans
from ..errors import Refusal


def _run(args):
    resolution = plans.resolve(args.root, plans.load(args.root, args.plan))
    document = describe.describe(args.root, resolution)
    if args.out.exists():
        raise Refusal(f"{args.out} already exists; a run's description is written once")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(canon.canonical(document))
    sides = ", ".join(f"host {host['host']} ({host['side']})" for host in document["hosts"])
    print(
        f"{describe.run_id(document)}: {len(document['points'])} points to run on {sides}; "
        f"{len(document['not_run'])} not run here; written to {args.out}"
    )
    return 0


def register(commands):
    parser = commands.add_parser(
        "describe",
        help="write what a planned run's hosts must provide and do",
        description=(
            "Writes one description of the run a plan asks for. For each host the run needs, "
            "numbered and not named: the environments to build, the inputs to fetch, and its "
            "steps in order, with which of them read truth, the exact command of every method "
            "process with every setting explicit, both caps with their estimates, and the "
            "waits. It names no host, account or storage location. A run that would put a "
            "method step and a truth-reading step of one corpus on one host is refused, "
            "naming the step. Points that have landed are reused and listed as not run here."
        ),
    )
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.add_argument("--plan", required=True, type=Path, help="the plan, under plans/")
    parser.add_argument("--out", required=True, type=Path, help="where to write the description")
    parser.set_defaults(handler=_run)
