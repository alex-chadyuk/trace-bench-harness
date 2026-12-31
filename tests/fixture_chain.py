"""Two hosts on one machine, for the chain's tests.

A host is what `tbharness.job.Host` bundles: marks, adapter environments, a container runtime,
a door to the dataset host, a scoring environment and a clock. Two of them over two marks
folders are two machines as far as every refusal can tell, which is how the chain is run here
without a cloud.

Nothing here needs Docker or a scoring environment. `Performing` is a runtime that passes the
preflight by answering as the script would, and then really runs the adapter's program, as a
plain process, with the container's paths mapped to the folders that would have been mounted.
`FixtureBench` scores against the fixture corpus's own small target, which it reads from the
truth folder: a host that was not given truth has nothing to score with.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from fixture_corpus import (
    DATASET,
    REVISION,
    TRUTH_EDGES,
    VERSION,
    DatasetHost,
    publish,
    readable_files,
)
from standin_runtime import Faithful

from tbharness import envlock, job
from tbharness.host import marks
from tbharness.isolate import build, canary
from tbharness.isolate.docker import Exit

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "c" * 40
SCORER_COMMIT = "d" * 40
BIGRAM = "floor/bigram/none/frozen"
TOPOLOGY = "floor/topology/none/frozen"
CUTS = [0.0, 0.2, 0.4, 0.5, 0.9]

PINS = f"""
[versions."{VERSION}"]
distribution = "bench"
module = "bench"
repository = "https://example.org/bench"
commit = "{SCORER_COMMIT}"
equivalent_commits = []
environment = "tbh-bench-fixture"
python = "3.11"
dataset = "{DATASET}"
dataset_revision = "{REVISION}"
headline = "scoring/headline.py"

[versions."{VERSION}".programs]
structure-population = "scoring/structure/program.py"

[versions."{VERSION}".scenario_environments]
"""

PLAN_HEAD = """
scenario = "structure-population"
benchmark = "{version}"
rungs = ["xs"]
variants = ["latent"]
require_committed_freeze = {committed}
method_hosts = "{method_hosts}"
longest_wait_minutes = 1
poll_seconds = 1

[environment_build]
memory_gib = 6
processes = 4096
minutes = 30
"""

PLAN_ENTRY = """
[[entries]]
entry = "{entry}"
adapter_version = 1
mode = "{mode}"
grains = {grains}
seeds = {seeds}
data = "whole"
budget = "no budget stated"
cut = {cut}
select = {select}
replaces_benchmarking_conditions = {replaces}

[entries.fixed]
{fixed}

[entries.sweep]
{sweep}

[entries.rerun]
versions = {rerun_versions}
entries = {rerun_entries}

[entries.caps]
memory_gib = 2
processes = 512
seconds = 300
threads = 1

[entries.estimates]
memory_gib = 0.5
seconds = 20
"""

FIXED = {
    "ordering": '"end"',
    "num_sequences": "0",
    "sequence_sample": '"head"',
    "max_len": "64",
}


def plan_entry(entry=BIGRAM, **changed):
    """One `[[entries]]` table of a plan. By default the bigram floor at the request grain,
    seed 0, every setting fixed and the cut chosen among `CUTS` by directed F1."""
    fixed = dict(FIXED)
    sweep = changed.pop("sweep", {})
    for name in [*sweep, *changed.pop("unfixed", [])]:
        fixed.pop(name, None)
    fixed.update(changed.pop("fixed", {}))
    ties = [{"by": name, "prefer": "first"} for name in sweep]
    cut = changed.pop("cut", CUTS)
    if cut is not None:
        ties.append({"by": "cut", "prefer": "larger"})
    select = changed.pop("select", "default")
    if select == "default":
        select = (
            {"rule": "arg-max", "object": "type-level", "metric": "directed.f1", "ties": ties}
            if ties
            else None
        )
    values = {
        "entry": entry,
        "mode": "benchmark",
        "grains": ["request"],
        "seeds": [0],
        "replaces": "false",
        "rerun_versions": [],
        "rerun_entries": [],
        **changed,
    }

    def toml(value):
        if value is None:
            return '"none"'
        if isinstance(value, dict):
            return "{ " + ", ".join(f"{k} = {toml(v)}" for k, v in value.items()) + " }"
        if isinstance(value, list):
            return "[" + ", ".join(toml(item) for item in value) + "]"
        return json.dumps(value)

    return PLAN_ENTRY.format(
        entry=values["entry"],
        mode=values["mode"],
        grains=toml(values["grains"]),
        seeds=toml(values["seeds"]),
        cut=toml(None if cut is None else {"rule": "strictly-above", "values": cut}),
        select=toml(select),
        replaces=values["replaces"],
        fixed="\n".join(f"{name} = {value}" for name, value in fixed.items()),
        sweep="\n".join(f"{name} = {toml(listed)}" for name, listed in sweep.items()),
        rerun_versions=toml(values["rerun_versions"]),
        rerun_entries=toml(values["rerun_entries"]),
    )


def checkout(folder, *entries, method_hosts="one", committed="false", name="2026-12-03-floors"):
    """A scratch harness checkout: the real adapters and base-image pin, a pin table for the
    fixture corpus's dataset, an empty record, and one plan. Returns `(root, plan path)`."""
    folder = Path(folder)
    if not folder.exists():
        shutil.copytree(ROOT / "adapters", folder / "adapters")
        shutil.copytree(ROOT / "isolation", folder / "isolation")
        (folder / "benchmarks").mkdir()
        (folder / "benchmarks" / "pins.toml").write_text(PINS, encoding="utf-8")
        (folder / "plans").mkdir()
    path = folder / "plans" / f"{name}.toml"
    head = PLAN_HEAD.format(version=VERSION, method_hosts=method_hosts, committed=committed)
    path.write_text(head + "".join(entries or [plan_entry()]), encoding="utf-8")
    return folder, path


