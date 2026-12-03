"""`tbh env`: adapter environments."""

import json
from pathlib import Path

from .. import declare, envlock
from ..cli import add_group
from ..isolate import build, image
from ..isolate.docker import Docker
from .host import GIB, add_caps


def _run_build(args):
    adapter = declare.find(args.root, args.adapter)
    base, tool = image.load(args.root)
    built, now = build.build(
        adapter,
        base,
        tool,
        Docker(),
        build.of_this_host(),
        int(args.memory_gib * GIB),
        args.processes,
        args.minutes * 60,
    )
    kept = envlock.store(args.root, built.lock)
    print(
        json.dumps(
            {
                "adapter": adapter.name,
                "environment": str(built.folder),
                "lock": kept,
                "built": "now" if now else "already built, nothing changed",
            },
            sort_keys=True,
        )
    )
    return 0


def register(commands):
    env = commands.add_parser(
        "env",
        help="adapter environments",
        description=(
            "Each adapter has an environment of its own, built by its tracked recipe inside a "
            "build container and mounted read-only into its method container."
        ),
    )
    group = add_group(env, "env_command")
    builder = group.add_parser(
        "build",
        help="build an adapter's environment from its tracked recipe, in a build container",
        description=(
            "Runs the adapter's recipe in the pinned base image, with the network, without "
            "credentials, and with one writable folder: the environment's own. Keeps the "
            "environment's lock under record/_env/ and prints its hash. Refused on a host "
            "whose instance metadata service answers a container. Linux only."
        ),
    )
    builder.add_argument("--root", required=True, type=Path, help="the harness checkout")
    builder.add_argument("--adapter", required=True, help="the adapter, e.g. floor")
    add_caps(builder, "--minutes", "the time cap of the build, in minutes")
    builder.set_defaults(handler=_run_build)
