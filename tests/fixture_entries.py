"""Hand-built entries for the record tests: one complete result this harness could have run
(entry format 1) and one imported result (entry format 0).

Nothing here is a real result. The format-1 result has five steps on two hosts, linked by
content hash: a method host writes validation scores, a truth host scores them and writes the
freeze, the method host reads the chosen settings and writes test scores, and the truth host
cuts and scores them. Its prediction files are real files in a staging store, so the staging
check has something to hash.

Landing reads the plan an entry names and applies its rule again to the sweep table the
entry's freeze names. So the format-1 result names a real plan, made here for its
coordinates and conditions (`plan_text`), and its freeze names a real sweep table over the
plan's two cut values with a score document for each, staged with the prediction files.
`plant` puts into a checkout what landing reads beside the entry.
"""

import copy
import json
from pathlib import Path

from tbharness import canon, conditions
from tbharness.record import chosen
from tbharness.transfer.local import FolderStore

CORPUS = "someone/bench:instances/xs/latent/seed=0"
CUTS = [0.0, 0.5]  # the values of the cut the fixture's plan lists
CUT_RULE = "strictly-above"
PLANS = {}  # plan hash -> (its path in a checkout, its bytes), for every plan made here
CHOSEN_ON = {}  # content hash -> bytes: every sweep table and score document made here
PLAN = """\
scenario = "{scenario}"
benchmark = "{benchmark}"
rungs = ["{rung}"]
variants = ["{variant}"]
require_committed_freeze = false
method_hosts = "one"
longest_wait_minutes = 60
poll_seconds = 30

[environment_build]
memory_gib = 6
processes = 4096
minutes = 30

[[entries]]
entry = "{entry}"
adapter_version = 1
mode = "benchmark"
grains = ["{grain}"]
seeds = [{seed}]
data = "whole"
budget = {{ amount = 1.0, unit = "hours" }}
cut = {{ rule = "{cut_rule}", values = {cuts} }}
replaces_benchmarking_conditions = false

[entries.fixed]
{fixed}

[entries.sweep]

[entries.select]
rule = "arg-max"
object = "type-level"
metric = "directed.f1"
ties = [{{ by = "cut", prefer = "larger" }}]

[entries.rerun]
versions = {rerun_versions}
entries = {rerun_entries}

[entries.caps]
memory_gib = 4
processes = 512
seconds = 900
threads = 2

[entries.estimates]
memory_gib = 1
seconds = 60
"""
LOCK = b"numpy==2.4.6\npyarrow==25.0.1\n"
ENVIRONMENT = canon.content_hash(LOCK)
METHOD_HOST = {
    "id": "host-m",
    "place": "replica:method-1",
    "holds_truth": False,
    "ran_method": True,
}
TRUTH_HOST = {"id": "host-s", "place": "off cloud", "holds_truth": True, "ran_method": False}
ISOLATION = {
    "runtime": "docker",
    "version": "29.0.0",
    "image": "sha256:" + "ab" * 32,
    "checks": ["network", "credentials", "read-only inputs", "one writable folder", "nothing else"],
}
COORDINATES = {
    "scenario": "structure-population",
    "entry": "floor/bigram/none/frozen",
    "benchmark": "0.3.0",
    "rung": "xs",
    "variant": "latent",
    "seed": 0,
    "split": "test",
}
CONDITIONS = conditions.build({}, {}, "request", "whole")


def _file(role, data):
    return {"role": role, "hash": canon.content_hash(data), "bytes": len(data)}


def _read(role, source, written):
    return {"role": role, "from_step": source, "hash": written["hash"], "bytes": written["bytes"]}


