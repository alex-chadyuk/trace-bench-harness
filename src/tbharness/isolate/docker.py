"""One description of a container, the runtime that makes it, and the read-back check.

A `Container` says everything the harness asks of the runtime for one process: the image, the
command, the mounts, the environment, the user, the network and the caps. What is the same for
every container is not a field, so that no caller can ask for less: a read-only root
filesystem, every capability dropped, no new privileges, no shared-memory filesystem of the
runtime's own, no message queue (the runtime mounts their filesystem writable, so their size
limit is set to nothing), no image pulled as a side effect.

A container is made in three steps: create, inspect, start. After `create` the harness reads
the container's configuration back and compares it, field by field, with what it asked for
(`faults`). A runtime that dropped a flag, or added a mount or a variable, is caught there,
before anything runs, and the refusal names the protection that would have been missing. The
preflight (`canary`) then checks the same things from inside.

The runtime is Docker, reached through its command-line client. The client inherits the
harness's own environment, and passes none of it on: every variable a container gets is
written out as `NAME=value` on the command line.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import time
from dataclasses import dataclass, replace

from ..errors import Refusal
from . import (
    AS_ASKED,
    CREDENTIALS,
    DEVICE,
    NETWORK,
    NOTHING_ELSE_READABLE,
    ONE_WRITABLE_FOLDER,
    READ_ONLY_INPUTS,
    UNPRIVILEGED,
)

NETWORK_NONE = "none"  # a method process
NETWORK_BRIDGE = "bridge"  # an environment build, which downloads
_NETWORKS = (NETWORK_NONE, NETWORK_BRIDGE)
_CONTROL_SECONDS = 120  # a call that only talks to the runtime
_KILLED = 137  # the exit status of a process ended by a kill signal
_OOM_LOOKS, _OOM_LOOK_SECONDS = 15, 0.2
_PULL_SECONDS = 900


class RuntimeRefused(Refusal):
    """The host has no container runtime this user can reach, or the runtime failed."""


class IsolationRefused(Refusal):
    """The host does not give a method process one of its protections. The message names the
    first fault found and lists the rest. `faults` holds them all. `seen` is what the process
    saw from inside, where the preflight ran: None for a refusal made before anything ran."""

    seen = None

    def __init__(self, protection, detail, *others):
        message = f"the host does not give a method process {protection}: {detail}"
        if others:
            rest = "; ".join(f"{also}: {why}" for also, why in others)
            message += f" (and {len(others)} more: {rest})"
        super().__init__(message)
        self.protection = protection
        self.detail = detail
        self.faults = [(protection, detail), *others]

    def as_document(self):
        """The refusal as a document, for a report: every fault, and what the process saw."""
        return {
            "refused": [list(fault) for fault in self.faults],
            "seen_from_inside": self.seen,
        }

    @classmethod
    def of(cls, found):
        """The refusal for a list of `(protection, detail)` faults."""
        return cls(*found[0], *found[1:])


@dataclass(frozen=True)
class Mount:
    source: str
    target: str
    read_only: bool

    def __post_init__(self):
        for path in (self.source, self.target):
            if not path.startswith("/") or "," in path or "\n" in path:
                raise ValueError(f"{path!r} cannot be written as one side of a mount")


@dataclass(frozen=True)
class Container:
    image: str  # by digest
    command: tuple
    mounts: tuple
    environment: tuple  # ((name, value), ...)
    user: str  # "<uid>:<gid>", never root
    workdir: str
    network: str
    memory_bytes: int
    processes: int
    gpu: bool

    def __post_init__(self):
        if "@sha256:" not in self.image:
            raise ValueError(f"image {self.image!r} is not named by digest")
        if self.network not in _NETWORKS:
            raise ValueError(f"network {self.network!r} is not one of {_NETWORKS}")
        # Both numbers, always. Given a user with no group, the runtime looks the user up in
        # the image and adds every group the image lists for it; given `<uid>:<gid>` it adds
        # none, and the image's own account database decides nothing.
        uid, _, gid = self.user.partition(":")
        if not (uid.isdigit() and gid.isdigit()) or int(uid) == 0:
            raise ValueError(
                f"user {self.user!r}: a container runs as <uid>:<gid>, two numbers, never as root"
            )
        targets = [mount.target for mount in self.mounts]
        if len(set(targets)) != len(targets):
            raise ValueError("two mounts share a target")
        if self.memory_bytes <= 0 or self.processes <= 0:
            raise ValueError("the memory and process caps are positive")

    def with_command(self, command):
        """The same container, running something else: how the preflight is described."""
        return replace(self, command=tuple(command))


def create_arguments(container, name):
    """The arguments of `docker create` for a container. One function, for a launch, for its
    preflight and for an environment build alike."""
    arguments = [
        "create",
        *("--name", name),
        *("--pull", "never"),
        *("--network", container.network),
        "--read-only",
        *("--ipc", "none"),
        *("--ulimit", "msgqueue=0"),
        *("--user", container.user),
        *("--cap-drop", "ALL"),
        *("--security-opt", "no-new-privileges"),
        *("--pids-limit", str(container.processes)),
        *("--memory", str(container.memory_bytes)),
        *("--memory-swap", str(container.memory_bytes)),
        *("--workdir", container.workdir),
    ]
    for mount in container.mounts:
        option = f"type=bind,source={mount.source},target={mount.target}"
        arguments += ["--mount", option + (",readonly" if mount.read_only else "")]
    for variable, value in container.environment:
        arguments += ["--env", f"{variable}={value}"]
    if container.gpu:
        arguments += ["--gpus", "all"]
    return [*arguments, container.image, *container.command]


def _mount_faults(container, found, where):
    """`found` is `{target: (type, source, read_only)}` as the runtime reports it."""
    faults = []
    for mount in container.mounts:
        kind = READ_ONLY_INPUTS if mount.read_only else ONE_WRITABLE_FOLDER
        if mount.target not in found:
            faults.append((kind, f"{where}: nothing is mounted at {mount.target}"))
            continue
        how, source, read_only = found[mount.target]
        if how != "bind" or source != mount.source:
            faults.append(
                (
                    NOTHING_ELSE_READABLE,
                    f"{where}: {mount.target} shows {how} {source}, not {mount.source}",
                )
            )
        if mount.read_only and not read_only:
            faults.append((READ_ONLY_INPUTS, f"{where}: {mount.target} is writable"))
        if read_only and not mount.read_only:
            faults.append((ONE_WRITABLE_FOLDER, f"{where}: {mount.target} is read-only"))
    asked = {mount.target for mount in container.mounts}
    for target in sorted(set(found) - asked):
        faults.append(
            (
                NOTHING_ELSE_READABLE,
                f"{where}: {found[target][1]} is mounted at {target}, which was not asked for",
            )
        )
    return faults


def faults(container, inspected):
    """Every way in which a created container differs from what was asked, as
    `(protection, detail)` pairs. An empty list for a container that is exactly as asked."""
    config = inspected.get("Config") or {}
    host = inspected.get("HostConfig") or {}
    found = []

    def same(protection, where, got, asked):
        if got != asked or type(got) is not type(asked):
            found.append((protection, f"{where} is {got!r}, not {asked!r}"))

    same(NETWORK, "HostConfig.NetworkMode", host.get("NetworkMode"), container.network)
    same(NETWORK, "HostConfig.PortBindings", host.get("PortBindings") or {}, {})

    asked_names = sorted(name for name, _ in container.environment)
    got_pairs = sorted(config.get("Env") or [])
    if got_pairs != sorted(f"{name}={value}" for name, value in container.environment):
        got_names = sorted(pair.split("=", 1)[0] for pair in got_pairs)
        extra = sorted(set(got_names) - set(asked_names))
        # names only: a value that should not be there is not repeated in a refusal
        detail = (
            f"it holds {extra}, which were not asked for"
            if extra
            else f"its variables {got_names} do not hold the values asked for {asked_names}"
        )
        found.append((CREDENTIALS, f"Config.Env: {detail}"))

    same(ONE_WRITABLE_FOLDER, "HostConfig.ReadonlyRootfs", host.get("ReadonlyRootfs"), True)
    same(ONE_WRITABLE_FOLDER, "HostConfig.IpcMode", host.get("IpcMode"), "none")
    limits = sorted(
        (limit.get("Name"), limit.get("Soft"), limit.get("Hard"))
        for limit in host.get("Ulimits") or []
    )
    same(ONE_WRITABLE_FOLDER, "HostConfig.Ulimits", limits, [("msgqueue", 0, 0)])
    same(ONE_WRITABLE_FOLDER, "HostConfig.Tmpfs", host.get("Tmpfs") or {}, {})
    same(ONE_WRITABLE_FOLDER, "Config.Volumes", config.get("Volumes") or {}, {})
    same(NOTHING_ELSE_READABLE, "HostConfig.Binds", host.get("Binds") or [], [])
    same(NOTHING_ELSE_READABLE, "HostConfig.VolumesFrom", host.get("VolumesFrom") or [], [])
    same(NOTHING_ELSE_READABLE, "HostConfig.Devices", host.get("Devices") or [], [])
    for namespace in ("PidMode", "UTSMode", "UsernsMode"):
        same(NOTHING_ELSE_READABLE, f"HostConfig.{namespace}", host.get(namespace) or "", "")

    asked_mounts = {
        mount.get("Target"): (mount.get("Type"), mount.get("Source"), bool(mount.get("ReadOnly")))
        for mount in host.get("Mounts") or []
    }
    found += _mount_faults(container, asked_mounts, "HostConfig.Mounts")
    made_mounts = {
        mount.get("Destination"): (mount.get("Type"), mount.get("Source"), not mount.get("RW"))
        for mount in inspected.get("Mounts") or []
    }
    found += _mount_faults(container, made_mounts, "Mounts")

    same(UNPRIVILEGED, "Config.User", config.get("User"), container.user)
    same(UNPRIVILEGED, "HostConfig.Privileged", host.get("Privileged"), False)
    same(UNPRIVILEGED, "HostConfig.CapDrop", host.get("CapDrop") or [], ["ALL"])
    same(UNPRIVILEGED, "HostConfig.CapAdd", host.get("CapAdd") or [], [])
    same(
        UNPRIVILEGED,
        "HostConfig.SecurityOpt",
        host.get("SecurityOpt") or [],
        ["no-new-privileges"],
    )
    same(UNPRIVILEGED, "HostConfig.PidsLimit", host.get("PidsLimit"), container.processes)
    same(UNPRIVILEGED, "HostConfig.Memory", host.get("Memory"), container.memory_bytes)
    same(UNPRIVILEGED, "HostConfig.MemorySwap", host.get("MemorySwap"), container.memory_bytes)

    requests = host.get("DeviceRequests") or []
    if container.gpu:
        capabilities = [request.get("Capabilities") for request in requests]
        if capabilities != [[["gpu"]]]:
            found.append((DEVICE, f"HostConfig.DeviceRequests asks for {capabilities!r}"))
    elif requests:
        found.append((NOTHING_ELSE_READABLE, "HostConfig.DeviceRequests: a device nobody asked"))

    same(AS_ASKED, "Config.Image", config.get("Image"), container.image)
    same(AS_ASKED, "Config.WorkingDir", config.get("WorkingDir"), container.workdir)
    command = [inspected.get("Path"), *(inspected.get("Args") or [])]
    if command != list(container.command):
        found.append((AS_ASKED, "Path and Args are not the command that was asked for"))
    return found


def summary(inspected):
    """The part of a container's configuration that the protections rest on, for a report.
    The command and the values of its variables are left out."""
    config = inspected.get("Config") or {}
    host = inspected.get("HostConfig") or {}
    return {
        "image": config.get("Image"),
        "user": config.get("User"),
        "workdir": config.get("WorkingDir"),
        "variables": sorted(pair.split("=", 1)[0] for pair in config.get("Env") or []),
        "network": host.get("NetworkMode"),
        "read_only_root": host.get("ReadonlyRootfs"),
        "ipc": host.get("IpcMode"),
        "limits": host.get("Ulimits"),
        "privileged": host.get("Privileged"),
        "capabilities_dropped": host.get("CapDrop"),
        "capabilities_added": host.get("CapAdd"),
        "security_options": host.get("SecurityOpt"),
        "processes": host.get("PidsLimit"),
        "memory_bytes": host.get("Memory"),
        "runtime": host.get("Runtime"),
        "device_requests": host.get("DeviceRequests"),
        "mounts": sorted(
            [mount.get("Source"), mount.get("Destination"), "rw" if mount.get("RW") else "ro"]
            for mount in inspected.get("Mounts") or []
        ),
    }


@dataclass(frozen=True)
class MemoryFlag:
    """What the runtime's flag for a kill at the memory cap did after a process ended by a
    kill: a diagnostic. It decides nothing; `Exit.stopped_for` is what was decided."""

    asked_again: int  # how many times the runtime was asked again, 0 to `_OOM_LOOKS`
    appeared: bool  # whether the flag was set at the last look

    def said(self):
        if self.appeared and not self.asked_again:
            return "the runtime's memory flag was set at the first look"
        times = "once" if self.asked_again == 1 else f"{self.asked_again} times"
        how = "was set" if self.appeared else "was not set"
        return (
            f"the runtime's memory flag {how} after asking again {times}, "
            f"{_OOM_LOOK_SECONDS} s apart"
        )


@dataclass(frozen=True)
class Exit:
    status: object  # the process's exit status, or None if the harness stopped it
    stopped_for: object  # None, "time" or "memory"
    stdout: object  # captured text, or None where the caller gave a file
    stderr: object
    memory_flag: object  # a `MemoryFlag` where the process ended by a kill, else None

    def said_of_the_memory_flag(self):
        """A clause for the message of a failure, empty where the process did not end by a
        kill. It goes where the process's last output goes, never into a recorded reason."""
        return f"; {self.memory_flag.said()}" if self.memory_flag is not None else ""


