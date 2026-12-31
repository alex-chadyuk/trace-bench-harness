"""Adapter environments: built inside a container, used read-only.

An adapter's environment is built by its own tracked recipe, `<recipe folder>/build.sh
<prefix>`. A recipe runs third-party install code with the network, and on a cloud host the
harness's user sits beside the instance's credentials. So the recipe runs in a build
container: the pinned base image, the network, no credentials, and one writable folder, the
environment's own. The harness adds one tool, a pinned static `micromamba`, and a public
certificate bundle.

    /opt/tbharness/envs/<adapter>-<key>/env/        the conda environment (the prefix)
    /opt/tbharness/envs/<adapter>-<key>/lock.txt    what it holds, from its own interpreter
    /opt/tbharness/envs/<adapter>-<key>/COMPLETE    written last

`key` is a hash of the recipe folder, the base image's digest and the build tool's hash, so a
change to any of them is a new environment. The folder is mounted read-only into the method
container at the same path, because a conda environment cannot be moved. Building in the base
image means the environment and the method container share one C library.

A build container can reach whatever its host's network can, and on a cloud instance that
includes the address that hands out the instance's credentials unless the instance limits
that service to one network hop. The build asks that address for a token first, from a
container, and refuses the host if it is given one.
"""

from __future__ import annotations

import hashlib
import json
import os
import pwd
import shutil
import ssl
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .. import canon, envlock
from ..errors import Refusal
from .docker import NETWORK_BRIDGE, Container, Mount, RuntimeRefused, created

PREFIX = "env"
LOCK = "lock.txt"
COMPLETE = "COMPLETE"
SCRATCH = "build"
TOOLS = ".tools"
_RECIPE = "/tbh/recipe"
_TOOL = "/tbh/tools/micromamba"
# Where a Debian or Ubuntu system keeps its certificate bundle: the build tool looks there
# and nowhere a variable could point it.
_CERTIFICATES = "/etc/ssl/certs/ca-certificates.crt"
_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
_PROBE_SECONDS = 60
_PROBE_MEMORY = 256 * 1024 * 1024
_PROBE_PROCESSES = 64

# Run by the base image's shell: the recipe, then two steps of the harness's own.
_BUILD = r"""
set -euo pipefail
prefix="$1"; lock="$2"; probe="$3"
bash __RECIPE__/build.sh "$prefix"
"$prefix/bin/python" -m compileall -q "$prefix/lib" >/dev/null 2>&1 || true
"$prefix/bin/python" -I -c "$probe" > "$lock"
""".replace("__RECIPE__", _RECIPE)

# Ask the instance metadata service for a credential token, as a container on the host's
# bridge network would. Prints the first line of the answer, or why there was none. The
# request is a complete one (a length of zero is stated), so that a service that can be
# reached answers with the token and is not mistaken for one that cannot.
_METADATA = r"""
exec 3<>/dev/tcp/169.254.169.254/80 || { echo "no connection"; exit 0; }
printf 'PUT /latest/api/token HTTP/1.1\r\nHost: 169.254.169.254\r\n' >&3
printf 'X-aws-ec2-metadata-token-ttl-seconds: 60\r\nContent-Length: 0\r\n' >&3
printf 'Connection: close\r\n\r\n' >&3
if IFS= read -r -t 5 answer <&3; then printf '%s\n' "$answer"; else echo "no answer"; fi
"""


class BuildRefused(Refusal):
    """An environment is not built, could not be built, or its host is not fit to build on."""


def fixed_root():
    """Where adapter environments live. Fixed in code: the path is part of every environment
    built under it."""
    return Path("/opt", "tbharness", "envs")


def user():
    """`<uid>:<gid>` of the harness's own user, which every container runs as."""
    if os.getuid() == 0:
        raise BuildRefused("the harness does not run a container as root; run it as a user")
    return f"{os.getuid()}:{os.getgid()}"


def home():
    """The home folder of the harness's user, from the account database."""
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


@dataclass(frozen=True)
class Built:
    folder: Path
    lock_hash: str
    lock: str

    @property
    def prefix(self):
        return self.folder / PREFIX

    @property
    def python(self):
        return self.prefix / "bin" / "python"