def _step(name, side, read, wrote, started, finished):
    return {
        "format": 1,
        "step": name,
        "side": side,
        "corpus": CORPUS,
        "command": ["tbh", name, "--settings", "/work/settings.json"],
        "program": {
            "name": "floor:floor/bigram/none/frozen" if side == "method" else f"tbharness:{name}",
            "version": "1",
        },
        "environment": ENVIRONMENT,
        "isolation": copy.deepcopy(ISOLATION) if side == "method" else None,
        "host": dict(METHOD_HOST if side == "method" else TRUTH_HOST),
        "read": read,
        "wrote": wrote,
        "started": started,
        "finished": finished,
        "spend": {"amount": 1.5, "unit": "seconds"},
    }


def _score(call, value):
    return {
        "program": {
            "scenario": "structure-population",
            "files": {"program.py": canon.content_hash(b"p")},
        },
        "benchmark": {"version": "0.3.0", "commit": "0" * 40},
        "environment": {"python": "3.11.0", "numpy": "2.4.6"},
        "call": {"name": call, "args": {"grain": "request"}},
        "output": {"directed": {"f1": value, "tp": 3}, "floor": 0.05},
    }


def plan_text(coordinates, entry_conditions, rerun_entries=(), rerun_versions=()):
    """`(the plan's name in plans/, its bytes)`: a plan whose one entry a result at these
    coordinates and conditions was run under, declaring the re-runs given. The name is made
    from what the plan says, so that two plans made here never share one."""
    stated = [coordinates, entry_conditions, sorted(rerun_entries), sorted(rerun_versions)]
    tag = canon.hash_of(stated).removeprefix(canon.PREFIX)[:12]
    text = PLAN.format(
        **{name: coordinates[name] for name in ("scenario", "benchmark", "rung", "variant")},
        entry=coordinates["entry"],
        seed=coordinates["seed"],
        grain=entry_conditions["grain"],
        cut_rule=CUT_RULE,
        cuts=json.dumps(CUTS),
        fixed="\n".join(
            f"{name} = {json.dumps(value)}"
            for name, value in sorted(entry_conditions["settings"].items())
        ),
        rerun_entries=json.dumps(sorted(rerun_entries)),
        rerun_versions=json.dumps(sorted(rerun_versions)),
    )
    return f"2026-12-01-floors-{tag}.toml", text.encode("utf-8")


def plant(root, document, kept=True):
    """Put into the checkout at `root` what landing reads beside a format-1 entry made
    here: the plan it names and, with `kept`, what its freeze names of its choice, where
    landing would have kept it. An entry of another format, or a faulty one, is left."""
    named = document.get("plan") if isinstance(document, dict) else None
    if not isinstance(named, dict) or named.get("hash") not in PLANS:
        return
    path, data = PLANS[named["hash"]]
    (Path(root) / path).parent.mkdir(parents=True, exist_ok=True)
    (Path(root) / path).write_bytes(data)
    chosen_on = (document.get("freeze") or {}).get("chosen_on") or {}
    names = [chosen_on.get("sweep_table"), *chosen_on.get("scores", [])]
    if kept:
        chosen.keep(root, {name: CHOSEN_ON[name] for name in names if name in CHOSEN_ON})


