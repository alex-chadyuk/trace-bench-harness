"""Scoring environments: one conda environment per benchmark version.

An environment is built by the script in its version's folder and then checked. The check is
what the harness relies on: exactly one benchmark distribution is installed, from the pinned
commit of the pinned repository, not as an editable install, and the module a scoring program
imports is that distribution's and no other's.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from .. import envlock
from ..errors import Refusal

# Run by the scoring environment's own interpreter; it prints what is installed there.
_PROBE = r"""
import importlib, json, sys
from importlib import metadata
from pathlib import Path

distribution, module = sys.argv[1:3]


def norm(name):
    return name.lower().replace("_", "-").replace(".", "-")


found = [d for d in metadata.distributions() if norm(d.metadata["Name"]) == norm(distribution)]
providers = sorted({norm(n) for n in metadata.packages_distributions().get(module, [])})
facts = {
    "python": sys.version.split()[0],
    "prefix": str(Path(sys.prefix).resolve()),
    "n_distributions": len(found),
    "providers": providers,
}
if len(found) == 1:
    text = found[0].read_text("direct_url.json")
    facts["direct_url"] = json.loads(text) if text else None
    facts["distribution_version"] = found[0].version
    loaded = importlib.import_module(module)
    facts["module_version"] = getattr(loaded, "__version__", None)
    facts["module_file"] = str(Path(loaded.__file__).resolve())
    facts["numpy"] = importlib.import_module("numpy").__version__
print(json.dumps(facts))
"""


class EnvironmentRefused(Refusal):
    """A scoring environment is missing, could not be built, or is not what its pin says."""


def _norm(name):
    return name.lower().replace("_", "-").replace(".", "-")


def conda():
    """The conda executable: the one an activated environment names, or the one on the path."""
    named = os.environ.get("CONDA_EXE")
    found = named if named and Path(named).is_file() else shutil.which("conda")
    if not found:
        raise EnvironmentRefused("conda was not found (neither CONDA_EXE nor a conda on the path)")
    return found


def prefix(name):
    """The folder of the conda environment called `name`, or None if there is none."""
    listed = subprocess.run(
        [conda(), "env", "list", "--json"], check=True, capture_output=True, text=True
    ).stdout
    matches = [Path(p) for p in json.loads(listed)["envs"] if Path(p).name == name]
    if len(matches) > 1:
        raise EnvironmentRefused(f"more than one conda environment is called {name}: {matches}")
    return matches[0] if matches else None


def interpreter(pin):
    """The interpreter of the pin's scoring environment."""
    folder = prefix(pin.environment)
    if folder is None:
        raise EnvironmentRefused(
            f"scoring environment {pin.environment} is not built; build it with: "
            f"tbh bench env build --root <harness checkout> --benchmark {pin.version}"
        )
    return folder / "bin" / "python"


def inspect(python, pin):
    """What the environment holds, as its own interpreter reports it."""
    probe = subprocess.run(
        [str(python), "-E", "-s", "-B", "-c", _PROBE, pin.distribution, pin.module],
        check=False,
        capture_output=True,
        text=True,
    )
    if probe.returncode != 0:
        raise EnvironmentRefused(
            f"{pin.environment}: its interpreter could not report what is installed:\n"
            f"{probe.stderr.strip()}"
        )
    return json.loads(probe.stdout)


def problems(facts, pin):
    """Every way in which the environment differs from its pin, most basic first."""
    if facts["n_distributions"] != 1:
        return [
            f"{facts['n_distributions']} distributions called {pin.distribution} are installed; "
            "a scoring environment holds exactly one"
        ]
    found = []
    if facts["providers"] != [_norm(pin.distribution)]:
        found.append(
            f"module {pin.module} is provided by {facts['providers']}, not by "
            f"{pin.distribution} alone"
        )
    direct = facts["direct_url"] or {}
    vcs = direct.get("vcs_info")
    if direct.get("dir_info", {}).get("editable"):
        found.append(f"{pin.distribution} is an editable install")
    if not vcs:
        found.append(f"{pin.distribution} was not installed from a commit of a repository")
    else:
        if vcs.get("commit_id") != pin.commit:
            found.append(f"installed commit is {vcs.get('commit_id')}, the pin is {pin.commit}")
        if direct.get("url") != pin.repository:
            found.append(f"installed from {direct.get('url')}, the pin is {pin.repository}")
    for what in ("distribution_version", "module_version"):
        if facts[what] != pin.version:
            found.append(f"{what.replace('_', ' ')} is {facts[what]}, the pin is {pin.version}")
    if Path(facts["prefix"]) not in Path(facts["module_file"]).parents:
        found.append(f"module {pin.module} is loaded from outside the environment")
    return found


def check(pin):
    """Refuse an environment that is not what its pin says; otherwise say what it holds."""
    facts = inspect(interpreter(pin), pin)
    found = problems(facts, pin)
    if found:
        raise EnvironmentRefused(f"{pin.environment}: " + "; ".join(found))
    return {
        "environment": pin.environment,
        "benchmark": {"version": pin.version, "commit": pin.commit},
        "python": facts["python"],
        "numpy": facts["numpy"],
    }


def lock(pin):
    """What the scoring environment holds, as its own interpreter lists it: the text of its
    lock (`tbharness.envlock`)."""
    listed = subprocess.run(
        [str(interpreter(pin)), "-E", "-s", "-B", "-c", envlock.PROBE],
        check=False,
        capture_output=True,
        text=True,
    )
    if listed.returncode != 0:
        raise EnvironmentRefused(
            f"{pin.environment}: its interpreter could not list what is installed:\n"
            f"{listed.stderr.strip()}"
        )
    return envlock.written(listed.stdout)


def build(root, pin):
    """Build the pin's scoring environment from the tracked recipe, then check it."""
    script = Path(root) / pin.folder / "build.sh"
    if not script.is_file():
        raise EnvironmentRefused(f"{script} does not exist")
    environment = {**os.environ, "PATH": f"{Path(conda()).parent}{os.pathsep}{os.environ['PATH']}"}
    built = subprocess.run(["bash", str(script)], check=False, env=environment)
    if built.returncode != 0:
        raise EnvironmentRefused(f"{script} failed with exit status {built.returncode}")
    return check(pin)