GRAPH_ENTRY = "yesno/chain/none/shipped"
GRAPH_DECLARATION = f"""
name = "yesno"
version = 1
form = "built-in"
licence = "MIT"
environment = "environment"
program = "program.py"
needs_gpu = false
fetch = []

[settings]
ordering = "str"
first = "int"

[[entries]]
name = "{GRAPH_ENTRY}"
scenario = "structure-population"
information_class = "data only"
emits = "graph"
reads = ["views/{{ordering}}-{{grain}}/model-vocab.json"]
prior = false
bound = {{}}
"""
GRAPH_PROGRAM = """
import argparse, json
from pathlib import Path

parser = argparse.ArgumentParser()
for name in ("stage", "entry", "grain", "split", "seed", "inputs", "settings", "out"):
    parser.add_argument(f"--{name}", required=True)
args = parser.parse_args()
settings = json.loads(Path(args.settings).read_text())
assert sorted(settings) == ["first", "ordering"], settings
view = Path(args.inputs) / "corpus" / "views" / f"{settings['ordering']}-{args.grain}"
ops = sorted(op["id"] for op in json.loads((view / "model-vocab.json").read_text())["base_ops"])
edges = [
    {"src": f"{a}:ok", "dst": f"{b}:ok"}
    for a, b in zip(ops, ops[1:])
    if a >= settings["first"]
]
(Path(args.out) / "prediction.json").write_text(json.dumps({"directed": edges, "bidirected": []}))
"""


def add_graph_adapter(root):
    """Add to a scratch checkout an algorithm that emits a yes/no graph: a chain over the
    view's operations, from the operation numbered `first` on. Adding it touches its own
    folder and nothing else."""
    folder = Path(root) / "adapters" / "yesno"
    (folder / "environment").mkdir(parents=True)
    (folder / "environment" / "build.sh").write_text("# nothing to build\n", encoding="utf-8")
    (folder / "adapter.toml").write_text(GRAPH_DECLARATION, encoding="utf-8")
    (folder / "program.py").write_text(GRAPH_PROGRAM, encoding="utf-8")
    return folder


def graph_entry(**changed):
    """A plan entry for the graph adapter: by default everything fixed, so nothing is chosen."""
    fixed = {"ordering": '"end"', "first": "0"}
    sweep = changed.pop("sweep", {})
    for name in sweep:
        fixed.pop(name)
    return plan_entry(
        GRAPH_ENTRY, cut=None, sweep=sweep, unfixed=[n for n in FIXED], fixed=fixed, **changed
    )


class Performing(Faithful):
    """A runtime that gives what it is asked, answers a preflight as the script would in a
    container that gives every protection, and runs any other command as a plain process,
    with each container path replaced by the host folder mounted there."""

    def __init__(self):
        super().__init__()
        self.described = {}
        self.ran = []  # the commands of the method processes it ran, as the container saw them
        self.fail = None  # a function of a command, returning an Exit to give in its place

    def create(self, container, planted):
        name = super().create(container, planted)
        self.described[name] = container
        return name

    def _preflight(self, container):
        command = container.command
        nonce, n_read_only, n_writable = command[4], int(command[6]), int(command[7])
        absent = list(command[8 + n_read_only + n_writable :])
        lines = [
            f"{nonce}\t{check}\tok\tfine" for check in canary.expected_checks(container, absent)
        ]
        lines += [
            f"{nonce}\tvariable\tinfo\t{name}={value}" for name, value in container.environment
        ]
        lines.append(f"{nonce}\tidentity\tinfo\t{container.user}")
        lines.append(f"{nonce}\tmount\tinfo\t1 2 0:1 / /tbh/inputs ro,relatime - ext4 /dev/sda1 ro")
        for mount in container.mounts:
            if not mount.read_only:
                (Path(mount.source) / f".tbh-canary-{nonce}").write_text(nonce, encoding="ascii")
        return Exit(0, None, "\n".join(lines) + "\n", "", None)

    def run(self, identifier, seconds, stdout, stderr):
        self.started.append(identifier)
        container = self.described[identifier]
        command = list(container.command)
        if len(command) > 3 and command[3] == "tbh-canary":
            return self._preflight(container)
        self.ran.append(command)
        if self.fail is not None:
            failed = self.fail(command)
            if failed is not None:
                return failed
        mounts = sorted(container.mounts, key=lambda mount: -len(mount.target))

        def on_host(token):
            for mount in mounts:
                if token == mount.target or token.startswith(mount.target + "/"):
                    return mount.source + token[len(mount.target) :]
            return token

        done = subprocess.run(
            [sys.executable, *(on_host(token) for token in command[1:])],
            check=False,
            stdout=stdout,
            stderr=stderr,
        )
        return Exit(done.returncode, None, None, None, None)


