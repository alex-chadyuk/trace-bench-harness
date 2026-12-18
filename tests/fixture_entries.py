"""Hand-built entries for the record tests: one complete result this harness could have run
(entry format 1) and one imported result (entry format 0).

Nothing here is a real result. The format-1 result has five steps on two hosts, linked by
content hash: a method host writes validation scores, a truth host scores them and writes the
freeze, the method host reads the chosen settings and writes test scores, and the truth host
cuts and scores them. Its prediction files are real files in a staging store, so the staging
check has something to hash.
"""

import copy

from tbharness import canon, conditions
from tbharness.transfer.local import FolderStore

CORPUS = "someone/bench:instances/xs/latent/seed=0"
PLAN_HASH = canon.content_hash(b"the plan")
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


def format_1(staging_root, coordinates=None, entry_conditions=None, f1=0.25, supersedes=None):
    """`(a complete format-1 entry as proposed for landing, its staging store)`."""
    coordinates = dict(coordinates or COORDINATES)
    entry_conditions = entry_conditions or CONDITIONS
    digest = conditions.digest(entry_conditions)
    store = FolderStore(staging_root)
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
        "plan_hash": PLAN_HASH,
        "adapter": {"name": "floor", "version": 1},
        "chosen": {},
    }
    scores = {
        "type-level": _score("score_corpus", f1),
        "type-level-ranking": _score("score_corpus", f1 / 2),
    }

    views = _file("views", b"the method-readable views")
    val_scores = _file("validation:type-level-ranking", b"validation scores")
    sweep = _file("sweep-table", b"the validation sweep table")
    settings_file = _file("chosen-settings", canon.canonical(chosen_settings))
    # the entry chose only its cut: its freeze names validation alone, and the step that
    # scores test names the freeze by its hash
    frozen = {
        "chosen_settings": chosen_settings,
        "chosen_settings_hash": settings_file["hash"],
        "cut": {"rule": "arg-max directed F1, strict score > tau", "value": 0.0},
        "chosen_on": {
            "sweep_table": sweep["hash"],
            "predictions": [val_scores["hash"]],
            "scores": [sweep["hash"]],
        },
        "harness_commit": "1" * 40,
        "scorer_commit": "0" * 40,
        "plan_hash": PLAN_HASH,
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
        "plan": {"path": "plans/2026-12-01-floors.toml", "hash": PLAN_HASH},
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
