"""The import's entry writer and its dry run (plan D7; Verification, M4).

"The import fails closed": nothing reaches an entry that the classification does not name,
and no entry is proposed before the dry run of the whole import and every check on it pass.
Each check prints a count that must be zero; each test below breaks the earlier harness's
records in one way and reads the count that moves.

The earlier harness's repository is not needed: `Earlier` builds an exported tag in its
form, with the floors of five seeds, their freezes, validation steps and table, one cell of
a family the import does not write and a per-sequence score. Its root-cause tree holds no
result until a test adds an arm (`Earlier.rootcause`, and the fixtures of the later families).
`Earlier.external` adds an external method to it, and `Earlier.trace` TRACE
with one baseline."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from tbharness import canon, cli, conditions, manifest, summary
from tbharness.commands import importing as importing_command
from tbharness.importer import (
    classify,
    dryrun,
    entries,
    inventory,
    referencerows,
    reruns,
    rootcause,
    source,
)
from tbharness.importer import targets as targeting
from tbharness.importer.source import ImportRefused
from tbharness.record import declared, formats
from tbharness.scenarios import structure_population as structure
from tbharness.transfer import objectstore
from tbharness.transfer.local import FolderStore

NAME = "earlier-2026"
NOW = "2026-12-04T05:00:00Z"
AGAIN = "floors-again-26-12-03"  # the replica of a run that was made again
COMMIT = "9" * 40
STRUCTURE, ROOTCAUSE = "bench/structure", "bench/rootcause"
SOURCE = f"""
repository = "https://example.org/earlier-harness"
commit = "{COMMIT}"
tag = "submitted"
exported = ["results", "freezes", "tables"]

[trees]
structure = "{STRUCTURE}"
rootcause = "{ROOTCAUSE}"
"""
TABLE = """
review = []

[arguments]
ordering = "setting"
num_sequences = "setting"
sequence_sample = "setting"
max_len = "setting"
method_args = "setting"
settings = "chosen"
cells = "cut"
freeze = "freeze"
corpus = "coordinate"
rung = "coordinate"
variant = "coordinate"
seed = "coordinate"
split = "coordinate"
repo = "coordinate"
revision = "coordinate"
grain = "grain"
grains = "grain"
arms = "entry"
arm = "entry"
cell = "entry"
method = "entry"
floor_taus = "sweep"
val_tables = "provenance"
replica = "place"
output_folder = "mechanics"
run_dir = "mechanics"
sweep_dir = "mechanics"
reading = "setting"
corpus_dir = "coordinate"
export_record = "provenance"
rank_record = "provenance"
bootstrap_b = "scoring"
bootstrap_seed = "scoring"
prior_rung_record = "mechanics"
staging_ledger = "mechanics"
dest = "mechanics"
tier = "mechanics"
out = "mechanics"
workers = "mechanics"

[commands]

[validation]
differs = []

[fixed]
"""
# The root-cause roster of the fixture: no entry, until a test adds a family's arm.
TARGETS = "# the root-cause roster of the fixture\n"
# the reference rows the fixture's root-cause score files hold
REFERENCE_ROWS = """
[[rows]]
scenario = "rootcause-case"
name = "control/random"
landed_as = "random"
held_as = "block"
mode = "random"
reading = "none"
follows_the_window = []

[[rows]]
scenario = "rootcause-trace"
name = "control/trace-random"
landed_as = "control/trace-random"
held_as = "row"
mode = "random"
reading = "none"
follows_the_window = ["c"]

[[rows]]
scenario = "rootcause-trace"
name = "control/trace-callees"
landed_as = "control/trace-callees/hop0"
held_as = "row"
mode = "callees"
reading = "upstream-closure"
follows_the_window = ["c"]

[[rows]]
scenario = "rootcause-servicegraph"
name = "floor/topology"
landed_as = "floor_topology"
held_as = "block"
mode = "topology"
reading = "none"
follows_the_window = []

[[broadcast]]
scenario = "rootcause-trace"
prefix = "broadcast/"
mode = "broadcast"
ranking = "source_ranking_sha256"
follows_the_window = ["c"]
"""
ARMS = ("floor/bigram", "floor/topology")
CUTS = {"floor/bigram": 0.0, "floor/topology": 0.07}
SETTINGS = {"max_len": 64, "num_sequences": 0, "ordering": "end", "sequence_sample": "head"}
SEEDS = range(5)
# What an export record of the fixture says of the export: the fields of the benchmark's own.
EXPORTER = {
    "cases": [{"dir": "case-00", "inject_time": 1, "end_time": 2}],
    "config_hash": "c0ffee",
    "corpus_tool_version": "0.3.0",
    "labels_fields_read": ["inject_time_s", "end_time_s"],
    "labels_not_read": ["labels/faults.json"],
    "metrics": ["count", "error"],
    "rule": {"N": 10},
    "rung": "xs",
    "shard_s": 900,
    "width_s": 30,
    "window_s": 3600,
}
METHOD, METHOD_ARM, METHOD_CUT = "lmt", "lmt/topology", 0.07
METHOD_ARGS = ["epochs=200", "device=auto", "seed=0"]
SEARCHED, GRID = 10000, [1000, 10000, 100000]
METHOD_SHA = "c" * 64
# The TRACE family of the fixture: one arm at two cuts, and one baseline with a probe of
# its own. `PROBE_OF` is the probe each arm reads, which is the name its reads know it by.
CORE, SHAPLEY = "trace/core/fixed", "baseline/shapley/none"
TRACE_CELLS = (f"{CORE}/frozen", f"{CORE}/shipped", f"{SHAPLEY}/frozen")
PROBE_OF = {f"{CORE}/frozen": "core", f"{CORE}/shipped": "core", f"{SHAPLEY}/frozen": "shapley"}
CHOSEN_OF = {"core": (1, 8, 1), "shapley": (2, 0, 2)}  # context, particles, guidance
MODEL_SHA, PREPARED_SHA = "d" * 64, "e" * 64
BUDGET = {"configs_tried_on_val": 1, "total_steps": 12000, "wall_clock_s": 30.0}
TRAINING = {"lr": 0.0003, "steps": 12000}
READ = {"max_lag": 63, "max_len": 64, "ordering": "end", "sequence_sample": "head"}
TRACE_SETTINGS = READ | TRAINING | {"cells_sequences": 0, "num_sequences": 0}
TRACE_TABLE = (
    TABLE.replace(
        "[arguments]\n",
        """[arguments]
cells_sequences = "setting"
lr = "setting"
max_lag = "setting"
shapley_sequences = "setting"
steps = "setting"
context = "chosen"
guidance = "chosen"
particles = "chosen"
contexts = "sweep"
noises = "sweep"
particles_grid = "sweep"
probes = "sweep"
taus = "sweep"
noise = "entry"
probe = "entry"
prepare_record = "provenance"
pretrain_results = "provenance"
model = "mechanics"
""",
    )
    .replace(
        "[commands]\n",
        """[commands."structure.sweep"]
guidance = "sweep"

[commands."structure.prepare"]
grain = "fixed"

[commands."structure.pretrain"]
grain = "fixed"
""",
    )
    .replace("differs = []", 'differs = ["cells_sequences"]')
    .replace(
        "[fixed]\n",
        """[fixed."structure.prepare"]
grain = "session"

