"""`tbh host`: this machine's marks, and whether it can run a method process."""

import json
from pathlib import Path

from .. import launch
from ..cli import add_group
from ..corpus import Corpus, fetch
from ..host import identity, marks
from ..isolate import build
from ..isolate.docker import Docker, IsolationRefused

GIB = 1024**3


def add_caps(parser, time_option, time_help):
    """The limits a container runs under: settings like any other, so each is required."""
    parser.add_argument(
        "--memory-gib", required=True, type=float, help="the hard memory cap, in GiB"
    )
    parser.add_argument("--processes", required=True, type=int, help="the process limit")
    parser.add_argument(time_option, required=True, type=int, help=time_help)


def _run_marks(args):
    kept = marks.of_this_host()
    print(
        json.dumps(
            {"host": identity.host_id(kept), "folder": str(kept.root), "marks": kept.listing()},
            indent=1,
            sort_keys=True,
        )
    )
    return 0


def _run_declare_truth(args):
    corpus = Corpus.parse(args.corpus)
    ran_method = fetch.declare_truth(marks.of_this_host(), corpus.name, launch.now())
    print(f"this host is marked as holding truth for {corpus.name}")
    if ran_method:
        print(
            "it is also marked as having run a method for that corpus: it can now neither run "
            "a method for it nor be given its truth by the harness"
        )
    return 0


def _run_check(args):
    caps = launch.Caps(int(args.memory_gib * GIB), args.processes, args.seconds, args.threads)
    try:
        report = launch.check_host(
            args.root, args.work, args.device == "gpu", caps, marks.of_this_host(), Docker()
        )
    except IsolationRefused as refusal:
        # What the process saw is shown before the refusal: a runtime can add to a container
        # what its configuration does not show, and the mount table is where that appears.
        if refusal.seen is not None:
            print(json.dumps(refusal.as_document(), indent=1, sort_keys=True))
        raise
    print(json.dumps(report, indent=1, sort_keys=True))
    build.refuse_token(report["metadata_service_to_a_container"])
    return 0


def register(commands):
    host = commands.add_parser(
        "host",
        help="this machine's marks, and whether it can run a method process",
        description=(
            "For a given corpus a host either runs methods or holds truth, never both and in "
            "neither order. Two kinds of mark, kept in one machine-wide folder and never "
            "removed, make the rule checkable."
        ),
    )
    group = add_group(host, "host_command")

    listing = group.add_parser("marks", help="show this host's identifier and its marks")
    listing.set_defaults(handler=_run_marks)

    declare = group.add_parser(
        "declare-truth",
        help="mark this host as holding truth for a corpus the harness did not fetch",
        description=(
            "For a machine that already holds truth for a corpus, as a laptop that has scored "
            "it does. No method process for that corpus is started on a marked host. There is "
            "no command that clears a mark."
        ),
    )
    declare.add_argument(
        "--corpus",
        required=True,
        help="the corpus, as <dataset>:instances/<rung>/<variant>/seed=<k>",
    )
    declare.set_defaults(handler=_run_declare_truth)

    check = group.add_parser(
        "check",
        help="run the preflight on its own: does this host give a method its protections?",
        description=(
            "Runs, in a container made exactly as a method's is, a script that tries what a "
            "cheating method would try: the network, the instance metadata address, a "
            "credential, a write outside its one folder, a read of files planted in the "
            "checkout, the home folder and the marks folder; a socket or a device of "
            "the host. Prints the container's configuration and what was seen from inside. "
            "On a host that does not give a protection it prints every fault and what the "
            "process saw, its mount table included, and refuses. Linux only."
        ),
    )
    check.add_argument("--root", required=True, type=Path, help="the harness checkout")
    check.add_argument(
        "--device",
        required=True,
        choices=["none", "gpu"],
        help="whether the container is given the graphics device, which must then be visible",
    )
    check.add_argument("--work", required=True, type=Path, help="a new folder for the check")
    add_caps(check, "--seconds", "the time cap of the preflight, in seconds")
    check.add_argument("--threads", required=True, type=int, help="the thread count variables")
    check.set_defaults(handler=_run_check)
