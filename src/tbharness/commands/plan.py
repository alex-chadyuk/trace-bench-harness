"""`tbh plan`: read a plan and say what running it would do."""

import json
from pathlib import Path

from .. import plan as plans
from ..cli import add_group


def _run_resolve(args):
    resolution = plans.resolve(args.root, plans.load(args.root, args.plan))
    points = [
        {
            "point": point.name,
            "label": point.label,
            "route": point.route,
            "reason": point.reason,
            "supersedes": point.supersedes,
        }
        for point in resolution.points
    ]
    counts = {label: len(resolution.labelled(label)) for label in plans.LABELS}
    print(
        json.dumps(
            {
                "plan": {"path": resolution.plan.path, "hash": resolution.plan.hash},
                "method_hosts": resolution.method_hosts,
                "counts": counts,
                "points": points,
            },
            indent=1,
            sort_keys=True,
        )
    )
    return 0


def register(commands):
    plan = commands.add_parser(
        "plan",
        help="read a plan and say what running it would do",
        description=(
            "A plan is a dated file under plans/. It states what will be run, and the rule "
            "by which every choice is made on validation, before any run."
        ),
    )
    group = add_group(plan, "plan_command")
    resolve = group.add_parser(
        "resolve",
        help="label every point a plan names: run, reuse, rerun, needs-declared-rerun, refuse",
        description=(
            "Reads the plan, the adapters' declarations and the record. A point at which a "
            "result of the plan's adapter version has landed is reused and not run again; a "
            "re-run is run only where the plan declares it. Refuses, naming the setting, a "
            "plan that leaves a declared setting neither fixed nor swept, or that states no "
            "rule for the cut of an entry that emits scores; and a benchmarking plan that "
            "names other conditions than an entry's block has declared without saying that it "
            "replaces them."
        ),
    )
    resolve.add_argument("--root", required=True, type=Path, help="the harness checkout")
    resolve.add_argument("--plan", required=True, type=Path, help="the plan, under plans/")
    resolve.set_defaults(handler=_run_resolve)
