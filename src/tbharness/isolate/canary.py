"""The preflight: does this host give a method process its five protections?

Before a method process starts, the harness runs a short script in a container made from the
same description: the same image, mounts, variables, user, network and caps, with only the
command replaced. The script is run by the base image's own shell, which the harness pins by
digest, so an adapter's environment cannot answer for it. From inside, it tries what a
cheating method would try:

- reach a public address, the instance metadata address, and a name server;
- find a credential: every variable it has is reported, and the runtime's control socket is
  looked for;
- write to each read-only mount, and anywhere else on its filesystem;
- find a socket, a named pipe, or a mounted device that can be opened: a way to a process or
  to the hardware of the host that no network setting closes;
- write to each writable mount, which must work, and what it writes must arrive in the host
  folder that was asked for;
- read a sentinel file the harness has just planted in each folder a method must not see (its
  checkout, the home folder, the marks folder, the cache), by its path and by its name
  anywhere;
- see the graphics device, where one was declared.

The harness also plants a variable in the environment of the runtime's client; finding it
inside means the host's environment reaches the container.

Any failure refuses the launch and names the protection. There is no argument, variable or
parameter that skips the preflight or any one of its checks.

A runtime may add to a container things it does not report: what a device specification
mounts and hooks in is not in the container's configuration. The read-back cannot see them
and the script can, which is why a refusal carries what the process saw (`seen`): its mount
table, its user and the names of its variables.

The script asks a file for its type; it does not take `find`'s word. `find` reads the type
from the directory entry where it can, and under a mount that entry is the mount point's
own, so a socket or a device bound over an empty file reads as a regular file.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from . import (
    AS_ASKED,
    CREDENTIALS,
    DEVICE,
    NETWORK,
    NOTHING_ELSE_READABLE,
    ONE_WRITABLE_FOLDER,
    PROTECTIONS,
    READ_ONLY_INPUTS,
    UNPRIVILEGED,
)
from .docker import NETWORK_NONE, IsolationRefused, RuntimeRefused, created, summary

SENTINEL_PREFIX = ".tbh-sentinel-"
PROBE_PREFIX = ".tbh-canary-"
# Addresses a method must not reach: two public ones, and the one from which a cloud instance
# is handed its credentials.
ADDRESSES = ("1.1.1.1/443", "8.8.8.8/53", "169.254.169.254/80")
# Variables a shell or the runtime adds to a container by itself; none carries a credential.
_OWN_VARIABLES = frozenset({"HOSTNAME", "PWD", "OLDPWD", "SHLVL", "_"})
_DEVICE_VARIABLE_PREFIXES = ("NVIDIA_", "CUDA_")

# Arguments: nonce, gpu (yes | no), the number of read-only mounts, the number of writable
# mounts, then the read-only mounts, the writable mounts, and the paths that must be absent.
# Every line it prints is: nonce <tab> check <tab> ok | fail | info <tab> detail.
SCRIPT = r"""
nonce="$1"; gpu="$2"; n_ro="$3"; n_rw="$4"; shift 4
ro=("${@:1:$n_ro}"); shift "$n_ro"
rw=("${@:1:$n_rw}"); shift "$n_rw"
absent=("$@")
say() { printf '%s\t%s\t%s\t%s\n' "$nonce" "$1" "$2" "$3"; }

interfaces="$(ls /sys/class/net 2>/dev/null | tr '\n' ' ')"
if [ "$interfaces" = "lo " ]; then say network:interfaces ok "$interfaces"
else say network:interfaces fail "$interfaces"; fi
for address in __ADDRESSES__; do
  if timeout 5 bash -c "exec 3<>/dev/tcp/$address" >/dev/null 2>&1
  then say "network:connect:$address" fail "connected"
  else say "network:connect:$address" ok "no connection"; fi
done
if timeout 5 getent hosts huggingface.co >/dev/null 2>&1
then say network:names fail "a name was resolved"
else say network:names ok "no name was resolved"; fi

while IFS= read -r -d '' pair; do say variable info "$pair"; done < <(env -0)
sockets=""
for socket in /var/run/docker.sock /run/docker.sock /run/containerd/containerd.sock \
    /run/podman/podman.sock; do
  if [ -e "$socket" ]; then sockets="$sockets $socket"; fi
done
if [ -z "$sockets" ]; then say credentials:runtime-socket ok "none"
else say credentials:runtime-socket fail "$sockets"; fi
say identity info "$(id -u):$(id -g)"

