"""Run the whole chain on a public corpus, and compare with the predecessor's landed numbers.

    python checks/chain_public.py --root . --benchmark 0.3.0 --work DIR

Run in the harness's own environment, on a Linux machine with a container runtime, with the
floors' environment and the benchmark version's scoring environment built. Everything it reads
is public, and it writes only under --work.

It plans both floors on the smallest rung, seed 0, at both grains, with the cut chosen on
validation among the values the predecessor swept, by the predecessor's rule. It then carries
the plan out as two hosts would: a method host and a truth host, here two marks folders on one
machine, meeting through a folder store. The method steps run in containers. Validation and
test are scored by the benchmark's own scorer, in its scoring environment.

For each of the four results it then requires, exactly:

- the cut the harness chose to be the one the predecessor froze;
- the score of the cut prediction to equal the predecessor's landed `score.json`;
- the score of the uncut ranking to equal its landed `score-ranking.json`;
- the entry to pass the chain check and land in a scratch record.

This is the chain end to end with nothing stood in for but the second machine. It is not a
run for the record: both "hosts" are one machine, which is exactly what the record refuses.

Exit status 1 if anything differs.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

from tbharness import describe, job, launch
from tbharness import plan as plans
from tbharness.bench import call
from tbharness.corpus.fetch import from_dataset_host
from tbharness.host import marks
from tbharness.isolate import build
from tbharness.isolate.docker import Docker
from tbharness.record import store
from tbharness.transfer.local import FolderStore

PREDECESSOR = "Mathugo/seq2cause"
PREDECESSOR_COMMIT = "9d1f66767bc634b14df2e94002ad78afe1cc5af0"  # tag paper-submission-2026-11-14
RAW = "https://raw.githubusercontent.com/{repository}/{commit}/{path}"
LANDED = "benchmarks/trace-bench/results/xs/latent/seed=0/{entry}/{grain}/{name}"
FREEZE = "benchmarks/trace-bench/freezes/2026-10-10-xs-latent-s0-floors.json"
ENTRIES = ("floor/bigram/none/frozen", "floor/topology/none/frozen")
GRAINS = ("request", "session")
COPIED = ("adapters", "benchmarks", "isolation", "scoring")
PLAN_NAME = "2026-12-03-chain-check.toml"

PLAN_HEAD = """# Written by checks/chain_public.py. Not a plan of the lab's.
scenario = "structure-population"
benchmark = "{benchmark}"
rungs = ["xs"]
variants = ["latent"]
require_committed_freeze = false
method_hosts = "one"
longest_wait_minutes = 1
poll_seconds = 30

[environment_build]
memory_gib = 6
processes = 4096
minutes = 30
"""

# The settings the predecessor's floor read recorded, and the cut values it swept.
PLAN_ENTRY = """
[[entries]]
entry = "{entry}"
adapter_version = 1
mode = "study"
grains = ["request", "session"]
seeds = [0]
data = "whole"
budget = "no budget stated"
cut = {{ rule = "strictly-above", values = {values} }}
replaces_benchmarking_conditions = false

[entries.fixed]
ordering = "end"
num_sequences = 0
sequence_sample = "head"
max_len = 64

[entries.sweep]

[entries.select]
rule = "arg-max"
object = "type-level"
metric = "directed.f1"
ties = [{{ by = "cut", prefer = "larger" }}]

[entries.rerun]
versions = []
entries = []

[entries.caps]
memory_gib = 4
processes = 512
seconds = 900
threads = 2