[fixed."structure.pretrain"]
grain = "session"
""",
    )
)


def _write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, sort_keys=True), encoding="utf-8")


def _edit(path, change):
    document = json.loads(path.read_text(encoding="utf-8"))
    change(document)
    path.write_text(json.dumps(document, sort_keys=True), encoding="utf-8")


def _meta(command, minute, replica=None):
    meta = {
        "command": command,
        "started": f"2026-10-10T02:{minute:02d}:00Z",
        "finished": f"2026-10-10T02:{minute:02d}:30Z",
        "git_commit": {"sha": "8" * 40, "dirty": False},
        "tool": "earlier-harness",
        "tool_version": "0.1.0",
        "tracebench": "0.3.0",
        "wall_clock_s": 30.0,
        "platform": "Linux x86_64",
        "n_cpu": 4,
        "host_ram_gb": 15.0,
        "gpu_name": "none",
        "peak_rss_bytes": 1000,
        "peak_device_bytes": 0,
        "environment_export": ["packaging @ file:///srv/build/work"],
    }
    if replica is not None:
        meta["replica"] = replica
    return meta


def _score(seed, arm):
    base = 0.3 + 0.01 * seed + (0.2 if arm == "floor/topology" else 0.0)
    return {
        "directed": {"f1": base, "shd": 100 + seed},
        "skeleton": {"f1": base + 0.05, "shd": 90 + seed},
        "bidirected": {"recall": 0.0},
        "orientation": {"accuracy": 0.8},
        "shd_mixed": 110 + seed,
    }


def _ranking_score(seed):
    return {"auroc": {"directed": 0.6 + 0.01 * seed}, "average_precision": {"directed": 0.2}}


def _table_row(arm):
    """One row of an earlier comparison table: the five seeds' numbers with their summary."""
    flat = {}
    for seed in SEEDS:
        score = _score(seed, arm) | _ranking_score(seed)
        for axis, value in score.items():
            for key, number in value.items() if isinstance(value, dict) else [("", value)]:
                flat.setdefault(f"{axis}.{key}".rstrip("."), []).append(float(number))
    return {
        "corpus_ids": [f"xs/latent/seed={seed}" for seed in SEEDS],
        "metrics": {
            metric: {"metric": metric, "values": values, **summary.five_seed_summary(values)}
            for metric, values in flat.items()
        },
    }


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Earlier:
    """An exported tag in the earlier harness's form, under `folder`, and the work folders
    that hold its prediction files, under `held`."""

    def __init__(self, tmp_path):
        self.folder = tmp_path / "tree"
        self.held = tmp_path / "held"
        self.root = tmp_path / "checkout"
        self.tmp = tmp_path
        (self.root / "imports" / NAME).mkdir(parents=True)
        (self.root / "imports" / NAME / "source.toml").write_text(SOURCE)
        (self.root / "imports" / NAME / "classification.toml").write_text(TABLE)
        (self.root / "imports" / NAME / reruns.FILE).write_text("# no run was made again\n")
        (self.root / "imports" / NAME / targeting.FILE).write_text(TARGETS)
        (self.root / "imports" / NAME / referencerows.FILE).write_text(REFERENCE_ROWS)
        for seed in SEEDS:
            self._corpus(seed)
        self._table()
        # a cell of a family that is not written; and a root-cause tree with no result yet
        other = self.corpus(0) / "trace/core/shipped/frozen/request"
        _write(other / "annotate.json", {"arm_class": "unwritten"})
        _write(other / "score.json", {})
        (self.folder / ROOTCAUSE / "results").mkdir(parents=True)

    def corpus(self, seed):
        return self.folder / STRUCTURE / "results" / "xs" / "latent" / f"seed={seed}"

    def cell(self, seed, arm):
        return self.corpus(seed) / arm / "none" / "frozen" / "request"

    def work(self, seed, step):
        return f"out/floors-xs-s{seed}/{step}"

    def study(self, name, **settings):
        """Add a study family beside the main results: the same cells, read again with other
        settings, in a result folder and a tables folder of its own."""
        tree = self.folder / STRUCTURE
        shutil.copytree(tree / "results", tree / name)
        for record in (tree / name).rglob("run/arguments.json"):
            if json.loads(record.read_text())["command"] == "floors":
                _edit(record, lambda d: d["arguments"].update(settings))
        suffix = name.removeprefix("results")
        shutil.copytree(tree / "tables" / "xs-latent", tree / "tables" / f"xs-latent{suffix}")
        _edit(
            tree / "tables" / f"xs-latent{suffix}" / "run" / "arguments.json",
            lambda d: d["arguments"].update(
                results_dir=name, output_folder=f"tables/xs-latent{suffix}"
            ),
        )
        source_file = self.root / "imports" / NAME / "source.toml"
        source_file.write_text(
            source_file.read_text().replace('"results", ', f'"results", "{name}", ')
        )

    def external(self):
        """Add an external method to every corpus, as the earlier harness landed one: a
        validation read over a grid of its one searched value, a validation scoring whose
        table is held, a freeze that ran elsewhere over a copy of that table (so it names
        the table in a folder no run wrote to, and by its hash), a test read at the frozen
        value, and the method's rows in a second table of the main results."""
        for seed in SEEDS:
            self._external(seed)
        table = json.loads(self.table().read_text())
        flat = {}
        for seed in SEEDS:
            score = _score(seed, METHOD_ARM) | _ranking_score(seed)
            for axis, value in score.items():
                for key, number in value.items() if isinstance(value, dict) else [("", value)]:
                    flat.setdefault(f"{axis}.{key}".rstrip("."), []).append(float(number))
        table["cells"][f"{METHOD_ARM}/none/frozen/request"] = {
            "corpus_ids": [f"xs/latent/seed={seed}" for seed in SEEDS],
            "metrics": {
                metric: {"metric": metric, "values": values, **summary.five_seed_summary(values)}
                for metric, values in flat.items()
            },
        }
        _write(self.second_table(), table)
        self._run(
            self.second_table().parent,
            "report",
            {"results_dir": "results", "rung": "xs", "variant": "latent"}
            | {"output_folder": "tables/xs-latent-methods"},
            {"report": "xs-latent.json"},
            _meta("report", 21),
        )

    def second_table(self):
        return self.folder / STRUCTURE / "tables" / "xs-latent-methods" / "xs-latent.json"

    def method_work(self, seed, step):
        return f"out/{METHOD}-xs-s{seed}/{step}"

    def method_freeze(self, seed):
        name = f"freezes/2026-10-10-xs-latent-s{seed}-external-{METHOD}.json"
        return self.folder / STRUCTURE / name

    def val_table(self, seed):
        return self.held / self.method_work(seed, "scoresweep-request") / "val-table.json"

    def _external(self, seed):
        corpus_id = f"xs/latent/seed={seed}"
        instance = f"corpora/instances/{corpus_id}"
        cell = f"{METHOD_ARM}/none/frozen/request"
        freeze_path = self.method_freeze(seed).relative_to(self.folder / STRUCTURE).as_posix()
        frozen = {"path": freeze_path, "sha": "7" * 40, "committed_at": "2026-10-09T22:05:00-04:00"}
        replica = "bench-26-10-10-lmt.tfvars"
        read = {**SETTINGS, "arms": [METHOD_ARM], "corpus": instance, "grain": "request"}
        read |= {"method": METHOD, "method_args": list(METHOD_ARGS), "replica": replica}
        read |= {"rung": "xs", "seed": seed}
        said = {"setting_name": "prior_weight_milli", "method_commit": "6" * 40}
        said |= {"method_sha256": METHOD_SHA, "mask_mode": "count", "hard_output": False}
        sweep = self.corpus(seed) / f"{METHOD}-val-sweep"
        self._run(
            sweep / f"{METHOD}-val-request",
            METHOD,
            {**read, "split": "val", "cells": ["none"], "freeze": None, "settings": list(GRID)}
            | {"output_folder": self.method_work(seed, "val-request")},
            said,
            _meta(METHOD, 1, replica),
        )
        self._run(
            sweep / "pull-score",
            "pull",
            {"repo": "lab/bench", "revision": "v0.3.0", "rung": "xs", "seed": seed}
            | {"variant": "latent", "output_folder": self.method_work(seed, "pull-score")},
            {},
            _meta("pull", 0),
        )
        self._run(
            sweep / "scoresweep-request",
            "scoresweep",
            {"arms": [METHOD_ARM], "corpus": instance, "floor_taus": [0.0, 0.07]}
            | {"grains": ["request"], "sweep_dir": self.method_work(seed, "val-request")}
            | {"output_folder": self.method_work(seed, "scoresweep-request")},
            {"val_table": "val-table.json"},
            _meta("scoresweep", 2),
        )
        _write(self.val_table(seed), {"rows": [{"seed": seed, "tau": METHOD_CUT}]})
        table_sha = hashlib.sha256(self.val_table(seed).read_bytes()).hexdigest()
        self._run(
            self.corpus(seed) / f"{METHOD}-freeze",
            "freeze",
            {"rung": "xs", "seed": seed, "variant": "latent"}
            | {"val_tables": [f"out/{METHOD}-xs-s{seed}-copy/ss-request/val-table.json"]}
            | {"output_folder": f"out/{METHOD}-xs-s{seed}-copy/freeze"},
            {"freeze": freeze_path},
            _meta("freeze", 3),
        )
        _write(
            self.method_freeze(seed),
            {
                "corpus_id": corpus_id,
                "family": "external",
                "frozen_at": "2026-10-10T02:03:30Z",
                "val_tables": [{"name": "val-table.json", "sha256": table_sha}],
                "cells": {cell: {"N": SEARCHED, "tau": METHOD_CUT, "val_directed_f1": 0.3}},
            },
        )
        fit = {"device": "cuda", "epochs": 200, "setting": SEARCHED}
        fit |= {"method_args": {"epochs": 200, "device": "auto", "seed": 0, "fit": "torch"}}
        self._run(
            self.corpus(seed) / "test-read" / f"{METHOD}-topology-request",
            METHOD,
            {**read, "split": "test", "freeze": freeze_path, "settings": [SEARCHED]}
            | {"cells": [f"{cell}={METHOD_CUT}"]}
            | {"output_folder": self.method_work(seed, "test-request")},
            {
                **said,
                "freeze": frozen,
                "facts": {METHOD_ARM: {"fits": {str(SEARCHED): fit}, "n_events": 9}},
                "inputs": {METHOD_ARM: ["views/end-request"]},
            },
            _meta(METHOD, 10, replica),
        )
        folder = self.cell(seed, METHOD_ARM)
        score = _score(seed, METHOD_ARM)
        _write(folder / "score.json", score)
        _write(folder / "score-ranking.json", _ranking_score(seed))
        _write(
            folder / "annotate.json",
            {
                "arm": METHOD_ARM,
                "arm_class": "external",
                "budget": None,
                "cell": cell,
                "corpus_id": corpus_id,
                "cut": "frozen",
                "frozen": {"N": SEARCHED, "c": 0, "g": 0, "tau": METHOD_CUT, "freeze": frozen},
                "grain": "request",
                "path": "none",
                "probe": "lmt-topology",
                "rung": "xs",
                "score": score,
                "score_ranking": _ranking_score(seed),
                "seed": seed,
                "split": "test",
                "tool_version": "0.3.0",
                "variant": "latent",
            },
        )
        self._run(
            folder,
            "annotate",
            {"cell": cell, "corpus": instance, "run_dir": self.method_work(seed, "test-request")}
            | {"output_folder": f"results/{corpus_id}/{cell}"},
            {},
            _meta("annotate", 12),
        )
        ranking = {
            "directed": [
                {"src": "1:ok", "dst": "2:ok", "score": 0.5},
                {"src": "2:ok", "dst": "3:ok", "score": 0.07},
            ],
            "bidirected": [],
            "meta": {"arm": METHOD_ARM},
        }
        work = self.held / self.method_work(seed, "test-request")
        _write(work / "ranking-request-lmt-topology-none.json", ranking)
        _write(
            work / "prediction-request-lmt-topology-none-frozen.json",
            {**structure.cut(ranking, METHOD_CUT), "meta": {"arm": METHOD_ARM}},
        )

    def trace(self):
        """Add TRACE to every corpus, as the earlier harness landed it: a
        model trained once, a validation sweep over two probes, a validation scoring whose
        table a tracked manifest names, a freeze that ran elsewhere over a copy of that
        table, one test read a probe, and three cells. The classification gains the rows
        those records need."""
        (self.root / "imports" / NAME / "classification.toml").write_text(TRACE_TABLE)
        for seed in SEEDS:
            self._trace(seed)

        def rows(table):
            for name in TRACE_CELLS:
                table["cells"][f"{name}/request"] = _table_row(name.rsplit("/", 2)[0])

        _edit(self.table(), rows)

    def trace_work(self, seed, step):
        return f"out/ref-xs-s{seed}/{step}"

    def trace_freeze(self, seed):
        return self.folder / STRUCTURE / f"freezes/2026-10-10-xs-latent-s{seed}.json"

    def trace_table(self, seed):
        return self.held / self.trace_work(seed, "scoresweep-request") / "val-table.json"

    def trace_read(self, seed, probe):
        return self.corpus(seed) / "test-read" / f"discover-request-{probe}" / "run"

    def tracked_manifest(self, path, records, files):
        """Track a manifest of a machine's output: the records of the runs it made, each
        with its three files, and other files it wrote (`{its path as written: the file}`)."""
        named = {}
        for record in records:
            wrote = json.loads((record / "arguments.json").read_text())["arguments"]
            for name in ("arguments.json", "results.json", "run_meta.json"):
                files = files | {f"{wrote['output_folder']}/run/{name}": record / name}
        for wrote, file in files.items():
            named[wrote.removeprefix("out/")] = {
                "bytes": file.stat().st_size,
                "sha256": _sha(file),
            }
        _write(path, {"files": named, "run_name": "out", "schema": "seq2causebench/artifacts@1"})

    def _trace(self, seed):
        corpus_id = f"xs/latent/seed={seed}"
        instance = f"corpora/instances/{corpus_id}"
        freeze_path = self.trace_freeze(seed).relative_to(self.folder / STRUCTURE).as_posix()
        frozen = {"path": freeze_path, "sha": "7" * 40, "committed_at": "2026-10-09T22:05:00-04:00"}
        on_validation, on_test = "bench-26-10-10-ref-val.tfvars", "bench-26-10-10-ref-test.tfvars"
        sweep = self.corpus(seed) / "val-sweep"
        self._run(
            sweep / "prepare",
            "prepare",
            {"corpus": instance, "grain": "session", "max_len": 64, "ordering": "end"}
            | {"output_folder": self.trace_work(seed, "prepare")},
            {"prepare_json": "prepare.json"},
            _meta("prepare", 0),
        )
        self._run(
            sweep / "pretrain",
            "pretrain",
            {**TRAINING, "corpus": instance, "grain": "session", "max_len": 64, "ordering": "end"}
            | {"prepare_record": self.trace_work(seed, "prepare"), "replica": on_validation}
            | {"seed": seed, "output_folder": self.trace_work(seed, "pretrain")},
            {"model_sha256": MODEL_SHA, "budget": dict(BUDGET)}
            | {"prepare_record": {"prepare_json_sha256": PREPARED_SHA, "vocab_size": 9}},
            _meta("pretrain", 0, on_validation),
        )
        self._run(
            sweep / "sweep-request",
            "sweep",
            {**READ, "corpus": instance, "rung": "xs", "seed": seed, "split": "val"}
            | {"grains": ["request"], "probes": ["core", "shapley"], "noises": ["all", "real"]}
            | {"contexts": [1, 2], "particles_grid": [2, 8], "guidance": 3}
            | {"num_sequences": [0], "shapley_sequences": [0], "replica": on_validation}
            | {"model": self.trace_work(seed, "pretrain") + "/model"}
            | {"output_folder": self.trace_work(seed, "sweep-request")},
            {"model_sha256": MODEL_SHA},
            _meta("sweep", 1, on_validation),
        )
        self._run(
            sweep / "pull-score",
            "pull",
            {"repo": "lab/bench", "revision": "v0.3.0", "rung": "xs", "seed": seed}
            | {"variant": "latent", "output_folder": self.trace_work(seed, "pull-score")},
            {},
            _meta("pull", 1),
        )
        self._run(
            sweep / "scoresweep-request",
            "scoresweep",
            {"corpus": instance, "grains": ["request"], "taus": [0.0, 0.07]}
            | {"sweep_dir": self.trace_work(seed, "sweep-request")}
            | {"output_folder": self.trace_work(seed, "scoresweep-request")},
            {"val_table": "val-table.json", "model_sha256": MODEL_SHA},
            _meta("scoresweep", 2),
        )
        rows = [
            {"arm": name.rsplit("/", 2)[0], "path": name.split("/")[2], "grain": "request"}
            for name in TRACE_CELLS
        ]
        _write(self.trace_table(seed), {"cells": rows, "seed": seed})
        self.tracked_manifest(
            sweep / "artifacts.json",
            [
                sweep / step / "run"
                for step in ("pull-score", "scoresweep-request", "sweep-request")
            ],
            {
                self.trace_work(seed, "scoresweep-request") + "/val-table.json": self.trace_table(
                    seed
                )
            },
        )
        self._run(
            self.corpus(seed) / "freeze",
            "freeze",
            {"rung": "xs", "seed": seed, "variant": "latent"}
            | {"pretrain_results": f"out/ref-xs-s{seed}-val/pretrain/run/results.json"}
            | {"val_tables": [f"out/ref-xs-s{seed}-val/scoresweep-request/val-table.json"]}
            | {"output_folder": f"results/{corpus_id}/freeze"},
            {"freeze": freeze_path},
            _meta("freeze", 3),
        )
        cells = {}
        for name in TRACE_CELLS:
            context, particles, guidance = CHOSEN_OF[PROBE_OF[name]]
            cells[f"{name}/request"] = {"N": particles, "c": context, "g": guidance}
            cells[f"{name}/request"] |= {"noise": "all", "probe": PROBE_OF[name]}
            cells[f"{name}/request"] |= {"tau": None if name.endswith("/shipped") else 0.07}
        _write(
            self.trace_freeze(seed),
            {
                "corpus_id": corpus_id,
                "frozen_at": "2026-10-10T02:03:30Z",
                "val_tables": [{"name": "val-table.json", "sha256": _sha(self.trace_table(seed))}],
                "cells": cells,
            },
        )
        ranking = {
            "directed": [
                {"src": "1:ok", "dst": "2:ok", "score": 0.5},
                {"src": "2:ok", "dst": "3:ok", "score": 0.07},
            ],
            "bidirected": [],
        }
        written = {}
        for probe in ("core", "shapley"):
            context, particles, guidance = CHOSEN_OF[probe]
            names = [name for name in TRACE_CELLS if PROBE_OF[name] == probe]
            work = self.trace_work(seed, f"discover-request-{probe}")
            cut = ["shipped" if name.endswith("/shipped") else "0.07" for name in names]
            self._run(
                self.trace_read(seed, probe).parent,
                "discover",
                {**READ, "corpus": instance, "rung": "xs", "seed": seed, "split": "test"}
                | {"grain": "request", "probe": probe, "noise": "all", "freeze": freeze_path}
                | {"context": context, "particles": particles, "guidance": guidance}
                | {
                    "cells": [
                        f"{name}/request={value}" for name, value in zip(names, cut, strict=True)
                    ]
                }
                | {"cells_sequences": 0, "num_sequences": 0, "replica": on_test}
                | {"model": f"input/ref-xs-s{seed}/model", "output_folder": work},
                {"freeze": frozen, "model_sha256": MODEL_SHA, "n_probed": 9, "n_sequences": 9}
                | {"cells": {f"{name}/request": {"n_edges": 1} for name in names}},
                _meta("discover", 10, on_test),
            )
            for name in names:
                arm, path, cut_name = name.rsplit("/", 2)
                slug = arm.replace("/", "-")
                kept = structure.cut(ranking, 0.07)
                if cut_name == "shipped":  # the algorithm's own cut: not the cut at any one value
                    kept = {"directed": ranking["directed"][1:], "bidirected": []}
                files = {
                    f"prediction-request-{slug}-{path}-{cut_name}.json": kept,
                    f"ranking-request-{slug}-{path}.json": ranking,
                }
                for file_name, content in files.items():
                    _write(self.held / work / file_name, {**content, "meta": {"arm": arm}})
                    written[f"{work}/{file_name}"] = self.held / work / file_name
                self._trace_cell(seed, name, probe, frozen, work)
        self.tracked_manifest(
            self.corpus(seed) / "test-read" / "artifacts.json",
            [self.trace_read(seed, probe) for probe in ("core", "shapley")],
            written,
        )

    def _trace_cell(self, seed, name, probe, frozen, work):
        corpus_id = f"xs/latent/seed={seed}"
        arm, path, cut_name = name.rsplit("/", 2)
        cell = f"{name}/request"
        context, particles, guidance = CHOSEN_OF[probe]
        folder = self.corpus(seed) / name / "request"
        score = _score(seed, arm)
        _write(folder / "score.json", score)
        _write(folder / "score-ranking.json", _ranking_score(seed))
        chosen = {"N": particles, "c": context, "g": guidance}
        _write(
            folder / "annotate.json",
            {
                "arm": arm,
                "arm_class": "baseline" if arm.startswith("baseline/") else "reference",
                "budget": dict(BUDGET),
                "cell": cell,
                "corpus_id": corpus_id,
                "cut": cut_name,
                "files": {"discover_run": Path(work).name, "score": "score.json"},
                "frozen": chosen
                | {"tau": None if cut_name == "shipped" else 0.07}
                | {"freeze": frozen},
                "grain": "request",
                "model_sha256": MODEL_SHA,
                "noise": "all",
                "path": path,
                "probe": probe,
                "rung": "xs",
                "score": score,
                "score_ranking": _ranking_score(seed),
                "seed": seed,
                "split": "test",
                "tool_version": "0.3.0",
                "variant": "latent",
            },
        )
        self._run(
            folder,
            "annotate",
            {"cell": cell, "corpus": f"corpora/instances/{corpus_id}", "run_dir": work}
            | {"pretrain_results": f"input/ref-xs-s{seed}/pretrain-run/results.json"}
            | {"output_folder": f"out/ref-xs-s{seed}/results/{cell}"},
            {},
            _meta("annotate", 12),
        )

    def manifest(self, seed, arm, change=None, name="floors-artifacts.json"):
        """Track a manifest, as the earlier harness wrote one for a pushed run folder, that
        names the two request-grain prediction files of one arm of one corpus. Returns
        `{scored object: the held file}`."""
        slug = arm.replace("/", "-")
        work = self.held / self.work(seed, "test-request")
        held = {
            structure.TYPE_LEVEL: work / f"prediction-request-{slug}-none-frozen.json",
            structure.RANKING: work / f"ranking-request-{slug}-none.json",
        }
        files = {}
        for file in held.values():
            data = file.read_bytes()
            key = file.relative_to(self.held / "out").as_posix()
            files[key] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        document = {"files": files, "run_name": "out", "schema": "seq2causebench/artifacts@1"}
        (change or (lambda d: None))(document)
        _write(self.corpus(seed) / "test-read" / name, document)
        return held

    def freeze(self, seed):
        return self.folder / STRUCTURE / f"freezes/2026-10-10-xs-latent-s{seed}-floors.json"

    def _run(self, folder, command, arguments, results, meta):
        _write(folder / "run" / "arguments.json", {"command": command, "arguments": arguments})
        _write(folder / "run" / "results.json", {"status": "ok", **results})
        _write(folder / "run" / "run_meta.json", meta)

    def _corpus(self, seed):
        corpus_id = f"xs/latent/seed={seed}"
        instance = f"corpora/instances/{corpus_id}"
        freeze_path = f"freezes/2026-10-10-xs-latent-s{seed}-floors.json"
        frozen = {"path": freeze_path, "sha": "7" * 40, "committed_at": "2026-10-09T22:05:00-04:00"}
        replica = "local-floors" if seed else "bench-26-10-10-floors.tfvars"
        read = {**SETTINGS, "arms": list(ARMS), "corpus": instance, "grain": "request"}
        read |= {"replica": replica, "rung": "xs", "seed": seed}
        sweep = self.corpus(seed) / "floors-val-sweep"
        self._run(
            sweep / "floors-val-request",
            "floors",
            {**read, "split": "val", "cells": ["none"], "freeze": None}
            | {"output_folder": self.work(seed, "val-request")},
            {},
            _meta("floors", 1, replica),
        )
        self._run(
            sweep / "pull-score",
            "pull",
            {"repo": "lab/bench", "revision": "v0.3.0", "rung": "xs", "seed": seed}
            | {"variant": "latent", "output_folder": self.work(seed, "pull-score")},
            {},
            _meta("pull", 0),
        )
        self._run(
            sweep / "scoresweep-request",
            "scoresweep",
            {"corpus": instance, "floor_taus": [0.0, 0.07], "grains": ["request"]}
            | {"sweep_dir": self.work(seed, "val-request")}
            | {"output_folder": self.work(seed, "scoresweep-request")},
            {},
            _meta("scoresweep", 2),
        )
        self._run(
            self.corpus(seed) / "floors-freeze",
            "freeze",
            {"rung": "xs", "seed": seed, "variant": "latent"}
            | {"val_tables": [self.work(seed, "scoresweep-request") + "/val-table.json"]}
            | {"output_folder": f"results/{corpus_id}/floors-freeze"},
            {"freeze": freeze_path},
            _meta("freeze", 3),
        )
        _write(
            self.freeze(seed),
            {
                "corpus_id": corpus_id,
                "frozen_at": "2026-10-10T02:03:30Z",
                "val_tables": [{"name": "val-table.json", "sha256": "a" * 64}],
                "cells": {
                    f"{arm}/none/frozen/request": {"tau": CUTS[arm], "val_directed_f1": 0.3}
                    for arm in ARMS
                },
            },
        )
        self._run(
            self.corpus(seed) / "test-read" / "floors-request",
            "floors",
            {**read, "split": "test", "freeze": freeze_path}
            | {"cells": [f"{arm}/none/frozen/request={CUTS[arm]}" for arm in ARMS]}
            | {"output_folder": self.work(seed, "test-request")},
            {
                "freeze": frozen,
                "facts": {arm: {"n_pairs": 3} for arm in ARMS},
                "inputs": {arm: ["views/end-request"] for arm in ARMS},
            },
            _meta("floors", 10, replica),
        )
        for arm in ARMS:
            cell = f"{arm}/none/frozen/request"
            folder = self.cell(seed, arm)
            score = _score(seed, arm)
            _write(folder / "score.json", score)
            _write(folder / "score-ranking.json", _ranking_score(seed))
            _write(
                folder / "annotate.json",
                {
                    "arm": arm,
                    "arm_class": "floor",
                    "budget": None,
                    "cell": cell,
                    "corpus_id": corpus_id,
                    "coverage": {"reachable_recall_ceiling": 0.5},
                    "cut": "frozen",
                    "frozen": {"N": 0, "c": 0, "g": 0, "tau": CUTS[arm], "freeze": frozen},
                    "grain": "request",
                    "path": "none",
                    "probe": arm.split("/")[1],
                    "rung": "xs",
                    "score": score,
                    "score_ranking": _ranking_score(seed),
                    "seed": seed,
                    "split": "test",
                    "tool_version": "0.3.0",
                    "variant": "latent",
                },
            )
            self._run(
                folder,
                "annotate",
                {"cell": cell, "corpus": instance, "run_dir": self.work(seed, "test-request")}
                | {"output_folder": f"results/{corpus_id}/{cell}"},
                {},
                _meta("annotate", 12),
            )
            slug = arm.replace("/", "-")
            ranking = {
                "directed": [
                    {"src": "1:ok", "dst": "2:ok", "score": 0.5},
                    {"src": "2:ok", "dst": "3:ok", "score": 0.07},
                    {"src": "3:ok", "dst": "1:ok", "score": 0.01 * (seed + 1)},
                ],
                "bidirected": [],
                "meta": {"arm": arm},
            }
            work = self.held / self.work(seed, "test-request")
            _write(work / f"ranking-request-{slug}-none.json", ranking)
            _write(
                work / f"prediction-request-{slug}-none-frozen.json",
                {**structure.cut(ranking, CUTS[arm]), "meta": {"arm": arm}},
            )
        _write(self.cell(seed, ARMS[0]) / "seqscore-adjacent" / "seqscore.json", {"f1": 0.1})

    def table(self):
        return self.folder / STRUCTURE / "tables" / "xs-latent" / "xs-latent.json"

    def _table(self):
        cells = {}
        for arm in ARMS:
            flat = {}
            for seed in SEEDS:
                score = _score(seed, arm) | _ranking_score(seed)
                for axis, value in score.items():
                    for key, number in value.items() if isinstance(value, dict) else [("", value)]:
                        flat.setdefault(f"{axis}.{key}".rstrip("."), []).append(float(number))
            metrics = {
                metric: {"metric": metric, "values": values, **summary.five_seed_summary(values)}
                for metric, values in flat.items()
            }
            metrics["coverage.reachable_recall_ceiling"] = {"mean": 0.5, "values": [0.5] * 5}
            cells[f"{arm}/none/frozen/request"] = {
                "corpus_ids": [f"xs/latent/seed={seed}" for seed in SEEDS],
                "metrics": metrics,
            }
        _write(self.table(), {"cells": cells})
        self._run(
            self.table().parent,
            "report",
            {"results_dir": "results", "rung": "xs", "variant": "latent"}
            | {"output_folder": "tables/xs-latent"},
            {"report": "xs-latent.json"},
            _meta("report", 20),
        )

    def importing(self):
        return entries.Import(
            source.load(self.root, NAME),
            classify.load(self.root, NAME),
            reruns.load(self.root, NAME),
            targeting.load(self.root, NAME),
            referencerows.load(self.root, NAME),
            self.folder,
            self.held,
        )

    def rc_corpus(self, seed):
        return self.folder / ROOTCAUSE / "results" / "xs" / "latent" / f"seed={seed}"

    def rootcause(self, name="rca/y", grain="time-series"):
        """Add a published root-cause arm to the tag, on every corpus: an export and a fetch
        of the corpus, and the arm's rank record, its ranking keyed by case, its score and
        its score record, each record stating the hash of the one it read. And its row of
        the targets table: the one configuration it landed, with no setting."""
        arm = name.replace("/", "-")
        for seed in SEEDS:
            corpus_id, corpus = f"xs/latent/seed={seed}", self.rc_corpus(seed)
            if not (corpus / "export").exists():
                self._run(
                    corpus / "pull-rca",
                    "pull",
                    {"dest": "corpora", "output_folder": f"results/{corpus_id}/pull-rca"}
                    | {"repo": "example/bench", "revision": "v0.3.0", "tier": "rca"}
                    | {"rung": "xs", "seed": seed, "variant": "latent"},
                    {"corpus": f"instances/{corpus_id}"},
                    _meta("pull", 29),
                )
                self._run(
                    corpus / "export",
                    "export",
                    {"corpus_dir": f"corpora/instances/{corpus_id}", "out": f"exports/xs-s{seed}"}
                    | {"output_folder": f"results/{corpus_id}/export", "rung": "xs", "workers": 2},
                    {"corpus_id": corpus_id, "export_dir": "/srv/work/exports", "rung": "xs"}
                    | {
                        "stage": "export",
                        "exporter": dict(EXPORTER, corpus_dir_name=f"seed={seed}"),
                    },
                    _meta("export", 30),
                )
            folder = corpus / arm
            self._run(
                folder / "rank",
                "rank",
                {"arm": name, "export_record": f"results/{corpus_id}/export", "rung": "xs"}
                | {"output_folder": f"results/{corpus_id}/{arm}/rank"}
                | {"prior_rung_record": "smallest-rung", "staging_ledger": "plans/ledger.json"},
                {"arm": name, "corpus_id": corpus_id, "rung": "xs", "stage": "rank"}
                | {"cases": [{"case_dir": "case-00"}], "code": {"commit": "5" * 40, "repo": "x/y"}}
                | {"export_record_sha256": _sha(corpus / "export" / "run" / "results.json")}
                | {"misses_by_reason": {}, "n_cases": 2, "n_empty_rankings": 0}
                | {"n_filled_cells": 0, "n_metrics_lt_min_pre": 0, "n_unranked_cases": 0}
                | {"ranking_file": "ranking-positional.json", "ranking_sha256": "a" * 64}
                | {"staging": {"form": "smallest-rung", "previous_rung": None, "rung": "xs"}},
                _meta("rank", 31),
            )
            _write(folder / "ranking.json", {"cases": {f"xs_svc-{seed}_crash_0": ["svc-a", arm]}})
            score = {
                "axis": "ranking",
                "bootstrap": {"b": 2000, "seed": 0, "level": 0.95, "intervals": {}},
                "cases": [],
                "corpus_dir_name": f"seed={seed}",
                "metrics": {"ac@1": 0.5, "avg@5": 0.1 * (seed + 1), "n_cases": 2},
                "n_missing": 0,
                "random": {"ac@1": 0.2, "n_candidates": 5},
            }
            _write(folder / "score-rca.json", score)
            self._run(
                folder,
                "score-rca",
                {
                    "bootstrap_b": 2000,
                    "bootstrap_seed": 0,
                    "rank_record": f"results/{corpus_id}/{arm}/rank",
                }
                | {"corpus_dir": f"corpora/instances/{corpus_id}"}
                | {"output_folder": f"results/{corpus_id}/{arm}"},
                {"arm": name, "corpus_id": corpus_id, "rung": "xs", "stage": "score-rca"}
                | {key: score[key] for key in ("bootstrap", "metrics", "random")}
                | {"n_missing": 0, "n_unranked_cases": 0}
                | {"rank_record_sha256": _sha(folder / "rank" / "run" / "results.json")}
                | {"ranking_sha256": _sha(folder / "ranking.json")}
                | {"score_rca_sha256": _sha(folder / "score-rca.json")},
                _meta("score-rca", 32),
            )
        with open(self.root / "imports" / NAME / targeting.FILE, "a") as handle:
            handle.write(
                f'\n[[entries]]\nname = "{name}"\narm = "{arm}"\ngrain = "{grain}"\n'
                'case = [{ folder = ".", is = "target", settings = {} }]\n'
            )
        return name

    def made_again(self, seed, change=None):
        """Make the test read of one corpus a read whose files are held nowhere and that
        was run again: its held files move to the re-run's folder, and the re-runs table
        lists them as the re-run's manifest would. `change` edits the table's read."""
        landed, wrote = self.work(seed, "test-request"), f"out/floors-again-xs-s{seed}/test-request"
        (self.held / wrote).parent.mkdir(parents=True)
        shutil.move(self.held / landed, self.held / wrote)
        read = {
            "results": "results",
            "corpus": f"xs/latent/seed={seed}",
            "landed": landed,
            "wrote": wrote,
            "started": "2026-12-03T10:00:00Z",
            "finished": "2026-12-03T10:00:01Z",
            "files": [
                {"name": file.name, "sha256": _sha(file), "bytes": file.stat().st_size}
                for file in sorted((self.held / wrote).glob("*.json"))
            ],
        }
        if change:
            change(read)
        files = ", ".join(
            f'{{ name = "{f["name"]}", sha256 = "{f["sha256"]}", bytes = {f["bytes"]} }}'
            for f in read["files"]
        )
        table = self.root / "imports" / NAME / reruns.FILE
        if "[[reruns]]" not in table.read_text():
            table.write_text(
                f'[[reruns]]\nname = "floors-again"\nreplica = "{AGAIN}"\ncommand = "floors"\n'
                f'harness_commit = "{"8" * 40}"\nmanifest_sha256 = "{"7" * 64}"\n'
                'why = "the files of the landed reads are held nowhere"\n'
            )
        with open(table, "a") as handle:
            handle.write(
                "\n[[reruns.reads]]\n"
                + "".join(f'{key} = "{value}"\n' for key, value in read.items() if key != "files")
                + f"files = [{files}]\n"
            )
        return wrote

    def rootcause_tables(self):
        """The earlier harness's root-cause tables of the fixture, written from its landed
        score files as the earlier report commands wrote them: a case-level table with a
        pooled row for every landed configuration, of every reading, and a row for each
        service graph; and a per-trace table with a pooled row for every row of the score
        files, whatever computed it. Each row's pooled table is a file of the folder, and
        the folder's run record names every file with its hash. The pooling is the
        stand-in the dry run of the fixture is given (`pooled_again`). A summary holds
        registered hypotheses too, which nothing reads."""
        tree = self.folder / ROOTCAUSE
        more = {"bootstrap_b": 2000, "bootstrap_seed": 0}
        case, graph, trace, arms = {}, {}, {}, set()
        for score in sorted((tree / "results").rglob("score-rca.json")):
            if not (score.parent / "rank" / "run" / "results.json").is_file():
                continue  # a stray score file, which stops the import itself
            seed = int(score.relative_to(tree).parts[3].removeprefix("seed="))
            ranked = json.loads((score.parent / "rank" / "run" / "results.json").read_text())
            scored = json.loads((score.parent / "run" / "results.json").read_text())
            key = (ranked["arm"], ranked.get("reading"), ranked.get("subtract"))
            case.setdefault(key, {})[seed] = (
                json.loads(score.read_text()),
                "aggregation" in scored,
            )
        for score in sorted((tree / "results").rglob("score-service.json")):
            found = json.loads(score.read_text())
            if found["split"] == "test":
                graph.setdefault((found["arm"], found["series"]), {})[found["seed"]] = found
        for score in sorted((tree / "results").rglob("score-trace.json")):
            seed = int(score.relative_to(tree).parts[3].removeprefix("seed="))
            arms.add(json.loads((score.parent / "run" / "results.json").read_text())["arm"])
            for name, row in json.loads(score.read_text())["rows"].items():
                trace.setdefault(name, {})[seed] = row

        def write(folder, command, summary, pooled):
            _write(folder / "summary.json", summary)
            for name, table in pooled.items():
                _write(folder / name, table)
            self._run(
                folder,
                command,
                {**more, "output_folder": f"tables/{folder.name}", "results_dir": "results"}
                | {"arms": sorted(arms), "rungs": ["xs"], "seeds": list(SEEDS)},
                {"stage": command, "hypotheses": {"H1": "registered"}}
                | {"files": {name: _sha(folder / name) for name in ["summary.json", *pooled]}},
                _meta(command, 50),
            )

        rows, graph_rows, pooled = [], [], {}
        for number, ((arm, reading, subtract), by_seed) in enumerate(sorted(case.items(), key=str)):
            call = "pool_run_averaged" if by_seed[0][1] else "pool_rca"
            scores = {"row": [by_seed[seed][0] for seed in sorted(by_seed)]}
            table = pooled_again("0.3.0", "rootcause-case", call, scores, more)["row"]
            row = {"arm": arm, "rung": "xs", "n_empty_rankings": 0, **table}
            row |= {"reading": reading, "subtract": subtract} if reading else {}
            rows.append(row)
            pooled[f"pooled-xs-{number}.json"] = table
        for (arm, series), by_seed in sorted(graph.items()):
            scores = {"row": [by_seed[seed] for seed in sorted(by_seed)]}
            table = pooled_again(
                "0.3.0", "rootcause-servicegraph", "pool_service_graphs", scores, {}
            )
            row = {"arm": arm, "rung": "xs", "series": series, "seeds": sorted(by_seed)}
            beside = {
                "row": [
                    {"n_cases": len(by_seed[seed]["cases"]), "row": by_seed[seed]["floor_topology"]}
                    for seed in sorted(by_seed)
                ]
            }
            beside = pooled_again("0.3.0", "rootcause-servicegraph", "pool_topology", beside, {})
            graph_rows.append(row | table["row"] | {"floor_topology": beside["row"]})
        if rows:
            summary = {
                "rows": rows,
                "graph_rows": graph_rows,
                "hypotheses": {"H1": {"verdict": "x"}},
            }
            write(tree / "tables" / "rca-x", "report", summary, pooled)
        rows, pooled = [], {}
        for number, (name, by_seed) in enumerate(sorted(trace.items())):
            scores = {"row": [by_seed[seed] for seed in sorted(by_seed)]}
            table = pooled_again("0.3.0", "rootcause-trace", "pool_rca_trace", scores, more)["row"]
            counts = {"mean_n_services": 2.5}  # the report summed the counts over the seeds
            for found in scores["row"]:
                for key, value in found["counts"].items():
                    counts[key] = counts.get(key, 0) + value
            row = {"row": name, "rung": "xs", "n_seeds": len(by_seed), **table, "counts": counts}
            rows.append(row)
            pooled[f"pooled-xs-{number}.json"] = table
        if rows:
            summary = {"rows": rows, "hypotheses": {"H2": {"verdict": "x"}}}
            write(tree / "tables" / "rca-trace-x", "report-trace", summary, pooled)

    def reference_again(self, benchmark, scenario, corpus, *call):
        """A scoring call that gives every reference row back as the tag's score files hold
        it, for the corpora of seeds 0 to 3; seed 4's truth is not held."""
        if corpus["seed"] == 4:
            return None
        return self.reference_rows(benchmark, scenario, corpus, *call)

    def reference_rows(self, benchmark, scenario, corpus, scored_object, call, files, arguments):
        """The same scoring call on a host that holds the truth of every corpus. A per-trace
        row is the one at the context length of the ranking the call is given for its
        selection, without the field the earlier harness added to a broadcast row after
        scoring."""
        results = self.folder / ROOTCAUSE / "results" / corpus["rung"] / corpus["variant"]
        results = results / f"seed={corpus['seed']}"
        if call == "score_topology":
            (block,) = {
                json.dumps(json.loads(path.read_text())["floor_topology"], sort_keys=True)
                for path in results.rglob("score-service.json")
            }
            return json.loads(block)
        context = json.loads(Path(files[arguments["selection_of"]]).read_text())["c"]
        asked, rows = {*arguments["rows"], *arguments["broadcast"]}, {}
        for path in sorted(results.rglob("score-trace.json")):
            for name, row in json.loads(path.read_text())["rows"].items():
                if name in asked and row["c"] == context:
                    row = {k: v for k, v in row.items() if k != "source_ranking_sha256"}
                    rows.setdefault(name, row)
        return {"rows": rows}

    def dry_run(self, name, rescore=None, pool=None, score_reference=None):
        staging = self.tmp / f"staging-{name}"
        staging.mkdir()
        # the earlier root-cause tables, from the tag as it stands at the first dry run
        if not (self.folder / ROOTCAUSE / "tables").exists():
            self.rootcause_tables()
        return dryrun.run(
            self.importing(),
            self.tmp / f"out-{name}",
            FolderStore(staging),
            NOW,
            rescore or landed_again,
            pool or pooled_again,
            score_reference or self.reference_again,
        )