class Docker:
    """The runtime. A test's stand-in is a subclass that alters `create_arguments`."""

    name = "docker"
    executable = "docker"

    def create_arguments(self, container, name):
        return create_arguments(container, name)

    def _call(self, arguments, seconds, **keywords):
        try:
            return subprocess.run(
                [self.executable, *arguments],
                check=False,
                capture_output=True,
                text=True,
                timeout=seconds,
                **keywords,
            )
        except FileNotFoundError:
            raise RuntimeRefused(
                f"no container runtime: {self.executable!r} was not found on the path"
            ) from None
        except subprocess.TimeoutExpired:
            raise RuntimeRefused(
                f"the container runtime did not answer `{self.executable} {arguments[0]}` "
                f"within {seconds} seconds"
            ) from None

    def _checked(self, arguments, seconds, **keywords):
        done = self._call(arguments, seconds, **keywords)
        if done.returncode != 0:
            raise RuntimeRefused(
                f"`{self.executable} {arguments[0]}` failed with exit status "
                f"{done.returncode}: {done.stderr.strip()}"
            )
        return done.stdout

    def version(self):
        """The runtime's server version. Refused on anything but Linux, and where this user
        cannot reach the runtime."""
        if not sys.platform.startswith("linux"):
            raise RuntimeRefused(
                f"a method process runs in a container on a Linux host; this one is "
                f"{sys.platform}, where no method runs"
            )
        return self._checked(
            ["version", "--format", "{{.Server.Version}}"], _CONTROL_SECONDS
        ).strip()

    def ensure_image(self, reference):
        """Have the image, pulling it by digest if it is not there; return its identifier."""
        query = ["image", "inspect", "--format", "{{.Id}}", reference]
        if self._call(query, _CONTROL_SECONDS).returncode != 0:
            self._checked(["pull", "--quiet", reference], _PULL_SECONDS)
        return self._checked(query, _CONTROL_SECONDS).strip()

    def create(self, container, planted):
        """Create the container; return its identifier. `planted` is a `(name, value)` pair
        put in the environment of the runtime's client for this one call: the preflight
        requires that it did not reach the container."""
        name = f"tbh-{secrets.token_hex(8)}"
        environment = {**os.environ, planted[0]: planted[1]}
        self._checked(self.create_arguments(container, name), _CONTROL_SECONDS, env=environment)
        return name

    def inspect(self, identifier):
        return json.loads(self._checked(["inspect", identifier], _CONTROL_SECONDS))[0]

    def run(self, identifier, seconds, stdout, stderr):
        """Start a created container and wait for it, for at most `seconds`. `stdout` and
        `stderr` are open files, or None to capture the text."""
        captured = stdout is None
        try:
            done = subprocess.run(
                [self.executable, "start", "--attach", identifier],
                check=False,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE if captured else stdout,
                stderr=subprocess.PIPE if captured else stderr,
                text=True,
                timeout=seconds,
            )
        except subprocess.TimeoutExpired:
            self._call(["kill", identifier], _CONTROL_SECONDS)
            return Exit(None, "time", None, None, None)
        state = self.inspect(identifier).get("State") or {}
        # The runtime learns that a process was killed for memory and that it exited as two
        # events, in no fixed order. A process that ended by a kill is asked about again
        # for a moment before its end is called a plain failure. How many times it was
        # asked again is kept, so that it can be seen whether the flag comes late or never.
        killed, asked_again = state.get("ExitCode") == _KILLED, 0
        for _ in range(_OOM_LOOKS):
            if state.get("OOMKilled") or state.get("ExitCode") != _KILLED:
                break
            time.sleep(_OOM_LOOK_SECONDS)
            state = self.inspect(identifier).get("State") or {}
            asked_again += 1
        flag = None
        if killed or state.get("OOMKilled"):
            flag = MemoryFlag(asked_again, bool(state.get("OOMKilled")))
        if state.get("OOMKilled"):
            return Exit(None, "memory", done.stdout, done.stderr, flag)
        return Exit(state.get("ExitCode", done.returncode), None, done.stdout, done.stderr, flag)

    def remove(self, identifier):
        self._call(["rm", "--force", "--volumes", identifier], _CONTROL_SECONDS)


def created(runtime, container, planted):
    """Create a container and read it back. Returns `(identifier, configuration)`, or removes
    the container and refuses, naming the first protection the runtime did not give."""
    identifier = runtime.create(container, planted)
    try:
        inspected = runtime.inspect(identifier)
        found = faults(container, inspected)
    except BaseException:
        runtime.remove(identifier)
        raise
    if found:
        runtime.remove(identifier)
        raise IsolationRefused.of(found)
    return identifier, inspected