class Environments(build.Environments):
    """Adapter environments on a scratch folder, each counting as built."""

    def built(self, adapter, image, tool):
        folder = self.folder(adapter, image, tool)
        (folder / build.PREFIX / "bin").mkdir(parents=True, exist_ok=True)
        lock = "numpy==2.4.6\npyarrow==25.0.1\n"
        return build.Built(folder, envlock.lock_hash(lock), lock)


class FixtureBench:
    """Stands in for a scoring environment. Its scores are precision, recall and F1 of the
    directed edges against the fixture corpus's target, in the shape the benchmark's scorer
    writes. `calls` records every scoring call, with the folder it was told holds truth."""

    def __init__(self):
        self.calls = []

    def method_readable_files(self, root, pin, scenario, corpus_folder, work):
        return readable_files(corpus_folder)

    def lock(self, environment):
        return "bench==0.3.0\nnumpy==2.4.6\n"

    def score(self, root, pin, scenario, call, predictions, truth, arguments, out):
        given = json.loads(Path(arguments).read_text(encoding="utf-8"))
        self.calls.append((call, Path(truth), given["prediction"]))
        target = json.loads((Path(truth) / "graphs" / "scoring-target.json").read_text())
        edges = {tuple(edge) for edge in target["directed"]}
        prediction = json.loads((Path(predictions) / given["prediction"]).read_text())
        predicted = {(edge["src"], edge["dst"]) for edge in prediction["directed"]}
        tp = len(edges & predicted)
        precision = tp / len(predicted) if predicted else 0.0
        recall = tp / len(edges)
        f1 = 2 * tp / (len(predicted) + len(edges))
        result = {
            "program": {"scenario": scenario, "files": {}},
            "benchmark": {"version": pin.version, "commit": pin.commit},
            "environment": {"python": "3.11.0", "numpy": "2.4.6"},
            "call": {"name": call, "args": given},
            "output": {
                "directed": {
                    "f1": f1,
                    "precision": precision,
                    "recall": recall,
                    "tp": tp,
                    "fp": len(predicted) - tp,
                    "fn": len(edges) - tp,
                },
                "grain": given["grain"],
            },
        }
        Path(out).write_text(json.dumps(result), encoding="utf-8")
        return result


class Clock:
    """A clock a test moves: sleeping advances it, and calls `on_sleep` first."""

    def __init__(self):
        self.seconds, self.on_sleep, self.ticks = 0.0, None, 0

    def now(self):
        self.ticks += 1
        return f"2026-12-03T10:{self.ticks // 60:02d}:{self.ticks % 60:02d}Z"

    def clock(self):
        return self.seconds

    def sleep(self, seconds):
        if self.on_sleep is not None:
            self.on_sleep()
        self.seconds += seconds


def host(folder, root, dataset):
    """One scratch machine: its own marks, environments, runtime, scorer and clock. Returns
    `(the job's Host, its work folder, its cache folder)`."""
    folder = Path(folder)
    for name in ("marks", "envs", "work", "cache"):
        (folder / name).mkdir(parents=True, exist_ok=True)
    kept = marks.Marks(folder / "marks")
    clock = Clock()
    made = job.Host(
        root=Path(root),
        commit=COMMIT,
        marks=kept,
        environments=Environments(folder / "envs"),
        runtime=Performing(),
        download=DatasetHost(
            dataset, lambda: kept.holds_truth(f"{DATASET}:instances/xs/latent/seed=0")
        ),
        bench=FixtureBench(),
        now=clock.now,
        clock=clock.clock,
        sleep=clock.sleep,
    )
    return made, folder / "work", folder / "cache"


def dataset(folder):
    """The fixture corpus, published where a `DatasetHost` serves it from."""
    publish(folder)
    return Path(folder)


__all__ = ["TRUTH_EDGES"]