def landed_again(document, scored_object, file):
    """A scorer that gives every held file its landed score back: a host that holds the
    truth of every corpus."""
    return json.loads(json.dumps(rootcause.landed_score(document, scored_object)))


def landed_again_but_seed_4(document, scored_object, file):
    """The same scorer on a host that does not hold the truth of the corpus of seed 4."""
    if document["coordinates"]["seed"] == 4:
        return None
    return landed_again(document, scored_object, file)


def pooled_again(benchmark, scenario, call, groups, more):
    """A pooling that stands in for the scoring program's calls: of the form of an earlier
    pooled table (the fields a table row states), and a function of the scores given, in
    their order."""
    pooled = {}
    for name, scores in groups.items():
        of = hashlib.sha256(json.dumps(scores, sort_keys=True).encode()).hexdigest()
        if call == "pool_service_graphs":
            cases = sum(score["n_cases"] for score in scores)
            pooled[name] = {"tau": scores[0]["taus"][0], "n_cases": cases, "mean": {"of": of}}
            continue
        if call == "pool_topology":
            pooled[name] = {"of": of, "n_cases": sum(score["n_cases"] for score in scores)}
            continue
        pooled[name] = {
            "metrics": {"of": of, "n_scores": len(scores)},
            "bootstrap": {"b": more["bootstrap_b"], "seed": more["bootstrap_seed"]},
            "random": scores[0]["random"],
        }
        if call == "pool_run_averaged":
            pooled[name]["aggregation"] = "over a case's runs"
        if call == "pool_rca_trace":
            pooled[name] |= {"mode": scores[0]["mode"]}
    return pooled