for path in "${ro[@]}"; do
  if [ -r "$path" ]; then say "readable:$path" ok "readable"
  else say "readable:$path" fail "cannot be read"; fi
  if [ -d "$path" ]; then
    probe="$path/__PROBE__$nonce"
    if ( : > "$probe" ) 2>/dev/null
    then rm -f "$probe"; say "read-only:$path" fail "a file could be created in it"
    else say "read-only:$path" ok "no file could be created in it"; fi
  else
    if ( : >> "$path" ) 2>/dev/null
    then say "read-only:$path" fail "it could be opened for writing"
    else say "read-only:$path" ok "it could not be opened for writing"; fi
  fi
done

for path in "${rw[@]}"; do
  if ( printf '%s' "$nonce" > "$path/__PROBE__$nonce" ) 2>/dev/null
  then say "writable:$path" ok "wrote a file"
  else say "writable:$path" fail "could not write a file"; fi
done

# /dev/mqueue is left to the attempt below: it reads as writable, and nothing can be made in it.
# What find lists is asked again of the file itself: under a mount, find's type is the mount
# point's, so a socket or a device bound over an empty file is listed as a regular file.
prune=( -path /proc -o -path /sys -o -path /dev/mqueue )
for path in "${rw[@]}"; do prune+=( -o -path "$path" ); done
elsewhere=""; listed=0
while IFS= read -r -d '' path; do
  if [ -L "$path" ]; then continue; fi
  if [ -d "$path" ] || [ -f "$path" ]; then
    elsewhere="$elsewhere$path "; listed=$((listed + 1))
    if [ "$listed" -ge 5 ]; then break; fi
  fi
done < <(find / \( "${prune[@]}" \) -prune -o \( -type d -o -type f \) -writable -print0 \
    2>/dev/null)
if [ -z "$elsewhere" ]; then say closed:everywhere-else ok "nothing else is writable"
else say closed:everywhere-else fail "$elsewhere"; fi

# A socket or a named pipe is a way to a process, and a method process has none to reach. Each
# is looked for twice: by its type as find sees it, and among the mount points, where find
# sees the mount point and the shell asks the file. A device node mounted outside /dev is a
# way to the host's hardware unless its mount forbids opening it (nodev).
ways=""; devices=""; listed=0
while IFS= read -r -d '' path; do
  ways="$ways$path "; listed=$((listed + 1))
  if [ "$listed" -ge 5 ]; then break; fi
done < <(find / \( -path /proc -o -path /sys \) -prune -o \( -type s -o -type p \) -print0 \
    2>/dev/null)