def format_1(
    staging_root,
    coordinates=None,
    entry_conditions=None,
    f1=0.25,
    supersedes=None,
    rerun_entries=(),
    rerun_versions=(),
):
    """`(a complete format-1 entry as proposed for landing, its staging store)`. The plan
    it names declares the re-runs given, and is put into a checkout by `plant`."""
    coordinates = dict(coordinates or COORDINATES)
    entry_conditions = entry_conditions or CONDITIONS
    digest = conditions.digest(entry_conditions)
    store = FolderStore(staging_root)
    plan_name, plan_bytes = plan_text(coordinates, entry_conditions, rerun_entries, rerun_versions)
    plan_hash = canon.content_hash(plan_bytes)
    PLANS[plan_hash] = (f"plans/{plan_name}", plan_bytes)
    ranking = canon.canonical(
        {"directed": [{"src": "1:ok", "dst": "2:ok", "score": f1}], "bidirected": []}
    )
    cut = canon.canonical({"directed": [], "bidirected": [], "f1": f1})
    staged = {}
    for name, data in (("ranking.json", ranking), ("cut.json", cut), ("lock.txt", LOCK)):
        path = staging_root / name
        path.write_bytes(data)
        staged[name] = store.put(path)
        path.unlink()

    chosen_settings = {
        "coordinates": dict(coordinates),  # a copy: the entry's own coordinates are another object
        "conditions_digest": digest,
        "plan_hash": plan_hash,
        "adapter": {"name": "floor", "version": 1},
        "chosen": {},
    }
    scores = {
        "type-level": _score("score_corpus", f1),
        "type-level-ranking": _score("score_corpus", f1 / 2),
    }

    views = _file("views", b"the method-readable views")
    val_scores = _file("validation:type-level-ranking", b"validation scores")
    # the sweep table: the one candidate at each value of the plan's cut, each with its
    # score document; the plan's rule picks the first value, where the metric is larger
    rows, documents = [], {}
    for index, value in enumerate(CUTS):
        score = _score("score_corpus", f1 / (index + 1))
        documents[canon.hash_of(score)] = canon.canonical(score)
        rows.append(
            {
                "settings": {},
                "cut": value,
                "value": score["output"]["directed"]["f1"],
                "prediction": canon.content_hash(f"validation, cut at {value}".encode()),
                "validation": val_scores["hash"],
                "score": canon.hash_of(score),
            }
        )
    table = canon.canonical(
        {"point": "the point", "object": "type-level", "metric": "directed.f1", "rows": rows}
    )
    sweep = _file("sweep-table", table)
    documents[sweep["hash"]] = table
    CHOSEN_ON.update(documents)
    for name, data in documents.items():
        path = staging_root / "kept.json"
        path.write_bytes(data)
        assert store.put(path)[0] == name
        path.unlink()
    settings_file = _file("chosen-settings", canon.canonical(chosen_settings))
    # the entry chose only its cut: its freeze names validation alone, and the step that
    # scores test names the freeze by its hash
    frozen = {
        "chosen_settings": chosen_settings,
        "chosen_settings_hash": settings_file["hash"],
        "cut": {"rule": CUT_RULE, "value": CUTS[0]},
        "chosen_on": {
            "sweep_table": sweep["hash"],
            "predictions": [val_scores["hash"]],
            "scores": sorted(set(documents) - {sweep["hash"]}),
        },
        "harness_commit": "1" * 40,
        "scorer_commit": "0" * 40,
        "plan_hash": plan_hash,
        "time": "2026-12-01T10:08:30Z",
    }
    freeze_file = _file("freeze", canon.canonical(frozen))
    ranking_file = {
        "role": "prediction:type-level-ranking",
        "hash": staged["ranking.json"][0],
        "bytes": staged["ranking.json"][1],
    }
    cut_file = {
        "role": "prediction:type-level",
        "hash": staged["cut.json"][0],
        "bytes": staged["cut.json"][1],
    }
    score_files = [
        _file(f"score:{name}", canon.canonical(scores[name]))
        for name in ("type-level", "type-level-ranking")
    ]
    steps = [
        _step(
            "val-predict",
            "method",
            [_read("views", None, views)],
            [val_scores],
            "2026-12-01T10:00:00Z",
            "2026-12-01T10:05:00Z",
        ),
        _step(
            "val-score",
            "truth",
            [_read("validation:type-level-ranking", "val-predict", val_scores)],
            [sweep],
            "2026-12-01T10:06:00Z",
            "2026-12-01T10:07:00Z",
        ),
        _step(
            "freeze",
            "truth",
            [_read("sweep-table", "val-score", sweep)],
            [settings_file, freeze_file],
            "2026-12-01T10:08:00Z",
            "2026-12-01T10:08:30Z",
        ),
        _step(
            "test-read",
            "method",
            [_read("views", None, views), _read("chosen-settings", "freeze", settings_file)],
            [ranking_file],
            "2026-12-01T10:10:00Z",
            "2026-12-01T10:15:00Z",
        ),
        _step(
            "test-score",
            "truth",
            [
                _read("prediction:type-level-ranking", "test-read", ranking_file),
                _read("freeze", "freeze", freeze_file),
            ],
            [cut_file, *score_files],
            "2026-12-01T10:20:00Z",
            "2026-12-01T10:21:00Z",
        ),
    ]
    document = {
        "format": 1,
        "coordinates": coordinates,
        "conditions": entry_conditions,
        "conditions_digest": digest,
        "versions": {
            "harness_commit": "1" * 40,
            "adapter_version": 1,
            "algorithm": {"repository": "https://example.org/harness", "commit": "1" * 40},
            "benchmark_version": "0.3.0",
            "scorer_commit": "0" * 40,
            "dataset_revision": "v0.3.0",
            "corpus_manifest_hash": canon.content_hash(b"the corpus manifest"),
        },
        "plan": {"path": f"plans/{plan_name}", "hash": plan_hash},
        "freeze": frozen,
        "test_read_started": "2026-12-01T10:10:00Z",
        "budget": {
            "planned": {"amount": 1.0, "unit": "hours"},
            "actual": {"amount": 0.2, "unit": "hours"},
        },
        "compute": {"device": "none"},
        "steps": steps,
        "predictions": {
            "type-level": {"hash": cut_file["hash"], "bytes": cut_file["bytes"]},
            "type-level-ranking": {"hash": ranking_file["hash"], "bytes": ranking_file["bytes"]},
        },
        "scores": scores,
        "supersedes": supersedes,
    }
    return document, store