@pytest.fixture
def earlier(tmp_path):
    return Earlier(tmp_path)


def _counts(report):
    return {name: found["count"] for name, found in report["checks"].items()}


def test_the_dry_run_writes_every_floor_entry_and_every_count_is_zero(earlier):
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0)
    assert sorted(report["checks"]) == [
        "benchmarking conditions",
        "closure",
        "controls beside methods",
        "cut parity",
        "deprecated fields",
        "digest",
        "held files not scored again",
        "inventory",
        "landing",
        "not walked",
        "one conditions",
        "places",
        "re-runs",
        "re-scoring",
        "reference re-scoring",
        "reference rows",
        "reference rows not computed again",
        "shared reads",
        "shared scores",
        "table parity",
        "table parity of root cause",
        "table parity per sequence",
        "timing",
        "two reads",
    ]
    assert (report["cells"], report["entries"]) == (11, 10)
    assert report["score_files"] == {
        "in the tag": 26,
        "in an entry": 20,
        "listed as not imported": 6,
    }
    assert report["checks"]["cut parity"]["of"] == 10
    assert report["checks"]["table parity"]["of"] == 2 * 9  # the scorer's numbers of two cells
    # the host holds every corpus's truth: both files of each of the ten entries are scored
    assert report["checks"]["re-scoring"]["of"] == 20
    assert report["checks"][dryrun.HELD_NOT_SCORED] == {"count": 0, "of": 20, "examples": []}
    assert report["reported"][dryrun.NOT_SCORED_AGAIN] == {"files": 0, "by_rung": {}}
    assert report["reported"][dryrun.VALIDATION_DIFFERS] == {
        "entries": 0,
        "of": 10,
        "by_setting": {},
    }
    assert report["reported"][dryrun.SAVED_PREDICTIONS] == {
        "files": 20,
        inventory.BY_THE_PREDECESSOR: 0,
        inventory.AT_IMPORT: 20,
        reruns.FROM_A_RERUN: 0,
        "not held": 0,
        "by_rung": {"xs": report["reported"][dryrun.SAVED_PREDICTIONS]["by_rung"]["xs"]},
    }
    by_rung = report["reported"][dryrun.SAVED_PREDICTIONS]["by_rung"]["xs"]
    assert by_rung["files"] == 20 and 0 < by_rung["bytes_compressed"] < by_rung["bytes"]
    # every check is built and every count is zero: the dry run passes
    assert report["not_run_yet"] == [] and report["passes"] is True
    assert json.loads((earlier.tmp / "out-a" / inventory.TO_FETCH).read_text())["to_fetch"] == []
    out = earlier.tmp / "out-a"
    listed = json.loads((out / dryrun.NOT_IMPORTED).read_text())["not_imported"]
    assert [(item["reason"], item["count"]) for item in listed] == [
        (dryrun.FIRST_RULE_NOT_IMPORTED, 5),
        ("family not imported yet: unwritten", 1),
    ]
    assert len(list((out / "record").rglob("v0-*.json"))) == 10
    # one conditions digest for the five seeds of a roster entry
    assert len(list((out / "record").rglob("conditions.json"))) == 2
    # and one first declaration of benchmarking conditions per roster entry and block
    assert report["checks"]["benchmarking conditions"]["of"] == 2
    assert report["benchmarking_conditions_declared"] == 2
    for arm in ARMS:
        block = declared.Block(
            "structure-population", "0.3.0", "xs", "latent", "request", f"{arm}/none/frozen"
        )
        _, declaration = declared.current(out, block)
        assert declaration["conditions"] == {
            "settings": SETTINGS,
            "grain": "request",
            "data": "whole",
        }
        assert declaration["replaces"] is None
        assert declaration["source"] == {
            "import": {"name": NAME, "repository": "https://example.org/earlier-harness"}
            | {"commit": COMMIT}
        }


def test_a_held_file_of_rung_xs_that_is_not_scored_again_is_counted(earlier):
    """A dry run does not pass while a held prediction file of rung xs or s is not scored
    again (owner's ruling, 2026-12-23). `re-scoring` counts among the files it scored, so
    a host that does not hold a corpus's truth would otherwise compare nothing of it."""
    assert dryrun.SCORED_AGAIN == ("xs", "s")
    report = earlier.dry_run("a", rescore=landed_again_but_seed_4)
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | {dryrun.HELD_NOT_SCORED: 4}
    assert report["checks"]["re-scoring"] == {"count": 0, "of": 16, "examples": []}
    # both files of each of the two entries of seed 4, named as `re-scoring` names a file
    found = report["checks"][dryrun.HELD_NOT_SCORED]
    assert found["of"] == 20 and len(found["examples"]) == 4
    assert all("/seed=4/" in example for example in found["examples"])
    assert {example.rsplit(": ", 1)[1] for example in found["examples"]} == {
        structure.RANKING,
        structure.TYPE_LEVEL,
    }
    # the line that reports every rung's unscored files says the same of them
    assert report["reported"][dryrun.NOT_SCORED_AGAIN] == {"files": 4, "by_rung": {"xs": 4}}
    assert report["passes"] is False


def test_a_held_file_of_a_trusted_rung_not_scored_again_is_reported_only(earlier, monkeypatch):
    """A held file of rung m, l or xl that is not scored again is reported, by rung, and
    does not keep the dry run from passing. The fixture's corpora are all of rung xs, so
    other rungs are named here as the ones to score again, and the files of seed 4, whose
    truth is not held, are files of a trusted rung."""
    monkeypatch.setattr(dryrun, "SCORED_AGAIN", ("s", "m"))
    report = earlier.dry_run("a", rescore=landed_again_but_seed_4)
    assert report["checks"][dryrun.HELD_NOT_SCORED] == {"count": 0, "of": 0, "examples": []}
    assert report["reported"][dryrun.NOT_SCORED_AGAIN] == {"files": 4, "by_rung": {"xs": 4}}
    assert _counts(report) == dict.fromkeys(report["checks"], 0) and report["passes"] is True


def test_the_count_of_unscored_held_files_is_of_rungs_xs_and_s_alone(earlier):
    written, _ = dryrun._build(earlier.importing())
    by_seed = {0: "xs", 1: "xs", 2: "s", 3: "m", 4: "xl"}
    for document, _ in written:
        document["coordinates"]["rung"] = by_seed[document["coordinates"]["seed"]]
    names = [
        f"{facts['cell']}: {scored_object}"
        for document, facts in written
        for scored_object in sorted(facts["held"])
    ]
    assert len(names) == 20 and all(file for _, facts in written for file in facts["held"].values())
    # nothing scored: the twelve files of the six entries of seeds 0, 1 and 2 are counted
    not_scored, files = dryrun.held_files_not_scored(written, [])
    assert files == 12 and len(not_scored) == 12
    assert not any("/seed=3/" in name or "/seed=4/" in name for name in not_scored)
    # everything scored but one file of rung s and one of rung xl: the first is counted
    of_s = next(name for name in names if "/seed=2/" in name)
    of_xl = next(name for name in names if "/seed=4/" in name)
    scored = [name for name in names if name not in (of_s, of_xl)]
    assert dryrun.held_files_not_scored(written, scored) == ([of_s], 12)
    assert dryrun.files_not_scored_again(written, scored) == {"s": 1, "xl": 1}
    # a file that is not held is in neither
    written[0][1]["held"] = dict.fromkeys(written[0][1]["held"])
    assert dryrun.held_files_not_scored(written, [])[1] == 10


