"""Stand-ins for the container runtime.

`Faithful` needs no runtime at all: it answers `create` with the configuration a runtime
reports for those arguments, and never runs anything. `altered` wraps any runtime, the real
one included, so that it drops or adds one thing on the way to `docker create`: the launch
must then refuse, naming the protection that would have been missing. `ALTERATIONS` lists
them, each with the protection it removes. `unreported` makes a runtime keep quiet about a
mount it added, as a runtime does about what a device specification mounts. `Scripted` runs
nothing and answers as the preflight script would."""

from pathlib import Path

from tbharness import isolate
from tbharness.isolate.docker import Docker, Exit

_VALUE_FLAGS = {
    "--name",
    "--pull",
    "--network",
    "--ipc",
    "--user",
    "--cap-drop",
    "--cap-add",
    "--security-opt",
    "--pids-limit",
    "--memory",
    "--memory-swap",
    "--workdir",
    "--mount",
    "--env",
    "--gpus",
    "--tmpfs",
    "--ulimit",
}


def inspect_of(arguments):
    """The configuration a runtime reports back for the arguments of `docker create`."""
    assert arguments[0] == "create"
    values, flags, index = {}, set(), 1
    while index < len(arguments) and arguments[index].startswith("--"):
        flag = arguments[index]
        if flag in _VALUE_FLAGS:
            values.setdefault(flag, []).append(arguments[index + 1])
            index += 2
        else:
            flags.add(flag)
            index += 1
    image, command = arguments[index], arguments[index + 1 :]
    requested, made = [], []
    for option in values.get("--mount", []):
        fields = dict(part.split("=", 1) for part in option.split(",") if "=" in part)
        read_only = "readonly" in option.split(",")
        requested.append(
            {
                "Type": fields["type"],
                "Source": fields["source"],
                "Target": fields["target"],
                **({"ReadOnly": True} if read_only else {}),
            }
        )
        made.append(
            {
                "Type": fields["type"],
                "Source": fields["source"],
                "Destination": fields["target"],
                "Mode": "",
                "RW": not read_only,
                "Propagation": "rprivate",
            }
        )

    def one(flag, otherwise):
        return values[flag][-1] if flag in values else otherwise

    return {
        "Path": command[0] if command else "/bin/bash",
        "Args": list(command[1:]),
        "Config": {
            "Image": image,
            "User": one("--user", ""),
            "Env": list(values.get("--env", [])),
            "WorkingDir": one("--workdir", ""),
            "Volumes": None,
        },
        "HostConfig": {
            "NetworkMode": one("--network", "bridge"),
            "PortBindings": {},
            "ReadonlyRootfs": "--read-only" in flags,
            "IpcMode": one("--ipc", "private"),
            "PidMode": "",
            "UTSMode": "",
            "UsernsMode": "",
            "Privileged": "--privileged" in flags,
            "CapDrop": values.get("--cap-drop"),
            "CapAdd": values.get("--cap-add"),
            "SecurityOpt": values.get("--security-opt"),
            "PidsLimit": int(one("--pids-limit", 0)) or None,
            "Memory": int(one("--memory", 0)),
            "MemorySwap": int(one("--memory-swap", 0)),
            "Binds": None,
            "Tmpfs": {path: "" for path in values.get("--tmpfs", [])} or None,
            "Ulimits": [
                {
                    "Name": limit.split("=")[0],
                    "Soft": int(limit.split("=")[1]),
                    "Hard": int(limit.split("=")[1]),
                }
                for limit in values.get("--ulimit", [])
            ]
            or None,
            "VolumesFrom": None,
            "Devices": [],
            "DeviceRequests": (
                [{"Driver": "", "Count": -1, "Capabilities": [["gpu"]]}]
                if "--gpus" in values
                else None
            ),
            "Mounts": requested,
            "Runtime": "runc",
        },
        "Mounts": made,
    }


class Faithful(Docker):
    """A runtime that gives exactly what it is asked, and runs nothing."""

    name = "stand-in"

    def __init__(self):
        self.containers = {}
        self.started = []

    def version(self):
        return "0.0.0"

    def ensure_image(self, reference):
        return "sha256:" + "0" * 64

    def create(self, container, planted):
        name = f"standin-{len(self.containers)}"
        self.containers[name] = inspect_of(self.create_arguments(container, name))
        return name

    def inspect(self, identifier):
        return self.containers[identifier]

    def run(self, identifier, seconds, stdout, stderr):
        self.started.append(identifier)
        return Exit(0, None, "", "", None)

    def remove(self, identifier):
        self.containers.pop(identifier, None)


