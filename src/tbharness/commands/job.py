"""`tbh job`: carry out one host's part of a described run, and collect its results."""

import json
from pathlib import Path

from .. import canon, coords, describe, freeze, job, manifest
from ..cli import add_group
from ..transfer.local import FolderStore

OFF_CLOUD = "off-cloud"
# the exit status of `tbh job exec` where a point of the host's part is recorded as not run:
# neither a clean end (0), nor a refusal (1), nor a line that does not parse (2)
NOT_RUN_STATUS = 3


def _description(path):
    with open(path, encoding="utf-8") as handle:
        return describe.check(json.load(handle))


def _place(text):
    """`replica:<name>` as given; `off-cloud` as a manifest writes it."""
    return manifest.OFF_CLOUD if text == OFF_CLOUD else text


def _run_exec(args):
    report = job.run(
        _description(args.description),
        args.host,
        args.store,
        _place(args.place),
        args.work,
        args.cache,
        job.this_host(args.root),
    )
    print(json.dumps(report, indent=1, sort_keys=True))
    ended = f"host {args.host} of {report['run']}: {report['ended']}"
    if not report["not_run"]:
        print(ended)
        return 0
    # said last, so that the end of a host's output shows what did not run
    for found in report["not_run"]:
        print(f"not run: {found['point']}, at split {found['split']}: {found['reason']}")
        for line in found.get("said", "").splitlines():
            print(f"    {line}")
        if "scored_entry_stays" in found:
            print(
                f"    this was a declared re-run of {found['scored_entry_stays']}, which stays "
                "the point's state; the same plan, run again, tries the re-run again"
            )
    count = len(report["not_run"])
    print(f"{ended}, with {count} point{'s' if count > 1 else ''} not run")
    return NOT_RUN_STATUS


def _run_collect(args):
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "staging").mkdir(exist_ok=True)
    document = _description(args.description)
    found, freezes = job.collect(
        document, args.store, FolderStore(args.out / "staging"), args.out / "scratch"
    )
    for name in sorted(freezes):
        path = args.out / freeze.committed_path(freezes[name])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(canon.canonical(freezes[name]))
        print(f"freeze, to be committed and pushed before test is read: {path}")
    for index, name in enumerate(sorted(found)):
        if found[name] is None:
            print(f"no result yet: {name}")
            continue
        path = args.out / "entries" / f"{index:04d}-{coords.entry_slug(name)}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(canon.canonical(found[name]))
        declared = "declared" if document["points"][name]["label"] == "rerun" else "not-declared"
        print(
            f"tbh land --root <checkout> --entry {path} --staging {args.out / 'staging'} "
            f"--rerun {declared}"
        )
    return 0


def register(commands):
    parser = commands.add_parser(
        "job",
        help="carry out one host's part of a described run, and collect its results",
        description=(
            "A run is described once (tbh describe) and carried out by its hosts, each given "
            "its number in the description and the location of the transfer store through "
            "which the hosts pass files to each other."
        ),
    )
    group = add_group(parser, "job_command")

    execute = group.add_parser(
        "exec",
        help="carry out this host's steps of a described run",
        description=(
            "Carries out the steps the description lists for one host, in order. A method "
            "host never reads truth and a truth host never runs a method; the host's marks "
            "are checked before each. A step that was done before is skipped, on this host or "
            "on another given the same number, so a stopped host is started again with the "
            "same line. A wait for another host that passes its cap ends the host cleanly. "
            "A method process that fails or is stopped at a cap does not stop the host: its "
            "point is recorded as not run and the others go on. The host then names each "
            f"such point last, with what the process last said, and exits {NOT_RUN_STATUS}."
        ),
    )
    execute.add_argument("--root", required=True, type=Path, help="the harness checkout")
    execute.add_argument("--description", required=True, type=Path, help="the run's description")
    execute.add_argument("--host", required=True, type=int, help="this host's number in it")
    execute.add_argument(
        "--store",
        required=True,
        help="the transfer store: a folder, or an object-store location; recorded nowhere",
    )
    execute.add_argument(
        "--place",
        required=True,
        help=f"where this host is: replica:<name>, or {OFF_CLOUD}",
    )
    execute.add_argument("--work", required=True, type=Path, help="a folder for the run's files")
    execute.add_argument(
        "--cache", required=True, type=Path, help="the folder corpora are fetched to"
    )
    execute.set_defaults(handler=_run_exec)

    collect = group.add_parser(
        "collect",
        help="fetch a run's proposed entries and their files, ready for tbh land",
        description=(
            "Reads the results area of the transfer store. Writes each proposed entry under "
            "<out>/entries, and copies its prediction files and environment locks, each "
            "checked against its content hash, into the folder store <out>/staging. Prints "
            "the tbh land line of each. Where the plan requires committed freezes, writes "
            "each freeze under <out>/record/_freezes, at the path it is committed at. Lands "
            "nothing."
        ),
    )
    collect.add_argument("--description", required=True, type=Path, help="the run's description")
    collect.add_argument("--store", required=True, help="the transfer store's location")
    collect.add_argument("--out", required=True, type=Path, help="a folder for what is fetched")
    collect.set_defaults(handler=_run_collect)