def test_an_entry_holds_what_the_classification_names_and_reads_back(earlier):
    importing = earlier.importing()
    document, facts = entries.entry(importing, earlier.cell(0, "floor/topology"))
    assert document["conditions"] == {"settings": SETTINGS, "grain": "request", "data": "whole"}
    assert document["conditions_digest"] == conditions.digest(document["conditions"])
    assert document["coordinates"] == {
        "scenario": "structure-population",
        "entry": "floor/topology/none/frozen",
        "benchmark": "0.3.0",
        "rung": "xs",
        "variant": "latent",
        "seed": 0,
        "split": "test",
    }
    freeze = document["freeze"]
    assert freeze["cut"] == {"rule": entries.CUT_RULE, "value": 0.07} and freeze["chosen"] == {}
    assert (freeze["time"], document["test_read_started"]) == (
        "2026-10-10T02:03:30Z",
        "2026-10-10T02:10:00Z",
    )
    assert [(step["step"], step["place"]) for step in document["steps"]] == [
        ("validation-pull", manifest.NO_REPLICA_NAMED),
        ("validation-read", "replica:bench-26-10-10-floors"),
        ("validation-scoring", manifest.NO_REPLICA_NAMED),
        ("freeze", manifest.NO_REPLICA_NAMED),
        ("test-read", "replica:bench-26-10-10-floors"),
        ("score", manifest.NO_REPLICA_NAMED),
    ]
    assert document["steps"][3]["hashes"] == {"val_tables[0]": "a" * 64}
    assert document["versions"]["dataset_revision"] == "v0.3.0"
    assert document["budget"]["actual"] == {"amount": 180.0, "unit": "seconds"}
    assert set(document["predictions"]) == {structure.TYPE_LEVEL, structure.RANKING}
    assert document["predictions"][structure.RANKING]["hashed"] == "at import"
    assert document["scores"][structure.TYPE_LEVEL]["output"] == _score(0, "floor/topology")
    # every tracked file it was built from is named, and nothing of a build path came along
    paths = [record["path"] for record in document["imported_from"]["records"]]
    assert len(paths) == 22 and all(path.startswith(STRUCTURE) for path in paths)
    assert "environment_export" not in json.dumps(document)
    assert document["unscored"]["annotate"]["coverage"] == {"reachable_recall_ceiling": 0.5}
    # the two reads were given the same settings, so the freeze records no other value
    assert freeze["validation_settings"] == {} and facts["not_ruled_to_differ"] == []
    assert "validation_read" not in document["unscored"]
    # a run off the cloud, by the earlier harness's word for it
    local, _ = entries.entry(importing, earlier.cell(1, "floor/bigram"))
    assert local["steps"][4]["place"] == manifest.OFF_CLOUD
    # the reader of its format takes it once its prediction files carry their receipts
    for item in document["predictions"].values():
        item["receipt"] = {"checked": NOW}
    read = formats.reader(document, "the entry").read(document, "the entry")
    assert read.format == 0 and read.stamp == "v0"


def test_an_argument_the_table_does_not_name_stops_the_import(earlier):
    record = earlier.corpus(2) / "test-read" / "floors-request" / "run" / "arguments.json"
    _edit(record, lambda d: d["arguments"].update(brand_new_argument=1))
    with pytest.raises(ImportRefused, match="'brand_new_argument' .* is not classified"):
        earlier.dry_run("a")


def test_a_kept_value_that_reads_as_a_path_stops_the_import(earlier):
    record = earlier.corpus(2) / "test-read" / "floors-request" / "run" / "arguments.json"
    _edit(record, lambda d: d["arguments"].update(ordering="views/end"))
    with pytest.raises(ImportRefused, match="'ordering' .* reads as a path"):
        earlier.dry_run("a")


def test_a_field_of_the_score_record_the_import_does_not_know_stops_it(earlier):
    _edit(earlier.cell(2, "floor/bigram") / "annotate.json", lambda d: d.update(new_field=1))
    with pytest.raises(ImportRefused, match=r"\['new_field'\], which the import does not know"):
        earlier.dry_run("a")


def test_two_reads_given_different_settings_are_counted(earlier):
    record = earlier.corpus(3) / "floors-val-sweep" / "floors-val-request" / "run"
    _edit(record / "arguments.json", lambda d: d["arguments"].update(num_sequences=5000))
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert counts.pop("two reads") == 2 and set(counts.values()) == {0}
    assert "num_sequences" in report["checks"]["two reads"]["examples"][0]
    # the entry holds the test read's value as its condition and the other one in its freeze
    document, facts = entries.entry(earlier.importing(), earlier.cell(3, "floor/bigram"))
    assert document["conditions"]["settings"]["num_sequences"] == 0
    assert document["freeze"]["validation_settings"] == {"num_sequences": 5000}
    assert facts["not_ruled_to_differ"] == ["num_sequences"]


def test_a_setting_ruled_to_differ_on_validation_is_reported_and_not_counted(earlier):
    record = earlier.corpus(3) / "floors-val-sweep" / "floors-val-request" / "run"
    _edit(record / "arguments.json", lambda d: d["arguments"].update(num_sequences=5000))
    table = earlier.root / "imports" / NAME / "classification.toml"
    table.write_text(table.read_text().replace("differs = []", 'differs = ["num_sequences"]'))
    report = earlier.dry_run("a")
    assert set(_counts(report).values()) == {0}
    assert report["reported"][dryrun.VALIDATION_DIFFERS] == {
        "entries": 2,
        "of": 10,
        "by_setting": {"num_sequences": 2},
    }
    # the ruling covers that one setting and no other
    _edit(record / "arguments.json", lambda d: d["arguments"].update(max_len=32))
    counts = _counts(earlier.dry_run("b"))
    assert counts.pop("two reads") == 2 and set(counts.values()) == {0}


def test_a_file_a_manifest_names_carries_the_earlier_hash_and_names_the_manifest(earlier):
    held = earlier.manifest(2, "floor/bigram")
    document, _ = entries.entry(earlier.importing(), earlier.cell(2, "floor/bigram"))
    for scored_object, file in held.items():
        content_hash, size = canon.file_hash(file)
        assert document["predictions"][scored_object] == {
            "hash": content_hash,
            "bytes": size,
            "hashed": inventory.BY_THE_PREDECESSOR,
        }
    paths = [record["path"] for record in document["imported_from"]["records"]]
    assert any(path.endswith("test-read/floors-artifacts.json") for path in paths)
    # the other arm of the corpus is in no manifest and is hashed at the import
    other, _ = entries.entry(earlier.importing(), earlier.cell(2, "floor/topology"))
    assert {item["hashed"] for item in other["predictions"].values()} == {inventory.AT_IMPORT}
    report = earlier.dry_run("a")
    assert set(_counts(report).values()) == {0} and report["passes"] is True
    saved = report["reported"][dryrun.SAVED_PREDICTIONS]
    assert (saved[inventory.BY_THE_PREDECESSOR], saved[inventory.AT_IMPORT]) == (2, 18)


def test_a_held_file_that_is_not_what_its_manifest_names_is_counted(earlier):
    def other_content(document):
        key = next(key for key in document["files"] if "/ranking-" in key)
        document["files"][key]["sha256"] = "0" * 64

    earlier.manifest(2, "floor/bigram", other_content)
    report = earlier.dry_run("a")
    counts = _counts(report)
    # the entry does not land either: the staged file is not the one it names, and its two
    # score files are then in no entry
    assert (counts.pop("inventory"), counts.pop("landing"), counts.pop("closure")) == (1, 1, 2)
    assert set(counts.values()) == {0} and report["passes"] is False
    assert "is not the content its manifest names" in report["checks"]["inventory"]["examples"][0]


def test_a_file_a_manifest_names_and_nobody_holds_is_listed_to_fetch(earlier):
    held = earlier.manifest(2, "floor/bigram")
    kept = earlier.tmp / "kept-elsewhere"
    kept.mkdir()
    for file in held.values():
        file.rename(kept / file.name)
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert (counts.pop("inventory"), counts.pop("landing"), counts.pop("closure")) == (2, 1, 2)
    assert set(counts.values()) == {0}
    assert report["checks"]["cut parity"]["of"] == 9  # nothing of that entry to compare
    listed = json.loads((earlier.tmp / "out-a" / inventory.TO_FETCH).read_text())["to_fetch"]
    document, _ = entries.entry(earlier.importing(), earlier.cell(2, "floor/bigram"))
    place = next(step["place"] for step in document["steps"] if step["step"] == "test-read")
    assert [(item["file"], item["place"]) for item in listed] == [
        (f"out/floors-xs-s2/test-request/{name}", place)
        for name in sorted(file.name for file in held.values())
    ]
    assert all(canon.is_hash(item["hash"]) and item["bytes"] > 0 for item in listed)
    # once the files are in the staging store, under the hash the manifest states, the
    # entry lands and its saved ranking is cut and compared like any held one
    staging = earlier.tmp / "staging-b"
    staging.mkdir()
    for file in kept.iterdir():
        FolderStore(staging).put(file)
    report = dryrun.run(
        earlier.importing(),
        earlier.tmp / "out-b",
        FolderStore(staging),
        NOW,
        landed_again,
        pooled_again,
        earlier.reference_again,
    )
    assert set(_counts(report).values()) == {0} and report["passes"] is True
    assert report["checks"]["cut parity"]["of"] == 10


def test_two_manifests_that_state_different_content_for_a_file_stop_its_cell(earlier):
    earlier.manifest(2, "floor/bigram")
    earlier.manifest(
        2,
        "floor/bigram",
        lambda d: [item.update(sha256="1" * 64) for item in d["files"].values()],
        name="artifacts.json",
    )
    report = earlier.dry_run("a")
    assert _counts(report)["not walked"] == 1
    assert (
        "manifests of the corpus state different content"
        in (report["checks"]["not walked"]["examples"][0])
    )


def test_a_setting_only_one_read_was_given_is_a_difference():
    assert entries.differing({"max_len": 64}, {"max_len": 64.0}) == {"max_len": 64}
    assert entries.differing({"max_len": 64, "a": 1}, {"max_len": 64, "b": 2}) == {
        "a": 1,
        "b": entries.NOT_GIVEN,
    }


def test_seeds_under_two_conditions_are_counted(earlier):
    for step in ("floors-val-sweep/floors-val-request", "test-read/floors-request"):
        record = earlier.corpus(3) / step / "run" / "arguments.json"
        _edit(record, lambda d: d["arguments"].update(num_sequences=5000))
    report = earlier.dry_run("a")
    counts = _counts(report)
    # and a block whose seeds disagree has no benchmarking conditions to declare
    assert (counts.pop("one conditions"), counts.pop("benchmarking conditions")) == (2, 2)
    assert set(counts.values()) == {0} and report["benchmarking_conditions_declared"] == 0
    assert "are at 2 conditions" in report["checks"]["benchmarking conditions"]["examples"][0]


def test_a_freeze_that_is_not_earlier_than_its_test_read_is_counted_and_does_not_land(earlier):
    _edit(earlier.freeze(4), lambda d: d.update(frozen_at="2026-10-10T02:10:00Z"))
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert (counts["timing"], counts["landing"], report["entries"]) == (2, 2, 8)
    assert "is not earlier than the start of the test" in report["checks"]["landing"]["examples"][0]
    # its score files are then in no entry and in no list: the import is not closed
    assert counts["closure"] == 4


def test_a_saved_prediction_that_is_not_the_cut_of_its_ranking_is_counted(earlier):
    file = earlier.held / earlier.work(1, "test-request")
    _edit(file / "prediction-request-floor-bigram-none-frozen.json", lambda d: d["directed"].pop())
    counts = _counts(earlier.dry_run("a"))
    assert counts.pop("cut parity") == 1 and set(counts.values()) == {0}


def test_a_prediction_file_that_is_not_held_is_said_so_and_not_compared(earlier):
    file = earlier.held / earlier.work(1, "test-request")
    (file / "ranking-request-floor-bigram-none.json").unlink()
    report = earlier.dry_run("a")
    assert set(_counts(report).values()) == {0}
    assert report["checks"]["cut parity"]["of"] == 9
    document, _ = entries.entry(earlier.importing(), earlier.cell(1, "floor/bigram"))
    assert document["predictions"][structure.RANKING] == {
        "held": False,
        "reason": "not among the files held at the import",
    }


@pytest.mark.parametrize("field", ["mean", "p90", "values"])
def test_a_table_number_the_entries_do_not_give_back_is_counted(earlier, field):
    def change(table):
        stated = table["cells"]["floor/bigram/none/frozen/request"]["metrics"]["directed.f1"]
        stated[field] = [0.0] * 5 if field == "values" else stated[field] + 1e-12

    _edit(earlier.table(), change)
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert counts.pop("table parity") == 1 and set(counts.values()) == {0}
    assert report["checks"]["table parity"]["examples"] == [
        "xs-latent: floor/bigram/none/frozen/request: directed.f1"
    ]


def test_a_count_the_table_holds_as_a_float_is_the_scorers_integer(earlier):
    """`directed.shd` is an integer in a score file and a float in the earlier table."""
    table = json.loads(earlier.table().read_text())
    stated = table["cells"]["floor/bigram/none/frozen/request"]["metrics"]["directed.shd"]
    assert stated["values"] == [100.0, 101.0, 102.0, 103.0, 104.0]
    assert _counts(earlier.dry_run("a"))["table parity"] == 0


def test_a_held_prediction_that_does_not_re_score_to_its_landed_score_is_counted(earlier):
    def one_differs(document, scored_object, file):
        output = landed_again(document, scored_object, file)
        where = document["coordinates"]
        if (where["seed"], where["entry"], scored_object) == (
            2,
            "floor/bigram/none/frozen",
            structure.TYPE_LEVEL,
        ):
            output["directed"]["f1"] += 1e-15
        return output

    report = earlier.dry_run("a", one_differs)
    counts = _counts(report)
    assert counts.pop("re-scoring") == 1 and set(counts.values()) == {0}
    assert report["checks"]["re-scoring"]["examples"][0].endswith(
        "seed=2/floor/bigram/none/frozen/request: type-level"
    )

    # an integer the scorer wrote as a float is a different output: scores are compared as written
    def as_float(document, scored_object, file):
        text = json.dumps(landed_again(document, scored_object, file))
        return json.loads(text.replace('"shd": 100}', '"shd": 100.0}'))

    # seed 0's directed distance, for both floors
    assert _counts(earlier.dry_run("b", as_float))["re-scoring"] == 2


def test_a_score_file_nothing_accounts_for_is_counted(earlier):
    _write(earlier.corpus(0) / "stray" / "score.json", {})
    counts = _counts(earlier.dry_run("a"))
    assert counts.pop("closure") == 1 and set(counts.values()) == {0}


def test_a_cell_whose_test_read_cannot_be_found_is_counted_and_listed(earlier):
    record = earlier.corpus(2) / "test-read" / "floors-request" / "run" / "arguments.json"
    _edit(record, lambda d: d["arguments"].update(output_folder="out/elsewhere"))
    # the score step names a folder no run wrote to, and the read still names its two cells:
    # it is found by them, and its files are looked for where it says it wrote them
    report = earlier.dry_run("a")
    assert set(_counts(report).values()) == {0} and report["entries"] == 10
    assert report["checks"]["cut parity"]["of"] == 8
    document, facts = entries.entry(earlier.importing(), earlier.cell(2, "floor/bigram"))
    assert {item["held"] for item in document["predictions"].values()} == {False}
    assert facts["wrote"][structure.RANKING].startswith("out/elsewhere/ranking-request-")
    # a read that names neither the folder nor the cells is no test read of theirs
    _edit(record, lambda d: d["arguments"].update(cells=[]))
    report = earlier.dry_run("b")
    counts = _counts(report)
    assert counts.pop("not walked") == 2 and report["entries"] == 8
    assert (
        "names a folder no run of the corpus wrote to, and 0 reads of the corpus on the test "
        "split name the cell"
    ) in report["checks"]["not walked"]["examples"][0]
    # table parity then finds a table row whose seeds the entries do not cover
    assert counts.pop("table parity") == 2 and set(counts.values()) == {0}