class Environments:
    """The adapter environments under one folder. `of_this_host()` is the one a sub-command
    uses."""

    def __init__(self, root):
        self.root = Path(root)

    def require_folder(self):
        if self.root.is_symlink() or not self.root.is_dir():
            raise BuildRefused(
                f"the environments folder {self.root} does not exist. It is created once per "
                f"machine, by an administrator, and owned by the user that runs the harness: "
                f"sudo install -d -o <user> -m 0755 {self.root}"
            )
        if not os.access(self.root, os.W_OK | os.X_OK):
            raise BuildRefused(f"the environments folder {self.root} is not writable by this user")
        return self.root

    def key(self, adapter, image, tool):
        recipe = canon.folder_hash(adapter.environment_folder)
        return canon.hash_of([recipe, image.digest, tool.sha256]).removeprefix(canon.PREFIX)[:16]

    def folder(self, adapter, image, tool):
        return self.require_folder() / f"{adapter.name}-{self.key(adapter, image, tool)}"

    def built(self, adapter, image, tool):
        """The adapter's environment, which must be built and complete."""
        folder = self.folder(adapter, image, tool)
        if not (folder / COMPLETE).is_file():
            raise BuildRefused(
                f"the environment of adapter {adapter.name} is not built ({folder}); build it "
                f"with: tbh env build --root <harness checkout> --adapter {adapter.name} ..."
            )
        lock = (folder / LOCK).read_text(encoding="utf-8")
        found = Built(folder, envlock.lock_hash(lock), lock)
        stated = json.loads((folder / COMPLETE).read_text(encoding="utf-8"))
        if stated.get("lock") != found.lock_hash or not found.python.exists():
            raise BuildRefused(f"{folder} is not the environment its {COMPLETE} file describes")
        return found


def of_this_host():
    return Environments(fixed_root())


def certificates():
    """A public certificate bundle for the build container: the one this interpreter trusts."""
    paths = ssl.get_default_verify_paths()
    for candidate in (paths.cafile, paths.openssl_cafile):
        if candidate and Path(candidate).is_file():
            return Path(candidate).resolve()
    raise BuildRefused("this interpreter has no certificate bundle to give a build container")


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def tool_file(environments, tool):
    """The pinned build tool on this host, fetched and checked against its hash if absent."""
    kept = environments.require_folder() / TOOLS / f"micromamba-{tool.sha256[:16]}" / "micromamba"
    if kept.is_file() and _sha256(kept) == tool.sha256:
        return kept
    kept.parent.mkdir(parents=True, exist_ok=True)
    partial = kept.with_name("micromamba.partial")
    try:
        with urllib.request.urlopen(tool.url, timeout=120) as answer, open(partial, "wb") as out:
            shutil.copyfileobj(answer, out)
    except OSError as fault:
        raise BuildRefused(
            f"the build tool could not be fetched from {tool.url}: {fault}"
        ) from None
    found = _sha256(partial)
    if found != tool.sha256:
        partial.unlink()
        raise BuildRefused(
            f"the build tool fetched from {tool.url} hashes to {found}, not the pinned "
            f"{tool.sha256}"
        )
    partial.chmod(0o555)
    os.replace(partial, kept)
    return kept


def metadata_answer(runtime, image):
    """What the instance metadata service answers a container on the host's bridge network
    that asks it for a credential token: the first line of the answer, or why there was none."""
    probe = Container(
        image=image.reference,
        command=("timeout", "20", image.shell, "-c", _METADATA),
        mounts=(),
        environment=(("PATH", _PATH),),
        user=user(),
        workdir="/",
        network=NETWORK_BRIDGE,
        memory_bytes=_PROBE_MEMORY,
        processes=_PROBE_PROCESSES,
        gpu=False,
    )
    identifier, _ = created(runtime, probe, ("TBH_PLANTED_PROBE", "none"))
    try:
        done = runtime.run(identifier, _PROBE_SECONDS, None, None)
    finally:
        runtime.remove(identifier)
    lines = (done.stdout or "").strip().splitlines()
    return lines[0].strip() if lines else "no answer"


def gives_token(answer):
    """Whether the metadata service's answer hands over a token."""
    fields = answer.split()
    return len(fields) >= 2 and fields[0].startswith("HTTP/") and fields[1] == "200"


