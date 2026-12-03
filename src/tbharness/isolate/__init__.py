"""Isolation: the container a method process runs in, and the checks that it is one.

Every method process has five protections (PRD Non-Negotiable 5): no network access; no
credentials; its inputs read-only; one folder it can write to; and nothing else on its host
that it can read beyond its own environment and the algorithm's code. On a host that cannot
give all five the harness does not start the process, and nothing in this package, on the
command line or in the environment weakens that.

- `image`    the pinned base image and build tool (`isolation/base-image.toml`)
- `docker`   one description of a container, the runtime calls, and the read-back check
- `canary`   the preflight: a script run by the base image's own shell in the same container
- `outputs`  the walk of a method's output folder, which is data and never code
- `build`    adapter environments, built inside a container and mounted read-only
"""

NETWORK = "no network access"
CREDENTIALS = "no credentials"
READ_ONLY_INPUTS = "read-only inputs"
ONE_WRITABLE_FOLDER = "one writable folder"
NOTHING_ELSE_READABLE = "nothing else on the host readable"
PROTECTIONS = (
    NETWORK,
    CREDENTIALS,
    READ_ONLY_INPUTS,
    ONE_WRITABLE_FOLDER,
    NOTHING_ELSE_READABLE,
)
# Not one of the five, and checked with them: what makes the five hold against a process that
# tries to undo them, and what the launch itself asked for.
UNPRIVILEGED = "an unprivileged, capped process"
DEVICE = "the declared device"
AS_ASKED = "the container that was asked for"