@pytest.mark.parametrize(
    ("value", "kind"),
    [("/opt/models/a", "a local path"), ("cuda:0", "a device"), ("ip-10-0-0-7", "a host name")],
)
def test_an_entry_that_holds_a_path_a_device_or_a_host_name_is_counted(earlier, value, kind):
    _edit(earlier.cell(0, "floor/bigram") / "annotate.json", lambda d: d.update(probe=value))
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert counts.pop("places") == 1 and set(counts.values()) == {0}
    assert kind in report["checks"]["places"]["examples"][0]


def test_a_validation_read_at_another_grain_than_the_test_read_is_not_imported(earlier):
    """An entry's grain is the grain of its test read (owner's ruling, 2026-12-04), and the
    cut it was read under was chosen at that grain."""
    record = earlier.corpus(1) / "floors-val-sweep" / "floors-val-request" / "run"
    _edit(record / "arguments.json", lambda d: d["arguments"].update(grain="session"))
    report = earlier.dry_run("a")
    assert _counts(report)["not walked"] == 2 and report["entries"] == 8
    assert "the validation read's grain" in report["checks"]["not walked"]["examples"][0]
    # a read that covers both grains covers the entry's
    _edit(record / "arguments.json", lambda d: d["arguments"].update(grain=["session", "request"]))
    assert set(_counts(earlier.dry_run("b")).values()) == {0}


def test_a_cut_the_records_disagree_on_is_not_imported(earlier):
    _edit(
        earlier.freeze(0), lambda d: d["cells"]["floor/bigram/none/frozen/request"].update(tau=0.5)
    )
    report = earlier.dry_run("a")
    assert _counts(report)["not walked"] == 1
    assert "the cut in the freeze" in report["checks"]["not walked"]["examples"][0]


def test_the_dry_run_writes_to_a_new_folder_and_the_same_bytes_twice(earlier):
    earlier.dry_run("a")
    earlier.dry_run("b")
    first = {
        p.relative_to(earlier.tmp / "out-a"): p.read_bytes()
        for p in (earlier.tmp / "out-a").rglob("*")
        if p.is_file()
    }
    second = {
        p.relative_to(earlier.tmp / "out-b"): p.read_bytes()
        for p in (earlier.tmp / "out-b").rglob("*")
        if p.is_file()
    }
    assert first == second and len(first) == 17
    with pytest.raises(ImportRefused, match="already exists"):
        dryrun.run(
            earlier.importing(),
            earlier.tmp / "out-a",
            FolderStore(earlier.tmp),
            NOW,
            landed_again,
            pooled_again,
            earlier.reference_again,
        )


def test_the_command_prints_one_count_per_check(earlier, monkeypatch, capsys):
    staging = earlier.tmp / "staging"
    staging.mkdir()
    common = ["--root", str(earlier.root), "--name", NAME, "--tree", str(earlier.folder)]
    common += ["--held", str(earlier.held), "--staging", str(staging)]
    common += ["--truth", str(earlier.tmp / "no-truth-here")]
    out = str(earlier.tmp / "out")
    assert cli.main(["import", "dry-run", *common, "--out", out, "--now", "yesterday"]) == 1
    assert "is not a UTC time" in capsys.readouterr().err
    # no corpus's truth is held there, and the corpora are of rung xs: nothing is scored
    # again, every held file is counted, and the exit status is 1
    assert cli.main(["import", "dry-run", *common, "--out", out, "--now", NOW]) == 1
    printed = capsys.readouterr().out
    assert (
        "11 landed cells, 0 per-sequence scores under the scenario's truth rule and 0 landed "
        "root-cause configurations; 10 entries written"
    ) in printed
    assert "     0  closure (of 26)" in printed and "not run yet: " not in printed
    assert "     0  inventory (of 20)" in printed
    assert "     0  re-scoring (of 0)" in printed
    assert f"    20  {dryrun.HELD_NOT_SCORED} (of 20)" in printed
    assert f"reported, not a check: {dryrun.VALIDATION_DIFFERS}: " in printed
    assert f"reported, not a check: {dryrun.SAVED_PREDICTIONS}: " in printed
    report = json.loads((Path(out) / dryrun.REPORT).read_text())
    assert report["entries"] == 10 and report["passes"] is False
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | {dryrun.HELD_NOT_SCORED: 20}
    # on a host that scores every held file again every count is zero, and the status is 0
    monkeypatch.setattr(importing_command, "_rescorer", lambda args: landed_again)
    again = str(earlier.tmp / "out-again")
    assert cli.main(["import", "dry-run", *common, "--out", again, "--now", NOW]) == 0
    printed = capsys.readouterr().out
    assert "     0  re-scoring (of 20)" in printed
    assert f"     0  {dryrun.HELD_NOT_SCORED} (of 20)" in printed


def test_the_staging_store_may_be_an_object_store_location(earlier, monkeypatch, capsys):
    """The location reaches the object-store backend as it was given: a path type would fold
    its two slashes into one."""
    kept = earlier.tmp / "objects"
    kept.mkdir()
    opened = []

    def area(prefix, scratch):
        opened.append((prefix, scratch))
        return FolderStore(kept)

    monkeypatch.setattr(objectstore, "ObjectArea", area)
    monkeypatch.setattr(importing_command, "_rescorer", lambda args: landed_again)
    location = objectstore.SCHEME + "a-bucket/staging"
    out = earlier.tmp / "out"
    arguments = ["--root", str(earlier.root), "--name", NAME, "--tree", str(earlier.folder)]
    arguments += ["--held", str(earlier.held), "--staging", location]
    arguments += ["--truth", str(earlier.tmp / "no-truth-here"), "--out", str(out), "--now", NOW]
    assert cli.main(["import", "dry-run", *arguments]) == 0
    assert opened == [(location, out / "staged")]
    # kept by content hash, so files of equal content are one object
    assert 0 < len([path for path in kept.rglob("*") if path.is_file()]) <= 20
    assert "     0  inventory (of 20)" in capsys.readouterr().out


def test_a_study_familys_floors_are_entries_at_their_own_conditions(earlier):
    earlier.study("results-start", ordering="start")
    report = earlier.dry_run("a")
    assert set(_counts(report).values()) == {0} and report["passes"] is True
    assert (report["cells"], report["entries"]) == (22, 20)
    # a cell of the main results and its study twin are two groups of five seeds
    assert report["checks"]["one conditions"]["of"] == 4
    assert report["checks"]["table parity"]["of"] == 2 * 2 * 9
    # the study's entries set no benchmarking conditions
    assert report["checks"]["benchmarking conditions"]["of"] == 2
    assert report["benchmarking_conditions_declared"] == 2
    importing = earlier.importing()
    tree = earlier.folder / STRUCTURE
    cell = "xs/latent/seed=0/floor/bigram/none/frozen/request"
    main, main_facts = entries.entry(importing, tree / "results" / cell)
    study, study_facts = entries.entry(importing, tree / "results-start" / cell)
    assert (main_facts["main_results"], study_facts["main_results"]) == (True, False)
    # the same coordinates, other conditions: both are current and neither supersedes
    assert main["coordinates"] == study["coordinates"]
    assert study["conditions"]["settings"] == SETTINGS | {"ordering": "start"}
    assert main["conditions_digest"] != study["conditions_digest"]
    folders = {
        path.parent.name
        for path in (earlier.tmp / "out-a" / "record").rglob("conditions.json")
        if "_declared" not in path.parts
    }
    assert folders == {main["conditions_digest"], study["conditions_digest"]}
    block = declared.Block(
        "structure-population", "0.3.0", "xs", "latent", "request", "floor/bigram/none/frozen"
    )
    _, declaration = declared.current(earlier.tmp / "out-a", block)
    assert declaration["conditions_digest"] == main["conditions_digest"]


def test_a_study_family_with_no_table_of_its_own_is_counted(earlier):
    earlier.study("results-start", ordering="start")
    (earlier.folder / STRUCTURE / "tables" / "xs-latent-start" / "xs-latent.json").unlink()
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert counts.pop("table parity") == 2 and set(counts.values()) == {0}
    assert (
        "the tag holds no table xs-latent-start"
        in (report["checks"]["table parity"]["examples"][0])
    )


def _method_entry(earlier, seed=1):
    return entries.entry(earlier.importing(), earlier.cell(seed, METHOD_ARM))


def test_an_external_methods_entries_are_written_and_every_count_is_zero(earlier):
    earlier.external()
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0) and report["passes"] is True
    assert (report["cells"], report["entries"]) == (16, 15)
    assert report["benchmarking_conditions_declared"] == 3
    assert report["checks"]["cut parity"]["of"] == 15
    # the floors' two rows in both tables of the main results, the method's row in one
    assert report["checks"]["table parity"]["of"] == (2 + 2 + 1) * 9
    document, facts = _method_entry(earlier)
    assert facts["family"] == "external"
    assert document["coordinates"]["entry"] == "lmt/topology/none/frozen"
    # the method's arguments are one list, as given, and a setting; the searched value is not
    assert document["conditions"]["settings"] == SETTINGS | {"method_args": METHOD_ARGS}
    assert document["freeze"]["chosen"] == {"settings": [SEARCHED]}
    assert document["freeze"]["cut"]["value"] == METHOD_CUT
    # landed through the record's own door, which reads each with the format-0 reader
    landed = sorted((earlier.tmp / "out-a" / "record").rglob("lmt__topology__*/*/seed=*/test/*"))
    assert len(landed) == 5
    assert formats.read(json.loads(landed[1].read_text()), "the entry").format == 0


def test_an_external_entry_says_what_its_searched_number_means_and_holds_no_device(earlier):
    earlier.external()
    document, _ = _method_entry(earlier)
    test_read = document["unscored"]["test_read"]
    assert test_read["setting_name"] == "prior_weight_milli"
    assert (test_read["method_commit"], test_read["mask_mode"]) == ("6" * 40, "count")
    assert test_read["hard_output"] is False
    # the fit's own filled list is carried; the device the fit resolved to is not
    fit = test_read["facts"]["fits"][str(SEARCHED)]
    assert fit == {
        "epochs": 200,
        "setting": SEARCHED,
        "method_args": {"epochs": 200, "device": "auto", "seed": 0, "fit": "torch"},
    }
    assert test_read["facts"]["n_events"] == 9
    assert dryrun.place_fault(document) is None
    # the fixture's record does hold one: carried as it is, the entry would be refused
    recorded = json.loads(
        (
            earlier.corpus(1) / "test-read" / f"{METHOD}-topology-request" / "run" / "results.json"
        ).read_text()
    )
    assert dryrun.place_fault(recorded["facts"]) == "a device ('cuda')"
    # the method's own hash of its code is on both reads, under the earlier name
    hashes = {step["step"]: step["hashes"] for step in document["steps"]}
    assert hashes["validation-read"] == hashes["test-read"] == {"method_sha256": METHOD_SHA}


def test_a_freeze_is_linked_to_its_validation_scoring_by_the_hash_of_the_table(earlier):
    """The freeze ran over a copy of the table, in a folder no run of the corpus wrote to.
    The freeze file states the table's hash, and the one validation scoring whose held table
    has those bytes is the step."""
    earlier.external()
    document, _ = _method_entry(earlier)
    table_sha = hashlib.sha256(earlier.val_table(1).read_bytes()).hexdigest()
    hashes = {step["step"]: step["hashes"] for step in document["steps"]}
    assert hashes["validation-scoring"] == {"val_table": table_sha}
    assert hashes["freeze"] == {"val_tables[0]": table_sha}
    assert [step["command"] for step in document["steps"]] == [
        "pull",
        METHOD,
        "scoresweep",
        "freeze",
        METHOD,
        "annotate",
    ]
    # a floor's freeze names the folder its scoring wrote to: linked by it, and no hash added
    floor, _ = entries.entry(earlier.importing(), earlier.cell(1, ARMS[0]))
    assert {s["step"]: s["hashes"] for s in floor["steps"]}["validation-scoring"] == {}


@pytest.mark.parametrize(
    ("change", "held"),
    [
        (lambda earlier: earlier.val_table(1).unlink(), 0),  # the table is not held
        (lambda earlier: earlier.val_table(1).write_text("{}"), 0),  # other bytes
        (
            lambda earlier: shutil.copy(
                earlier.val_table(1), earlier.held / earlier.work(1, "scoresweep-request")
            ),
            0,
        ),  # a copy beside a scoring that names no table: still not a link
    ],
)
def test_a_freeze_whose_table_no_held_file_matches_is_not_walked(earlier, change, held):
    earlier.external()
    (earlier.held / earlier.work(1, "scoresweep-request")).mkdir(parents=True, exist_ok=True)
    change(earlier)
    if earlier.val_table(1).is_file() and earlier.val_table(1).read_text() != "{}":
        document, _ = _method_entry(earlier)  # the stray copy changes nothing
        assert document["steps"][2]["step"] == "validation-scoring"
        return
    with pytest.raises(entries.NotImported) as reason:
        _method_entry(earlier)
    assert (
        f"in a folder no run of the corpus wrote to, and {held} validation scorings of the "
        "corpus hold a table with the hash the freeze states"
    ) in str(reason.value)
    report = earlier.dry_run("a")
    assert report["checks"]["not walked"]["count"] == 1 and report["entries"] == 14


def test_two_validation_scorings_that_hold_the_freezes_table_are_not_a_link(earlier):
    earlier.external()
    again = earlier.corpus(1) / f"{METHOD}-val-sweep" / "scoresweep-again"
    shutil.copytree(earlier.corpus(1) / f"{METHOD}-val-sweep" / "scoresweep-request", again)
    _edit(
        again / "run" / "arguments.json",
        lambda d: d["arguments"].update(output_folder=earlier.method_work(1, "scoresweep-again")),
    )
    copy = earlier.held / earlier.method_work(1, "scoresweep-again") / "val-table.json"
    copy.parent.mkdir(parents=True)
    shutil.copy(earlier.val_table(1), copy)
    with pytest.raises(entries.NotImported, match="and 2 validation scorings of the corpus"):
        _method_entry(earlier)


def _test_read(earlier, seed=1):
    return earlier.corpus(seed) / "test-read" / f"{METHOD}-topology-request" / "run"


def test_the_searched_value_is_one_value_the_freeze_states_and_validation_searched(earlier):
    earlier.external()
    cell = f"{METHOD_ARM}/none/frozen/request"
    # the test read carries two values
    _edit(_test_read(earlier) / "arguments.json", lambda d: d["arguments"]["settings"].append(1))
    with pytest.raises(entries.NotImported, match="does not carry one searched value"):
        _method_entry(earlier)
    # the freeze states another value than the test read was given
    _edit(_test_read(earlier) / "arguments.json", lambda d: d["arguments"].update(settings=[1000]))
    with pytest.raises(entries.NotImported, match="the searched value in the freeze: 10000"):
        _method_entry(earlier)
    # freeze, score record and test read agree on a value the validation read never searched
    _edit(_test_read(earlier) / "arguments.json", lambda d: d["arguments"].update(settings=[7]))
    _edit(earlier.method_freeze(1), lambda d: d["cells"][cell].update(N=7))
    _edit(earlier.cell(1, METHOD_ARM) / "annotate.json", lambda d: d["frozen"].update(N=7))
    with pytest.raises(entries.NotImported, match="7 is not one its validation read searched"):
        _method_entry(earlier)
    # a floor searched nothing
    floors = earlier.corpus(2) / "test-read" / "floors-request" / "run" / "arguments.json"
    _edit(floors, lambda d: d["arguments"].update(settings=[1]))
    with pytest.raises(entries.NotImported, match="a floor's test read carries chosen settings"):
        entries.entry(earlier.importing(), earlier.cell(2, ARMS[0]))