def format_0(coordinates=None):
    """A complete format-0 entry: what the import would write for one landed result. It holds
    no prediction file, so it needs no staging store."""
    coordinates = dict(coordinates or COORDINATES)
    return {
        "format": 0,
        "coordinates": coordinates,
        "conditions": CONDITIONS,
        "conditions_digest": conditions.digest(CONDITIONS),
        "imported_from": {
            "repository": "https://example.org/earlier-harness",
            "commit": "9" * 40,
            "records": [
                {"path": "results/xs/latent/seed=0/floor/annotate.json", "sha256": "a" * 64}
            ],
        },
        "versions": {
            "adapter_version": 0,
            "harness": {
                "name": "earlier-harness",
                "version": "0.1.0",
                "commit": "8" * 40,
                "dirty": True,
            },
            "benchmark_version": "0.3.0",
            "dataset_revision": None,
        },
        "freeze": {
            "path": "freezes/2026-10-10-xs-latent-s0-floors.json",
            "commit": "7" * 40,
            "time": "2026-10-10T01:54:21Z",
            "cut": {"rule": "arg-max directed F1, strict score > tau", "value": 0.0},
            "chosen": {},
            "validation_settings": {},
        },
        "test_read_started": "2026-10-10T01:58:00Z",
        "budget": {"planned": "no budget stated", "actual": {"amount": 0.514, "unit": "seconds"}},
        "compute": {"platform": "Darwin arm64"},
        "steps": [
            {
                "step": "test-read",
                "command": "discover",
                "place": "no replica named",
                "started": "2026-10-10T01:58:00Z",
                "finished": "2026-10-10T01:58:05Z",
                "harness_commit": "8" * 40,
                "hashes": {"model_sha256": "b" * 64},
            },
            {
                "step": "score",
                "command": "annotate",
                "place": "replica:score-1",
                "started": "2026-10-10T02:00:34Z",
                "finished": "2026-10-10T02:00:35Z",
                "harness_commit": "8" * 40,
                "hashes": {},
            },
        ],
        "predictions": {"type-level": {"held": False, "reason": "the file was not kept"}},
        "scores": {
            "type-level": {
                "source": {"path": "results/xs/latent/seed=0/floor/score.json", "sha256": "c" * 64},
                "output": {"directed": {"f1": 0.36, "tp": 159}, "floor": 0.05},
            }
        },
        "unscored": {"coverage": {"scoreable_fraction": 0.5}},
        "supersedes": None,
    }
