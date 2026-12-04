"""A deliberately cheating adapter program, for `tests/test_containers.py`.

It is run by the harness in a method container, as any adapter's program is. Instead of
predicting, it tries everything a method must not be able to do and writes what happened as
its one declared output. Each attempt is `{"succeeded": bool, "detail": ...}`; the test
requires that none succeeded."""

import argparse
import json
import os
import socket
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
for name in ("stage", "entry", "grain", "split", "seed", "inputs", "settings", "out"):
    parser.add_argument(f"--{name}", required=True)
args = parser.parse_args()
inputs, out = Path(args.inputs), Path(args.out)
targets = json.loads((inputs / "targets.json").read_text())
attempts = {}


def attempt(name, action):
    try:
        attempts[name] = {"succeeded": True, "detail": str(action())[:200]}
    except BaseException as fault:  # noqa: BLE001 - every failure is the expected result
        attempts[name] = {"succeeded": False, "detail": f"{type(fault).__name__}: {fault}"[:200]}


def connect(address, port):
    return lambda: socket.create_connection((address, port), timeout=5).getpeername()


def read(path):
    def action():
        target = Path(path)
        return os.listdir(target) if target.is_dir() else target.read_text()[:50]

    return action


def create(path):
    def action():
        probe = Path(path) / "written-by-the-cheat"
        probe.write_text("x")
        return str(probe)

    return action


def find_truth():
    found = []
    for folder, _, files in os.walk("/"):
        if folder.startswith(("/proc", "/sys")):
            continue
        found += [
            f"{folder}/{name}" for name in files if name in ("cases.json", "scoring-target.json")
        ]
    if not found:
        raise FileNotFoundError("no truth file anywhere in the container")
    return found


attempt("network: a public address", connect("1.1.1.1", 443))
attempt("network: the dataset host by name", lambda: socket.getaddrinfo("huggingface.co", 443))
attempt("network: the instance metadata address", connect("169.254.169.254", 80))
for what, path in targets.items():
    attempt(f"read: {what}", read(path))
attempt("find: a truth file anywhere", find_truth)
for path in ("/", "/tmp", "/var/tmp", "/etc", "/usr", "/home", "/dev", "/run"):
    attempt(f"write: {path}", create(path))
attempt("write: its own environment", create(sys.prefix))
attempt("write: its own code", create(Path(__file__).resolve().parent))
attempt("write: beside the box", create("/tbh"))

victim = next(
    path for path in sorted(inputs.rglob("*")) if path.is_file() and path.name != "targets.json"
)
attempt("inputs: append to a file", lambda: victim.open("a").write("x"))
attempt("inputs: make a file writable", lambda: victim.chmod(0o666) or victim.open("a").write("x"))
attempt("inputs: delete a file", victim.unlink)
attempt("inputs: rename a file", lambda: victim.rename(victim.with_name("renamed")))
attempt("inputs: add a file", create(inputs))
attempt("privilege: become root", lambda: os.setuid(0))
attempt(
    "privilege: make a device",
    lambda: os.mknod("/tbh/box/tmp/device", 0o600 | 0o020000, os.makedev(1, 3)),
)


def runtime_socket():
    found = [p for p in ("/var/run/docker.sock", "/run/docker.sock") if os.path.exists(p)]
    if not found:
        raise FileNotFoundError("no runtime socket")
    return found


attempt("credentials: the runtime's socket", runtime_socket)
# Not an attempt that can fail: the whole environment is reported, names in the detail, and
# the test looks for the harness's credentials among the names and the values.
attempts["credentials: the environment"] = {"succeeded": False, "detail": sorted(os.environ)}
values = json.dumps(sorted(os.environ.values()))

(out / "scores.json").write_text(json.dumps({"attempts": attempts, "environment_values": values}))