def test_an_entry_is_compared_with_every_table_that_holds_its_row(earlier):
    """The earlier harness wrote more than one table from its main results. A table is found
    by its own run record, and each that holds an entry's row must give its numbers back."""
    earlier.external()
    assert sorted(dryrun.tables_of(earlier.importing())) == [("results", "xs/latent")]
    cell = "floor/bigram/none/frozen/request"

    def change(table):
        table["cells"][cell]["metrics"]["directed.f1"]["mean"] += 1e-12

    _edit(earlier.second_table(), change)
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert counts.pop("table parity") == 1 and set(counts.values()) == {0}
    assert report["checks"]["table parity"]["examples"] == [
        f"xs-latent-methods: {cell}: directed.f1"
    ]


def test_an_entry_whose_row_no_table_holds_is_counted(earlier):
    earlier.external()
    row = f"{METHOD_ARM}/none/frozen/request"
    _edit(earlier.second_table(), lambda table: table["cells"].pop(row))
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert counts.pop("table parity") == 1 and set(counts.values()) == {0}
    assert report["checks"]["table parity"]["examples"] == [
        f"{row}: no table of results for xs/latent holds its row"
    ]
    # a table written from another result folder is not this entry's table
    _edit(
        earlier.second_table().parent / "run" / "arguments.json",
        lambda d: d["arguments"].update(results_dir="results-other"),
    )
    assert sorted(dryrun.tables_of(earlier.importing())) == [
        ("results", "xs/latent"),
        ("results-other", "xs/latent"),
    ]


def _trace_entry(earlier, name=f"{CORE}/frozen", seed=1):
    return entries.entry(earlier.importing(), earlier.corpus(seed) / name / "request")


def _steps(document, name):
    return [step for step in document["steps"] if step["step"] == name]


def test_the_entries_of_trace_are_written_and_every_count_is_zero(earlier):
    earlier.trace()
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0) and report["passes"] is True
    assert (report["cells"], report["entries"]) == (26, 25)
    assert report["benchmarking_conditions_declared"] == 5
    # an entry the algorithm cut by its own rule has no cut value to apply to its ranking
    assert report["checks"]["cut parity"]["of"] == 20
    assert report["checks"]["table parity"]["of"] == 5 * 9
    assert report["reported"][dryrun.VALIDATION_DIFFERS] == {
        "entries": 15,
        "of": 25,
        "by_setting": {"cells_sequences": 15},
    }
    saved = report["reported"][dryrun.SAVED_PREDICTIONS]
    assert (saved[inventory.BY_THE_PREDECESSOR], saved[inventory.AT_IMPORT]) == (30, 20)


def test_an_entry_of_trace_holds_its_training_and_its_chosen_values(earlier):
    earlier.trace()
    document, facts = _trace_entry(earlier)
    assert facts["family"] == "trace"
    assert document["coordinates"]["entry"] == f"{CORE}/frozen"
    # the settings of its test read, and the arguments its model was trained with
    assert document["conditions"]["settings"] == TRACE_SETTINGS
    freeze = document["freeze"]
    assert freeze["chosen"] == {"context": 1, "guidance": 1, "particles": 8}
    assert freeze["cut"] == {"rule": entries.CUT_RULE, "value": 0.07}
    assert freeze["validation_settings"] == {"cells_sequences": entries.NOT_GIVEN}
    # the training budget the earlier harness registered is the planned budget
    assert document["budget"] == {
        "planned": {"amount": 12000, "unit": "training steps"},
        "actual": {"amount": 240.0, "unit": "seconds"},
    }
    assert document["unscored"]["annotate"]["budget"] == BUDGET
    assert [(step["step"], step["command"], step["hashes"]) for step in document["steps"]] == [
        ("prepare", "prepare", {"prepare_json_sha256": PREPARED_SHA}),
        ("training", "pretrain", {"model_sha256": MODEL_SHA}),
        ("validation-read", "sweep", {"model_sha256": MODEL_SHA}),
        ("validation-pull", "pull", {}),
        ("validation-scoring", "scoresweep", {"val_table": _sha(earlier.trace_table(1))}),
        ("freeze", "freeze", {"val_tables[0]": _sha(earlier.trace_table(1))}),
        ("test-read", "discover", {"model_sha256": MODEL_SHA}),
        ("score", "annotate", {}),
    ]
    # the grain of the training view is a fact of version 0, named and in no conditions
    assert document["unscored"]["training_view"] == {"ordering": "end", "grain": "session"}
    assert document["unscored"]["test_read"] == {
        "cell": {"n_edges": 1},
        "facts": {"n_probed": 9, "n_sequences": 9},
    }
    # its files are where its test read wrote them, under hashes the earlier harness recorded
    assert {item["hashed"] for item in document["predictions"].values()} == {
        inventory.BY_THE_PREDECESSOR
    }
    assert dryrun.place_fault(document) is None
    # the same arm and path cut by the algorithm's own rule: another roster entry, with no cut
    shipped, _ = _trace_entry(earlier, f"{CORE}/shipped")
    assert shipped["freeze"]["cut"] is None and shipped["freeze"]["chosen"] == freeze["chosen"]
    assert shipped["conditions_digest"] == document["conditions_digest"]
    assert shipped["predictions"][structure.RANKING] == document["predictions"][structure.RANKING]
    assert dryrun.cut_differs(shipped, {}) is None
    # a baseline is an entry of the same family, known to its reads by the probe it reads
    baseline, _ = _trace_entry(earlier, f"{SHAPLEY}/frozen")
    assert baseline["freeze"]["chosen"] == {"context": 2, "guidance": 2, "particles": 0}
    assert baseline["unscored"]["annotate"]["arm_class"] == "baseline"


def _score_step(earlier, name=f"{CORE}/frozen", seed=1):
    return earlier.corpus(seed) / name / "request" / "run" / "arguments.json"


def test_a_score_step_that_read_a_copy_is_linked_to_the_read_that_names_its_cell(earlier):
    """The score step ran on another machine over a copy of the read's folder, so the folder
    it names is one no run wrote to. The read's own cut arguments name the cell."""
    earlier.trace()
    before, _ = _trace_entry(earlier)
    copy = "input/ref-xs-s1/test-read/discover-request-core"
    _edit(_score_step(earlier), lambda d: d["arguments"].update(run_dir=copy))
    after, facts = _trace_entry(earlier)
    assert _steps(after, "test-read") == _steps(before, "test-read")
    assert after["predictions"] == before["predictions"]
    # its files are where the read wrote them, not where the score step read a copy
    assert facts["wrote"][structure.RANKING] == (
        "out/ref-xs-s1/discover-request-core/ranking-request-trace-core-fixed.json"
    )
    assert set(_counts(earlier.dry_run("a")).values()) == {0}
    # two reads of the corpus on the test split that name the cell are no link
    again = earlier.trace_read(1, "core").parent.parent / "discover-request-core-again"
    shutil.copytree(earlier.trace_read(1, "core").parent, again)
    _edit(
        again / "run" / "arguments.json",
        lambda d: d["arguments"].update(output_folder="out/ref-xs-s1/again"),
    )
    with pytest.raises(entries.NotImported, match="and 2 reads of the corpus on the test split"):
        _trace_entry(earlier)


@pytest.mark.parametrize(
    ("change", "fault"),
    [
        (lambda d: d["files"].update(discover_run="another-read"), "the read the score record"),
        (lambda d: d.update(model_sha256="0" * 64), "the model of the test read"),
        (lambda d: d["frozen"].update(c=2), "the chosen values in annotate.json"),
        (lambda d: d.update(noise="real"), "what the test read names"),
    ],
)
def test_a_read_must_agree_with_the_score_record_on_what_both_state(earlier, change, fault):
    earlier.trace()
    _edit(earlier.corpus(1) / CORE / "frozen" / "request" / "annotate.json", change)
    with pytest.raises(entries.NotImported, match=fault):
        _trace_entry(earlier)


def test_a_freeze_is_linked_to_its_scoring_by_the_hash_a_tracked_manifest_states(earlier):
    earlier.trace()
    table = _sha(earlier.trace_table(1))
    manifest = earlier.corpus(1) / "val-sweep" / "artifacts.json"
    earlier.trace_table(1).unlink()  # the table is not held: the manifest's word is the link
    document, _ = _trace_entry(earlier)
    assert _steps(document, "validation-scoring")[0]["hashes"] == {"val_table": table}
    paths = [record["path"] for record in document["imported_from"]["records"]]
    assert any(path.endswith("seed=1/val-sweep/artifacts.json") for path in paths)
    # a manifest that does not name the scoring's own record says nothing of its table
    _edit(manifest, lambda d: d["files"].pop("ref-xs-s1/scoresweep-request/run/run_meta.json"))
    with pytest.raises(entries.NotImported, match="and 0 validation scorings of the corpus hold"):
        _trace_entry(earlier)


def test_without_a_manifest_the_freezes_table_is_looked_for_among_the_held_files(earlier):
    earlier.trace()
    (earlier.corpus(1) / "val-sweep" / "artifacts.json").unlink()
    document, _ = _trace_entry(earlier)
    assert _steps(document, "validation-scoring")[0]["hashes"] == {
        "val_table": _sha(earlier.trace_table(1))
    }
    paths = [record["path"] for record in document["imported_from"]["records"]]
    assert not any(path.endswith("val-sweep/artifacts.json") for path in paths)


def test_two_scorings_that_wrote_to_one_folder_are_told_apart_by_their_own_records(earlier):
    """Two machines scored the same validation read into a folder of one name, and each
    pushed a manifest. The freeze's table is the one of the machine whose manifest states
    its hash, and that manifest names the scoring by the hash of its own record."""
    earlier.trace()
    sweep = earlier.corpus(1) / "val-sweep"
    for step, started in (("scoresweep-request", "01:30"), ("pull-score", "00:30")):
        shutil.copytree(sweep / step, sweep / f"{step}-first")
        _edit(
            sweep / f"{step}-first" / "run" / "run_meta.json",
            lambda d, started=started: d.update(started=f"2026-10-10T02:{started}Z"),
        )
    other = earlier.tmp / "another-table.json"
    other.write_text("{}")
    earlier.tracked_manifest(
        sweep / "artifacts-first.json",
        [sweep / "scoresweep-request-first" / "run", sweep / "pull-score-first" / "run"],
        {earlier.trace_work(1, "scoresweep-request") + "/val-table.json": other},
    )
    assert [m.name for m, _ in inventory.manifests(sweep)] == [
        "artifacts-first.json",
        "artifacts.json",
    ]
    kept = earlier.tmp / "the-table.json"
    earlier.trace_table(1).rename(kept)
    document, _ = _trace_entry(earlier)
    assert [step["started"] for step in _steps(document, "validation-scoring")] == [
        "2026-10-10T02:02:00Z"
    ]
    # and the other machine's fetch, into a folder of the same name, is not this entry's
    assert [step["started"] for step in _steps(document, "validation-pull")] == [
        "2026-10-10T02:01:00Z"
    ]
    # both machines' manifests stating the freeze's hash for their table is no link
    earlier.tracked_manifest(
        sweep / "artifacts-first.json",
        [sweep / "scoresweep-request-first" / "run"],
        {earlier.trace_work(1, "scoresweep-request") + "/val-table.json": kept},
    )
    with pytest.raises(entries.NotImported, match="for 2 validation scorings of the corpus"):
        _trace_entry(earlier)


def _scoring(earlier, seed=1, step="scoresweep-request"):
    return earlier.corpus(seed) / "val-sweep" / step / "run" / "arguments.json"


def test_a_scoring_that_read_a_copy_is_linked_to_the_read_that_names_the_entry(earlier):
    earlier.trace()
    before, _ = _trace_entry(earlier)
    copy = "input/ref-xs-s1/sweep-request"
    _edit(_scoring(earlier), lambda d: d["arguments"].update(sweep_dir=copy))
    after, _ = _trace_entry(earlier)
    assert _steps(after, "validation-read") == _steps(before, "validation-read")
    # a second read on the validation split, at the grain, that names the probe: no link
    again = earlier.corpus(1) / "val-sweep" / "sweep-request-again"
    shutil.copytree(earlier.corpus(1) / "val-sweep" / "sweep-request", again)
    _edit(
        again / "run" / "arguments.json",
        lambda d: d["arguments"].update(output_folder="out/ref-xs-s1/sweep-again"),
    )
    with pytest.raises(
        entries.NotImported,
        match="2 reads of the corpus on the validation split name core at the grain request",
    ):
        _trace_entry(earlier)


def test_of_two_tables_at_one_grain_the_cells_is_the_one_that_holds_its_rows(earlier):
    """A study family scored two sweeps at one grain, each from a copy. Nothing recorded says
    which read each scoring scored; the table the freeze names by hash says whose rows it
    holds."""
    earlier.trace()
    sweep = earlier.corpus(1) / "val-sweep"
    shutil.copytree(sweep / "scoresweep-request", sweep / "scoresweep-request-keep")
    kept = earlier.trace_work(1, "scoresweep-request-keep")
    for step, copy in (
        ("scoresweep-request", "sweep-request"),
        ("scoresweep-request-keep", "keep"),
    ):
        _edit(
            _scoring(earlier, step=step),
            lambda d, copy=copy: d["arguments"].update(sweep_dir=f"input/ref-xs-s1/{copy}"),
        )
    _edit(
        _scoring(earlier, step="scoresweep-request-keep"),
        lambda d: d["arguments"].update(output_folder=kept),
    )
    table = earlier.held / kept / "val-table.json"
    _write(table, {"cells": [{"arm": "trace/core-keep", "path": "fixed", "grain": "request"}]})
    _edit(
        earlier.trace_freeze(1),
        lambda d: d["val_tables"].append({"name": "val-table.json", "sha256": _sha(table)}),
    )
    _edit(
        earlier.corpus(1) / "freeze" / "run" / "arguments.json",
        lambda d: d["arguments"]["val_tables"].append("out/ref-xs-s1-val/keep/val-table.json"),
    )
    document, _ = _trace_entry(earlier)
    assert _steps(document, "validation-scoring")[0]["hashes"] == {
        "val_table": _sha(earlier.trace_table(1))
    }
    # with the cell's own table not held, nothing says which of the two it is
    earlier.trace_table(1).unlink()
    with pytest.raises(entries.NotImported, match="and 0 of them, among the held files, hold"):
        _trace_entry(earlier)