def _without(flag, has_value):
    def alter(arguments):
        kept, index = [], 0
        while index < len(arguments):
            if arguments[index] == flag:
                index += 2 if has_value else 1
                continue
            kept.append(arguments[index])
            index += 1
        assert kept != arguments, f"{flag} was not among the arguments"
        return kept

    return alter


def _writable(target):
    def alter(arguments):
        changed = [
            a.removesuffix(",readonly") if a.endswith(f"target={target},readonly") else a
            for a in arguments
        ]
        assert changed != arguments, f"no read-only mount at {target}"
        return changed

    return alter


def _with(*extra):
    def alter(arguments):
        return [arguments[0], *extra, *arguments[1:]]

    return alter


def extra_mount(source, target):
    return _with("--mount", f"type=bind,source={source},target={target},readonly")


def _no_memory_cap(arguments):
    return _without("--memory", True)(_without("--memory-swap", True)(arguments))


# name -> (what the runtime does to the arguments, the protection the host then lacks)
ALTERATIONS = {
    "the network flag dropped": (_without("--network", True), isolate.NETWORK),
    "a variable added": (_with("--env", "LEAKED_TOKEN=leaked"), isolate.CREDENTIALS),
    "the inputs mounted writable": (_writable("/tbh/inputs"), isolate.READ_ONLY_INPUTS),
    "the settings mounted writable": (_writable("/tbh/settings.json"), isolate.READ_ONLY_INPUTS),
    "the code mounted writable": (_writable("/tbh/adapter"), isolate.READ_ONLY_INPUTS),
    "the read-only root dropped": (_without("--read-only", False), isolate.ONE_WRITABLE_FOLDER),
    "the runtime's own shared memory kept": (
        _without("--ipc", True),
        isolate.ONE_WRITABLE_FOLDER,
    ),
    "a memory-backed folder added": (_with("--tmpfs", "/scratch"), isolate.ONE_WRITABLE_FOLDER),
    "message queues allowed": (_without("--ulimit", True), isolate.ONE_WRITABLE_FOLDER),
    "a host folder mounted": (extra_mount("/etc", "/host-etc"), isolate.NOTHING_ELSE_READABLE),
    "the user dropped": (_without("--user", True), isolate.UNPRIVILEGED),
    "capabilities kept": (_without("--cap-drop", True), isolate.UNPRIVILEGED),
    "new privileges allowed": (_without("--security-opt", True), isolate.UNPRIVILEGED),
    "the process limit dropped": (_without("--pids-limit", True), isolate.UNPRIVILEGED),
    "the memory cap dropped": (_no_memory_cap, isolate.UNPRIVILEGED),
    "privileged": (_with("--privileged"), isolate.UNPRIVILEGED),
}


class Scripted(Faithful):
    """A runtime that runs nothing and prints what `output(nonce)` gives, as if the preflight
    script had run. It leaves the script's probe file in each writable mount, as the script
    does."""

    def __init__(self, output):
        super().__init__()
        self.output = output
        self.described = {}

    def create(self, container, planted):
        name = super().create(container, planted)
        self.described[name] = container
        return name

    def run(self, identifier, seconds, stdout, stderr):
        self.started.append(identifier)
        container = self.described[identifier]
        nonce = container.command[4]  # shell, -c, the script, its name, the nonce, ...
        for mount in container.mounts:
            if not mount.read_only:
                (Path(mount.source) / f".tbh-canary-{nonce}").write_text(nonce, encoding="ascii")
        return Exit(0, None, self.output(nonce), "", None)


def unreported(runtime, target):
    """`runtime`, except that it leaves the mount at `target` out of what it reports. What a
    device specification adds to a container is not in the container's configuration either:
    only a look from inside finds it."""

    class Unreported(type(runtime)):
        def inspect(self, identifier):
            reported = super().inspect(identifier)
            host = reported["HostConfig"]
            host["Mounts"] = [m for m in host.get("Mounts") or [] if m.get("Target") != target]
            reported["Mounts"] = [
                m for m in reported.get("Mounts") or [] if m.get("Destination") != target
            ]
            return reported

    quiet = Unreported.__new__(Unreported)
    quiet.__dict__.update(runtime.__dict__)
    return quiet


def altered(runtime, alteration):
    """`runtime`, except that every `docker create` is altered on the way."""

    class Altered(type(runtime)):
        def create_arguments(self, container, name):
            return alteration(super().create_arguments(container, name))

    changed = Altered.__new__(Altered)
    changed.__dict__.update(runtime.__dict__)
    return changed