[entries.estimates]
memory_gib = 1
seconds = 60
"""


def fetch_predecessor(path, to):
    to.parent.mkdir(parents=True, exist_ok=True)
    url = RAW.format(repository=PREDECESSOR, commit=PREDECESSOR_COMMIT, path=path)
    request = urllib.request.Request(url, headers={"User-Agent": "trace-bench-harness-check"})
    with urllib.request.urlopen(request, timeout=60) as response:
        to.write_bytes(response.read())
    return json.loads(to.read_bytes())


class Skipping:
    """A clock for a wait that nobody will answer: sleeping passes the time at once. Each
    simulated host ends at its wait, and is started again once the other has done its part."""

    def __init__(self):
        self.seconds = 0.0

    def clock(self):
        return self.seconds

    def sleep(self, seconds):
        self.seconds += seconds


def scratch_checkout(root, work, benchmark, values):
    """A copy of what a run needs from the checkout, with the check's plan and an empty
    record. The real checkout is not written to."""
    checkout = work / "checkout"
    for name in COPIED:
        shutil.copytree(root / name, checkout / name)
    (checkout / "plans").mkdir()
    text = PLAN_HEAD.format(benchmark=benchmark)
    text += "".join(PLAN_ENTRY.format(entry=entry, values=json.dumps(values)) for entry in ENTRIES)
    (checkout / "plans" / PLAN_NAME).write_text(text, encoding="utf-8")
    return checkout


def host(folder, checkout, commit, runtime, environments):
    """One simulated machine: marks of its own, and its own cache and work folders."""
    for name in ("marks", "work", "cache"):
        (folder / name).mkdir(parents=True)
    waiting = Skipping()
    made = job.Host(
        root=checkout,
        commit=commit,
        marks=marks.Marks(folder / "marks"),
        environments=environments,
        runtime=runtime,
        download=from_dataset_host,
        bench=job.Bench(),
        now=launch.now,
        clock=waiting.clock,
        sleep=waiting.sleep,
    )
    return made, folder / "work", folder / "cache"


def run(root, benchmark, work, runtime, environments):
    """Carry the check out; return the number of things that differ."""
    root, work = Path(root).resolve(), Path(work).resolve()
    frozen = fetch_predecessor(FREEZE, work / "landed" / "freeze.json")
    checkout = scratch_checkout(root, work, benchmark, frozen["floor_taus"])
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()
    resolution = plans.resolve(checkout, plans.load(checkout, checkout / "plans" / PLAN_NAME))
    document = describe.describe(checkout, resolution)
    (work / "store").mkdir()
    method = host(work / "method-host", checkout, commit, runtime, environments)
    truth = host(work / "truth-host", checkout, commit, runtime, environments)

    def carry_out(machine, number, place):
        made, folder, cache = machine
        report = job.run(document, number, work / "store", place, folder, cache, made)
        print(f"host {number} ({report['side']}): {report['ended']}")
        return report

    # Both floors choose only their cut, so the method host reads validation and test without
    # waiting for the truth host, which then scores validation, writes each freeze and scores
    # test from it.
    first = carry_out(method, 1, "replica:simulated-method-host")
    if first["ended"] != job.COMPLETE:
        raise SystemExit(
            "the method host waited, and an entry that chooses only its cut waits for nothing"
        )
    last = carry_out(truth, 2, "replica:simulated-truth-host")
    if last["ended"] != job.COMPLETE:
        raise SystemExit("the truth host did not finish")

    (work / "staging").mkdir()
    staging = FolderStore(work / "staging")
    entries, _ = job.collect(document, work / "store", staging, work / "collecting")
    differing = 0

    def compare(what, ours, theirs):
        nonlocal differing
        difference = call.first_difference(ours, theirs, what)
        differing += bool(difference)
        print(f"{'DIFFERS' if difference else 'equal  '} {difference or what}")

    for name in sorted(entries):
        entry = entries[name]
        if entry is None:
            raise SystemExit(f"{name}: no result")
        roster_entry, grain = entry["coordinates"]["entry"], entry["conditions"]["grain"]
        print(f"--- {roster_entry} at the {grain} grain")
        compare(
            "the frozen cut",
            entry["freeze"]["cut"]["value"],
            frozen["cells"][f"{roster_entry}/{grain}"]["tau"],
        )
        for scored, landed in (
            ("type-level", "score.json"),
            ("type-level-ranking", "score-ranking.json"),
        ):
            path = LANDED.format(entry=roster_entry, grain=grain, name=landed)
            theirs = fetch_predecessor(path, work / "landed" / roster_entry / grain / landed)
            compare(f"the {scored} score", entry["scores"][scored]["output"], theirs)
        path, landed = store.land(checkout, entry, staging, store.RERUN_NOT_DECLARED, launch.now())
        print(f"{'landed ' if landed else 'DIFFERS: not landed'} {path}")
        differing += not landed
    problems = store.problems(checkout)
    for problem in problems:
        print(f"DIFFERS: the scratch record: {problem}")
    made, _, cache = method
    held = sorted(p.name for p in cache.rglob("*") if p.is_dir() and p.name in ("graphs", "labels"))
    if held or made.marks.listing()[0]["mark"] != marks.RAN_METHOD:
        print(f"DIFFERS: the method host holds truth folders {held}")
        differing += 1
    return differing + len(problems)


def build_parser():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.add_argument("--benchmark", required=True, help="the benchmark version, e.g. 0.3.0")
    parser.add_argument("--work", required=True, type=Path, help="an empty folder to work in")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.work.exists() and any(args.work.iterdir()):
        raise SystemExit(f"{args.work} is not empty")
    args.work.mkdir(parents=True, exist_ok=True)
    differing = run(args.root, args.benchmark, args.work, Docker(), build.of_this_host())
    print(f"{differing} differing")
    return 1 if differing else 0


if __name__ == "__main__":
    raise SystemExit(main())