def test_a_study_family_that_trained_no_model_names_the_training_of_the_main_results(earlier):
    earlier.trace()
    earlier.study("results-context")
    study = earlier.folder / STRUCTURE / "results-context" / "xs" / "latent" / "seed=1"
    for step in ("prepare", "pretrain"):
        shutil.rmtree(study / "val-sweep" / step)
    document, facts = entries.entry(earlier.importing(), study / CORE / "frozen" / "request")
    assert facts["results"] == "results-context"
    assert document["conditions"]["settings"] == TRACE_SETTINGS
    paths = [record["path"] for record in document["imported_from"]["records"]]
    trained = f"{STRUCTURE}/results/xs/latent/seed=1/val-sweep/pretrain/run/results.json"
    assert trained in paths
    # the model is named by the hash of its weights: no training record that states it, no entry
    _edit(earlier.folder / trained, lambda d: d.update(model_sha256="0" * 64))
    with pytest.raises(entries.NotImported, match="0 training records of the corpus state"):
        entries.entry(earlier.importing(), study / CORE / "frozen" / "request")


def test_the_planned_budget_is_the_training_records_and_only_a_trained_entry_states_one(earlier):
    earlier.trace()
    cell = earlier.corpus(1) / CORE / "frozen" / "request" / "annotate.json"
    _edit(cell, lambda d: d["budget"].update(total_steps=1))
    with pytest.raises(entries.NotImported, match="the budget of the training record"):
        _trace_entry(earlier)
    _edit(cell, lambda d: d.update(budget=None))
    with pytest.raises(entries.NotImported, match="reads a trained model and states no budget"):
        _trace_entry(earlier)
    _edit(earlier.cell(1, ARMS[0]) / "annotate.json", lambda d: d.update(budget=dict(BUDGET)))
    with pytest.raises(entries.NotImported, match="which only an entry that reads a trained"):
        entries.entry(earlier.importing(), earlier.cell(1, ARMS[0]))


def test_a_chosen_value_the_validation_read_did_not_search_is_not_imported(earlier):
    earlier.trace()
    record = earlier.corpus(1) / "val-sweep" / "sweep-request" / "run" / "arguments.json"
    _edit(record, lambda d: d["arguments"].update(contexts=[2], particles_grid=[2]))
    with pytest.raises(entries.NotImported, match="did not search its context, particles"):
        _trace_entry(earlier)
    # a probe that draws no particles records none, and the sweep's grid does not list it
    baseline, _ = _trace_entry(earlier, f"{SHAPLEY}/frozen")
    assert baseline["freeze"]["chosen"]["particles"] == 0


def test_a_sweeps_sample_is_one_value_a_grain_and_the_shapley_probe_has_its_own():
    """Owner's ruling, 2026-12-04: a Shapley cell's test read is compared with the sweep's
    `shapley_sequences`, every other cell's with its `num_sequences` at the grain."""
    given = {
        "setting": {
            "max_len": 64,
            "num_sequences": [10000, 5000],
            "shapley_sequences": [2000, 500],
        },
        "grain": {"grains": ["request", "session"]},
    }
    assert entries._validation_settings(given, "session", "core") == {
        "max_len": 64,
        "num_sequences": 5000,
    }
    assert entries._validation_settings(given, "session", "shapley")["num_sequences"] == 500
    # one value for every grain; and 0 is the sweep's own sample
    given["setting"] |= {"num_sequences": [0], "shapley_sequences": [0]}
    assert entries._validation_settings(given, "session", "shapley")["num_sequences"] == 0
    # an earlier sweep took no Shapley sample of its own
    del given["setting"]["shapley_sequences"]
    assert entries._validation_settings(given, "request", "shapley") == {
        "max_len": 64,
        "num_sequences": 0,
    }


def test_a_record_may_name_a_tracked_file_or_folder_by_an_absolute_path(earlier):
    """A step run from an absolute path recorded one. Only its tail is compared, with the
    path the earlier repository tracks; none of it reaches an entry."""
    earlier.trace()
    record = earlier.corpus(1) / "freeze" / "run" / "results.json"
    _edit(record, lambda d: d.update(freeze="/srv/work/earlier/" + d["freeze"]))
    document, _ = _trace_entry(earlier)
    assert dryrun.place_fault(document) is None
    _edit(record, lambda d: d.update(freeze="/srv/work/earlier/freezes/another.json"))
    with pytest.raises(entries.NotImported, match="0 freeze runs of the corpus wrote"):
        _trace_entry(earlier)
    # a table's record names the result folder it was written from the same way
    earlier.study("results-context")
    table = earlier.folder / STRUCTURE / "tables" / "xs-latent-context" / "run" / "arguments.json"
    there = f"/srv/work/earlier/{STRUCTURE}/results-context"
    _edit(table, lambda d: d["arguments"].update(results_dir=there))
    assert sorted(dryrun.tables_of(earlier.importing())) == [
        ("results", "xs/latent"),
        ("results-context", "xs/latent"),
    ]


def test_a_manifest_is_found_under_each_of_the_names_the_earlier_harness_gave_one(tmp_path):
    names = ("artifacts.json", "floors-artifacts.json", "artifacts-score2.json")
    for name in names:
        _write(
            tmp_path / "val-sweep" / name,
            {"run_name": "out", "files": {f"a/{name}": {"bytes": 1, "sha256": "a" * 64}}},
        )
    _write(tmp_path / "val-sweep" / "results.json", {})
    found = inventory.manifests(tmp_path)
    assert [manifest.name for manifest, _ in found] == sorted(names)
    assert found[0][1] == {"out/a/artifacts-score2.json": ("a" * 64, 1)}


# --- a read that was made again (owner's ruling, 2026-12-05) ------------------------------------
def _from_rerun(document):
    return {
        scored_object
        for scored_object, item in document["predictions"].items()
        if item.get("hashed") == reruns.FROM_A_RERUN
    }


def test_a_file_of_a_read_made_again_is_said_so_and_its_entry_names_the_rerun(earlier):
    wrote = earlier.made_again(1)
    document, facts = entries.entry(earlier.importing(), earlier.cell(1, "floor/bigram"))
    assert _from_rerun(document) == {structure.TYPE_LEVEL, structure.RANKING}
    file = earlier.held / wrote / "ranking-request-floor-bigram-none.json"
    assert document["predictions"][structure.RANKING] == {
        "hash": canon.PREFIX + _sha(file),
        "bytes": file.stat().st_size,
        "hashed": "from a re-run",
    }
    assert facts["held"][structure.RANKING] == file
    assert facts["wrote"][structure.RANKING] == f"{wrote}/{file.name}"
    assert facts["from_rerun"] == sorted([structure.TYPE_LEVEL, structure.RANKING])
    # the entry names the re-run: a step with its replica, its commit and its manifest
    (step,) = [step for step in document["steps"] if step["step"] == "re-run"]
    assert step == {
        "step": "re-run",
        "command": "floors",
        "place": f"replica:{AGAIN}",
        "started": "2026-12-03T10:00:00Z",
        "finished": "2026-12-03T10:00:01Z",
        "harness_commit": "8" * 40,
        "hashes": {"manifest_sha256": "7" * 64},
    }
    assert document["steps"][-1] == step  # the last thing that happened
    assert document["unscored"]["rerun"] == {"name": "floors-again", "wrote": wrote}
    # the landed read is still the entry's test read, and the freeze is still earlier
    assert document["test_read_started"] < step["started"]
    # an entry of another corpus says nothing of a re-run
    other, other_facts = entries.entry(earlier.importing(), earlier.cell(2, "floor/bigram"))
    assert _from_rerun(other) == set() and other_facts["from_rerun"] == []
    assert "rerun" not in other["unscored"]


def test_a_rerun_file_shown_to_be_the_landed_results_passes_and_lands(earlier):
    earlier.made_again(1)
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0) and report["passes"] is True
    assert report["checks"]["re-runs"]["of"] == 4  # two files of two cells of one read
    saved = report["reported"][dryrun.SAVED_PREDICTIONS]
    assert (saved[inventory.AT_IMPORT], saved[reruns.FROM_A_RERUN]) == (16, 4)
    landed = [
        json.loads(path.read_text())
        for path in (earlier.tmp / "out-a" / "record").rglob("v0-*.json")
    ]
    again = [document for document in landed if _from_rerun(document)]
    assert len(again) == 2 and all("receipt" in item for item in again[0]["predictions"].values())
    # it reads back through the record's own reader
    assert formats.read(again[0], "the entry").predictions[structure.RANKING]["held"] is True


def test_a_rerun_file_where_truth_is_not_held_is_counted(earlier):
    earlier.made_again(4)  # the corpus of seed 4 is not scored again here
    report = earlier.dry_run("a", rescore=landed_again_but_seed_4)
    # the four files are of rung xs, so they are counted as held files not scored too
    not_shown = {"re-runs": 4, dryrun.HELD_NOT_SCORED: 4}
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | not_shown
    assert report["passes"] is False
    assert all(
        "not scored again here" in fault for fault in report["checks"]["re-runs"]["examples"]
    )


def test_a_rerun_file_that_does_not_give_the_landed_score_is_counted(earlier):
    earlier.made_again(1)

    def one_differs(document, scored_object, file):
        output = landed_again(document, scored_object, file)
        if _from_rerun(document) and scored_object == structure.RANKING:
            output["auroc"]["directed"] += 1e-12
        return output

    report = earlier.dry_run("a", rescore=one_differs)
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | {"re-scoring": 2, "re-runs": 2}
    assert all(
        "does not give the landed score" in fault
        for fault in report["checks"]["re-runs"]["examples"]
    )


def test_a_rerun_ranking_whose_cut_is_not_its_prediction_is_counted(earlier):
    wrote = earlier.made_again(1)
    _edit(
        earlier.held / wrote / "prediction-request-floor-bigram-none-frozen.json",
        lambda saved: saved["directed"].pop(),
    )
    # the table states the file as it was written, so the held one is no longer that content
    report = earlier.dry_run("a")
    counts = _counts(report)
    assert counts["inventory"] == 1 and counts["re-runs"] >= 1 and report["passes"] is False


def test_a_rerun_whose_cut_differs_is_counted_under_both_checks(earlier):
    earlier.made_again(1)

    def cut_differs(document, held):
        return True if _from_rerun(document) else dryrun_cut(document, held)

    dryrun_cut = dryrun.cut_differs
    dryrun.cut_differs = cut_differs
    try:
        report = earlier.dry_run("a")
    finally:
        dryrun.cut_differs = dryrun_cut
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | {"cut parity": 2, "re-runs": 4}
    assert all(
        "its ranking, cut, is not its prediction" in fault
        for fault in report["checks"]["re-runs"]["examples"]
    )


def test_a_held_landed_file_is_taken_and_not_the_reruns(earlier):
    wrote = earlier.made_again(1)
    landed = earlier.held / earlier.work(1, "test-request")
    shutil.copytree(earlier.held / wrote, landed)
    document, facts = entries.entry(earlier.importing(), earlier.cell(1, "floor/bigram"))
    assert {item["hashed"] for item in document["predictions"].values()} == {inventory.AT_IMPORT}
    assert facts["from_rerun"] == [] and facts["held"][structure.RANKING].parent == landed
    assert [step for step in document["steps"] if step["step"] == "re-run"] == []


def test_a_rerun_file_nobody_holds_is_listed_to_fetch_from_the_reruns_replica(earlier):
    wrote = earlier.made_again(1)
    (earlier.held / wrote / "ranking-request-floor-topology-none.json").unlink()
    report = earlier.dry_run("a")
    assert _counts(report)["inventory"] == 1 and _counts(report)["landing"] == 1
    (item,) = json.loads((earlier.tmp / "out-a" / inventory.TO_FETCH).read_text())["to_fetch"]
    assert item["file"] == f"{wrote}/ranking-request-floor-topology-none.json"
    assert item["place"] == f"replica:{AGAIN}"


@pytest.mark.parametrize(
    ("change", "fault"),
    [
        (lambda read: read.update(extra="x"), "a read holds exactly"),
        (lambda read: read.update(wrote="/srv/out/again"), "is not a folder of the earlier"),
        (lambda read: read.update(landed="out/../elsewhere"), "is not a folder of the earlier"),
        (lambda read: read.update(started="yesterday"), "is not a UTC time"),
        (lambda read: read["files"][0].update(sha256="abc"), "is not a SHA-256"),
        (lambda read: read["files"].append(dict(read["files"][0])), "is listed twice"),
        (lambda read: read["files"][0].update(name="a/b.json"), "is not a file's name"),
        (lambda read: read["files"].clear(), "lists no file"),
    ],
)
def test_a_reruns_table_that_is_not_one_is_refused(earlier, change, fault):
    earlier.made_again(1, change)
    with pytest.raises(ImportRefused, match=fault):
        reruns.load(earlier.root, NAME)


def test_a_landed_read_repeated_twice_is_refused(earlier):
    earlier.made_again(1)
    table = earlier.root / "imports" / NAME / reruns.FILE
    text = table.read_text()
    table.write_text(text + text[text.index("\n[[reruns.reads]]") :])
    with pytest.raises(ImportRefused, match="is repeated twice"):
        reruns.load(earlier.root, NAME)


def test_the_imports_reruns_table_loads_and_names_forty_files():
    """The real table, against the repository's own files: one re-run of the ten start-view
    reads, with the two files of each floor."""
    table = reruns.load(Path(__file__).resolve().parents[1], "predecessor-2026-11-14")
    (again,) = table["reruns"]
    assert again["command"] == "floors" and len(again["reads"]) == 10
    assert {read["results"] for read in again["reads"]} == {"results-start"}
    assert sum(len(read["files"]) for read in again["reads"]) == 40
    assert len({item["sha256"] for read in again["reads"] for item in read["files"]}) == 40
    assert manifest.is_place(f"replica:{again['replica']}", imported=True)


def test_a_per_sequence_score_that_states_no_rule_is_not_imported(earlier):
    """Owner's ruling, 2026-12-07: no result scored under the first per-sequence truth rule
    is imported. A score file states `rule` for the second and nothing for the first. A
    score that states a rule is the per-sequence writer's: one it does not take is counted
    by `closure`."""
    assert dryrun.per_sequence_reason({"f1": 0.1}) == dryrun.FIRST_RULE_NOT_IMPORTED
    assert dryrun.per_sequence_reason({"rule": dryrun.SECOND_RULE}) is None
    assert dryrun.per_sequence_reason({"rule": "another-rule"}) is None
    assert dryrun.per_sequence_reason([]) is None
    cell = earlier.cell(0, ARMS[0])
    _write(cell / "seqscore-unknown" / "seqscore.json", {"rule": "another-rule"})
    report = earlier.dry_run("rules")
    assert report["checks"]["closure"]["count"] == 1
    assert report["checks"]["closure"]["examples"][0].endswith("seqscore-unknown/seqscore.json")
    listed = json.loads((earlier.tmp / "out-rules" / dryrun.NOT_IMPORTED).read_text())
    counts = {item["reason"]: item["count"] for item in listed["not_imported"]}
    assert counts[dryrun.FIRST_RULE_NOT_IMPORTED] == 5
