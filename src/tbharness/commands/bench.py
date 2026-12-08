"""`tbh bench`: benchmark versions and their scoring environments."""

import json
from pathlib import Path

from .. import envlock
from ..bench import envs, pins, summarycheck
from ..cli import add_group


def _pin(args):
    return pins.pin(args.root, args.benchmark)


def _environment(args):
    """The scoring environment the named scenario is scored in at the named version."""
    return _pin(args).scored_in(args.scenario)


def _run_env_build(args):
    print(json.dumps(envs.build(args.root, _environment(args)), sort_keys=True))
    return 0


def _run_env_check(args):
    print(json.dumps(envs.check(_environment(args)), sort_keys=True))
    return 0


def _run_env_lock(args):
    kept = envlock.store(args.root, envs.lock(_environment(args)))
    print(json.dumps({"environment": _environment(args).name, "lock": kept}, sort_keys=True))
    return 0


def _run_check_summary(args):
    pin = _pin(args)
    document, differing = summarycheck.run(args.root, pin)
    summarycheck.write(summarycheck.kept_path(args.root, pin), document)
    for index, field, kept, ours in differing:
        print(f"vector {index}: {field}: the benchmark gives {kept}, the harness {ours}")
    n_values = len(document["vectors"]) * (len(summarycheck.FIELDS) + 1)
    print(
        f"{len(differing)} of {n_values} values differ over {len(document['vectors'])} vectors; "
        f"kept in {pin.folder / summarycheck.KEPT_FILE}"
    )
    return 1 if differing else 0


def _common(parser):
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.add_argument("--benchmark", required=True, help="the benchmark version, e.g. 0.3.0")


def _of_a_scenario(parser):
    _common(parser)
    parser.add_argument(
        "--scenario",
        required=True,
        help=(
            "the scenario whose scoring environment is meant, e.g. structure-population: the version's "
            "own, unless benchmarks/pins.toml gives the scenario another"
        ),
    )


def register(commands):
    bench = commands.add_parser(
        "bench",
        help="benchmark versions and their scoring environments",
        description=(
            "Each benchmark version is scored in a conda environment of its own, which holds "
            "exactly that version of the benchmark. A scenario may be given an environment of "
            "its own for a version, which holds the same benchmark under another interpreter. "
            "The harness's own environment holds none."
        ),
    )
    group = add_group(bench, "bench_command")

    env = group.add_parser("env", help="build or check a scoring environment")
    env_group = add_group(env, "env_command")
    build = env_group.add_parser(
        "build",
        help="build a scenario's scoring environment from its tracked recipe, then check it",
    )
    _of_a_scenario(build)
    build.set_defaults(handler=_run_env_build)
    check = env_group.add_parser(
        "check",
        help="check that a scoring environment holds exactly the pinned benchmark",
        description=(
            "Refuses unless exactly one benchmark distribution is installed, from the pinned "
            "commit of the pinned repository, not as an editable install, under the minor "
            "version of Python the pin table states for the environment."
        ),
    )
    _of_a_scenario(check)
    check.set_defaults(handler=_run_env_check)
    lock = env_group.add_parser(
        "lock",
        help="keep the scoring environment's lock in the record and print its hash",
        description=(
            "Lists what the scoring environment holds, as its own interpreter reports it, and "
            "keeps the list under record/_env/, named by content hash. A step's manifest "
            "names its environment by that hash."
        ),
    )
    _of_a_scenario(lock)
    lock.set_defaults(handler=_run_env_lock)

    check_summary = group.add_parser(
        "check-summary",
        help="check the harness's five-seed summary against the benchmark's own",
        description=(
            "Runs the benchmark's headline function, in every scoring environment of the "
            "version, on a fixed set of vectors; compares it bit for bit with the harness's "
            "five-seed summary; and writes the vectors and the benchmark's answers, as hexadecimal "
            "floats, to benchmarks/<version>/summary-check.json. Exit status 1 if any value "
            "differs."
        ),
    )
    _common(check_summary)
    check_summary.set_defaults(handler=_run_check_summary)