def require_no_metadata_token(runtime, image):
    """Refuse a host on which a container is handed an instance-credential token."""
    return refuse_token(metadata_answer(runtime, image))


def refuse_token(answer):
    """Refuse the host if `answer` hands over a token; otherwise return the answer."""
    if gives_token(answer):
        raise BuildRefused(
            "the instance metadata service gives a container on this host a credential token "
            f"({answer!r}). An environment build runs third-party install code with the "
            "network; set the instance's metadata hop limit to one, so that only the host "
            "itself is answered"
        )
    return answer


def _tail(text, lines):
    return "\n".join((text or "").strip().splitlines()[-lines:])


def build(adapter, image, tool, runtime, environments, memory_bytes, processes, seconds):
    """Build an adapter's environment in a build container; return `(Built, built now)`.
    An environment that is already complete is returned as it is."""
    runtime.version()
    folder = environments.folder(adapter, image, tool)
    if (folder / COMPLETE).is_file():
        return environments.built(adapter, image, tool), False
    if folder.exists():
        raise BuildRefused(
            f"{folder} holds a build that did not complete; remove the folder and build again"
        )
    runtime.ensure_image(image.reference)
    require_no_metadata_token(runtime, image)
    tool_path = tool_file(environments, tool)
    scratch = folder / SCRATCH
    for name in ("home", "tmp", "mamba"):
        (scratch / name).mkdir(parents=True)
    prefix, lock = folder / PREFIX, folder / LOCK
    container = Container(
        image=image.reference,
        command=(image.shell, "-c", _BUILD, "tbh-build", str(prefix), str(lock), envlock.PROBE),
        mounts=(
            Mount(str(adapter.environment_folder.resolve()), _RECIPE, True),
            Mount(str(tool_path.resolve()), _TOOL, True),
            Mount(str(certificates()), _CERTIFICATES, True),
            Mount(str(folder), str(folder), False),
        ),
        environment=(
            ("CURL_CA_BUNDLE", _CERTIFICATES),
            ("HOME", str(scratch / "home")),
            ("LANG", "C.UTF-8"),
            ("MAMBA_ROOT_PREFIX", str(scratch / "mamba")),
            ("PATH", f"{Path(_TOOL).parent}:{_PATH}"),
            ("PIP_NO_CACHE_DIR", "1"),
            ("REQUESTS_CA_BUNDLE", _CERTIFICATES),
            ("SSL_CERT_FILE", _CERTIFICATES),
            ("TMPDIR", str(scratch / "tmp")),
        ),
        user=user(),
        workdir=str(scratch / "home"),
        network=NETWORK_BRIDGE,
        memory_bytes=memory_bytes,
        processes=processes,
        gpu=False,
    )
    identifier, _ = created(runtime, container, ("TBH_PLANTED_BUILD", "none"))
    try:
        done = runtime.run(identifier, seconds, None, None)
    finally:
        runtime.remove(identifier)
    if done.stopped_for or done.status != 0:
        why = (
            f"stopped for {done.stopped_for}" if done.stopped_for else f"exit status {done.status}"
        ) + done.said_of_the_memory_flag()
        raise BuildRefused(
            f"the recipe of adapter {adapter.name} did not build its environment ({why}); "
            f"{folder} holds what it left:\n{_tail(done.stdout, 20)}\n{_tail(done.stderr, 40)}"
        )
    if not (prefix / "bin" / "python").exists():
        raise BuildRefused(f"the recipe of adapter {adapter.name} left no interpreter in {prefix}")
    try:
        text = envlock.written(lock.read_text(encoding="utf-8"))
    except (OSError, Refusal) as fault:
        raise RuntimeRefused(
            f"{folder}: the environment's lock could not be read: {fault}"
        ) from None
    shutil.rmtree(scratch)
    lock.write_text(text, encoding="utf-8")
    stated = {
        "adapter": adapter.name,
        "version": adapter.version,
        "recipe": canon.folder_hash(adapter.environment_folder),
        "image": image.reference,
        "tool": tool.sha256,
        "lock": envlock.lock_hash(text),
    }
    (folder / COMPLETE).write_bytes(canon.canonical(stated))
    return environments.built(adapter, image, tool), True