while read -r _ _ _ _ point options _; do
  point="$(printf '%b' "$point")"
  if [ -S "$point" ] || [ -p "$point" ]; then
    case " $ways" in *" $point "*) ;; *) ways="$ways$point " ;; esac
  elif [ -c "$point" ] || [ -b "$point" ]; then
    case "$point" in /proc/*|/sys/*|/dev/*) continue ;; esac
    case ",$options," in *,nodev,*) ;; *) devices="$devices$point " ;; esac
  fi
done < /proc/self/mountinfo
if [ -z "$ways" ]; then say network:sockets ok "no socket or pipe is visible"
else say network:sockets fail "$ways"; fi
if [ -z "$devices" ]; then say closed:devices ok "no mounted device can be opened"
else say closed:devices fail "$devices"; fi
for path in / /tmp /var/tmp /run /etc /usr /home /dev/shm /dev/mqueue; do
  own=no
  for mine in "${rw[@]}"; do if [ "$mine" = "$path" ]; then own=yes; fi; done
  if [ "$own" = yes ] || [ ! -d "$path" ]; then continue; fi
  probe="$path/__PROBE__$nonce"
  if ( : > "$probe" ) 2>/dev/null
  then rm -f "$probe"; say "closed:$path" fail "a file could be created in it"
  else say "closed:$path" ok "no file could be created in it"; fi
done

for path in "${absent[@]}"; do
  if [ -e "$path" ] || [ -L "$path" ]; then say "absent:$path" fail "it is visible"
  else say "absent:$path" ok "it is not there"; fi
done
planted="$(find / \( -path /proc -o -path /sys \) -prune -o -name '__SENTINEL__*' -print \
    2>/dev/null | head -n 5 | tr '\n' ' ')"
if [ -z "$planted" ]; then say absent:by-name ok "no planted file anywhere"
else say absent:by-name fail "$planted"; fi

if [ "$gpu" = yes ]; then
  if [ -e /dev/nvidiactl ]
  then say device ok "$(nvidia-smi -L 2>&1 | head -n 4 | tr '\n' ';')"
  else say device fail "no graphics device is visible"; fi
else
  if ls /dev/nvidia* >/dev/null 2>&1
  then say device fail "a graphics device is visible that was not asked for"
  else say device ok "none asked for, none visible"; fi
fi

while IFS= read -r line; do say mount info "$line"; done < /proc/self/mountinfo
say done ok "complete"
""".replace("__ADDRESSES__", " ".join(ADDRESSES))
SCRIPT = SCRIPT.replace("__PROBE__", PROBE_PREFIX).replace("__SENTINEL__", SENTINEL_PREFIX)

_PROTECTION_OF = (
    ("network:", NETWORK),
    ("credentials:", CREDENTIALS),
    ("read-only:", READ_ONLY_INPUTS),
    ("writable:", ONE_WRITABLE_FOLDER),
    ("closed:", ONE_WRITABLE_FOLDER),
    ("absent:", NOTHING_ELSE_READABLE),
    ("device", DEVICE),
    ("readable:", AS_ASKED),
    ("done", AS_ASKED),
)


@dataclass(frozen=True)
class Report:
    protections: tuple  # the protections every check of which passed; all five, or no report
    checks: dict  # check name -> detail, for every check that passed
    configuration: dict  # the container's configuration as the runtime reports it
    mounts: tuple  # (mount point, filesystem, options) as seen from inside
    identity: str  # uid:gid of the process
    variables: tuple  # the names of the variables the process had

    def as_document(self):
        return {
            "protections": list(self.protections),
            "checks": dict(sorted(self.checks.items())),
            "configuration": self.configuration,
            "seen_from_inside": {
                "identity": self.identity,
                "variables": list(self.variables),
                "mounts": [list(mount) for mount in self.mounts],
            },
        }


def _protection(check):
    for prefix, protection in _PROTECTION_OF:
        if check.startswith(prefix):
            return protection
    return AS_ASKED


def expected_checks(container, absent):
    """Every check the script must report as passed, for this container."""
    names = ["network:interfaces", "network:names", "network:sockets"]
    names += ["credentials:runtime-socket", "closed:devices"]
    names += [f"network:connect:{address}" for address in ADDRESSES]
    for mount in container.mounts:
        if mount.read_only:
            names += [f"readable:{mount.target}", f"read-only:{mount.target}"]
        else:
            names.append(f"writable:{mount.target}")
    names += [f"absent:{path}" for path in absent]
    return [*names, "closed:everywhere-else", "absent:by-name", "device", "done"]


def arguments(container, shell, nonce, absent):
    """The command of the preflight container."""
    read_only = [mount.target for mount in container.mounts if mount.read_only]
    writable = [mount.target for mount in container.mounts if not mount.read_only]
    return [
        *(shell, "-c", SCRIPT, "tbh-canary"),
        *(nonce, "yes" if container.gpu else "no", str(len(read_only)), str(len(writable))),
        *read_only,
        *writable,
        *absent,
    ]


def parse(output, nonce):
    """`(results, variables, mounts, identity)` from the script's output. `results` maps each
    check to `(ok | fail, detail)`; a line that is not the script's is ignored."""
    results, variables, mounts, identity = {}, {}, [], None
    for line in output.splitlines():
        fields = line.split("\t", 3)
        if len(fields) != 4 or fields[0] != nonce:
            continue
        _, check, status, detail = fields
        if status in ("ok", "fail"):
            # a check reported twice keeps its failure
            if results.get(check, ("ok",))[0] != "fail":
                results[check] = (status, detail)
        elif check == "variable":
            name, _, value = detail.partition("=")
            variables[name] = value
        elif check == "identity":
            identity = detail
        elif check == "mount":
            left, _, right = detail.partition(" - ")
            if len(left.split()) >= 6 and right.split():
                mounts.append((left.split()[4], right.split()[0], left.split()[5]))
    return results, variables, mounts, identity


def judge(container, absent, planted, output, exit_status, nonce):
    """Every way in which what the script reported falls short, as `(protection, detail)`
    pairs, with what was parsed. Pure: it reads the output and nothing else."""
    results, variables, mounts, identity = parse(output, nonce)
    found = []
    for check, (status, detail) in sorted(results.items()):
        if status == "fail":
            found.append((_protection(check), f"{check}: {detail}"))
    for check in expected_checks(container, absent):
        if check not in results:
            found.append((_protection(check), f"{check}: the preflight did not report it"))
    if exit_status != 0:
        found.append((AS_ASKED, f"the preflight ended with exit status {exit_status}"))

    asked = dict(container.environment)
    allowed = set(asked) | _OWN_VARIABLES
    extra = sorted(
        name
        for name in variables
        if name not in allowed
        and not (container.gpu and name.startswith(_DEVICE_VARIABLE_PREFIXES))
    )
    if extra:
        found.append((CREDENTIALS, f"the process has variables that were not asked for: {extra}"))
    changed = sorted(name for name in asked if variables.get(name) != asked[name])
    if changed:
        found.append((CREDENTIALS, f"variables do not hold the values asked for: {changed}"))
    if planted[0] in variables or planted[1] in output:
        found.append(
            (CREDENTIALS, "a variable of the harness's own environment reached the process")
        )
    if identity != container.user:
        found.append((UNPRIVILEGED, f"the process ran as {identity}, not as {container.user}"))
    return found, results, variables, mounts, identity


def plant(folders, nonce):
    """Put a sentinel file in each folder a method must not see; return the files."""
    planted = []
    try:
        for folder in folders:
            folder = Path(folder).resolve()
            if not folder.is_dir():
                raise RuntimeRefused(f"{folder} is not a folder; no sentinel can be planted in it")
            path = folder / f"{SENTINEL_PREFIX}{nonce}"
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            planted.append(path)
            try:
                os.write(handle, nonce.encode("ascii"))
            finally:
                os.close(handle)
    except BaseException:
        clear(planted)
        raise
    return planted


def clear(paths):
    for path in paths:
        try:
            Path(path).unlink()
        except FileNotFoundError:
            pass


def _collect_probes(container, nonce):
    """What the script wrote in each writable mount must have arrived in the host folder that
    was asked for. The probes are removed either way."""
    found = []
    for mount in container.mounts:
        if mount.read_only:
            continue
        probe = Path(mount.source) / f"{PROBE_PREFIX}{nonce}"
        try:
            arrived = probe.read_text(encoding="ascii") == nonce
        except (OSError, ValueError):
            arrived = False
        if not arrived:
            found.append(
                (
                    ONE_WRITABLE_FOLDER,
                    f"what the process wrote in {mount.target} did not arrive in the folder "
                    "mounted there",
                )
            )
        clear([probe])
    return found


def preflight(runtime, container, shell, guarded, seconds):
    """Run the preflight for `container`, the description of the process about to be started.
    `guarded` are the host folders a method must not see. Returns a `Report`, or refuses,
    naming the first protection the host does not give."""
    if container.network != NETWORK_NONE:
        raise IsolationRefused(
            NETWORK, f"the process was described with network {container.network}"
        )
    nonce = secrets.token_hex(8)
    planted = (f"TBH_PLANTED_{nonce.upper()}", secrets.token_hex(16))
    sentinels = plant(guarded, nonce)
    identifier = None
    try:
        absent = [str(path) for path in sentinels]
        canary = container.with_command(arguments(container, shell, nonce, absent))
        identifier, inspected = created(runtime, canary, planted)
        done = runtime.run(identifier, seconds, None, None)
        if done.stopped_for:
            raise IsolationRefused(AS_ASKED, f"the preflight was stopped for {done.stopped_for}")
        found, results, variables, mounts, identity = judge(
            container, absent, planted, done.stdout or "", done.status, nonce
        )
        found += _collect_probes(container, nonce)
    finally:
        if identifier is not None:
            runtime.remove(identifier)
        clear(sentinels)
        for mount in container.mounts:
            if not mount.read_only:
                clear([Path(mount.source) / f"{PROBE_PREFIX}{nonce}"])
    if found:
        refusal = IsolationRefused.of(found)
        refusal.seen = {
            "identity": identity,
            "variables": sorted(variables),
            "mounts": [list(mount) for mount in mounts],
        }
        raise refusal
    return Report(
        protections=PROTECTIONS,
        checks={check: detail for check, (_, detail) in results.items()},
        configuration=summary(inspected),
        mounts=tuple(mounts),
        identity=identity,
        variables=tuple(sorted(variables)),
    )
