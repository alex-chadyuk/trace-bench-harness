"""The import's root-cause writer, for the arms that read traces (plan D7): at the case
level, and per failed trace.

`trace_arm` turns a published arm of the fixture of `test_import_entries` into a
sample-graph arm: its rank record states the probe of a structure cell's model, the hash of
that cell's freeze file, and its settings; a second configuration subtracts the ranking
before the fault, which it names by hash. `per_trace` adds the arm's per-trace
configuration: a rank run that wrote a ranking the tag does not track, held among the work
folders, and a score file of rows. Each test breaks one link and reads what the import says.
"""

import json
import shutil

import pytest
from test_import_entries import (
    CORE,
    MODEL_SHA,
    NAME,
    SEEDS,
    Earlier,
    _counts,
    _edit,
    _meta,
    _sha,
    _write,
    landed_again,
)

from tbharness.importer import dryrun, entries, rootcause
from tbharness.importer import targets as targeting
from tbharness.record import declared

ARM, FOLDER = "rca/trace", "rca-trace"
CELL = f"{CORE}/frozen/request"
SETTINGS = {"reading": "hop0", "subtract": "none", "select": "window", "cap": 500}
ROWS = """select = "setting"
subtract = "setting"
cap = "setting"
pre_record = "provenance"
model_dir = "mechanics"
device = "mechanics"
"""


def _rehash(folder):
    """Make a configuration's score record state the hash of its rank record again."""
    _edit(
        folder / "run" / "results.json",
        lambda d: d.update(rank_record_sha256=_sha(folder / "rank" / "run" / "results.json")),
    )


def _targets(earlier, name, arm, rows, per_trace=()):
    path = earlier.root / "imports" / NAME / targeting.FILE
    text = path.read_text()
    head = f'name = "{name}"\narm = "{arm}"\ngrain = "request"\n'
    old = head + 'case = [{ folder = ".", is = "target", settings = {} }]\n'
    assert old in text
    new = head + "case = [\n" + "".join(rows) + "]\n"
    if per_trace:
        new += "trace = [\n" + "".join(per_trace) + "]\n"
    path.write_text(text.replace(old, new))


def _row(folder, role, settings):
    stated = ", ".join(f"{name} = {json.dumps(value)}" for name, value in settings.items())
    return f'    {{ folder = "{folder}", is = "{role}", settings = {{ {stated} }} }},\n'


def trace_arm(earlier, per_trace=()):
    """A sample-graph arm on every corpus: its target configuration, and one that subtracts
    the ranking before the fault. Returns the folders of the two on seed 1. `per_trace` is
    the arm's rows of the targets table on the trace axis."""
    earlier.trace()
    earlier.rootcause(ARM, grain="request")
    table = earlier.root / "imports" / NAME / "classification.toml"
    table.write_text(table.read_text().replace("[arguments]\n", "[arguments]\n" + ROWS, 1))
    for seed in SEEDS:
        folder = earlier.rc_corpus(seed) / FOLDER
        freeze = earlier.trace_freeze(seed)
        runner = {"N": 8, "c": 1, "g": 1, "cell": CELL, "tau": 0.07, "model_sha256": MODEL_SHA}
        runner |= {"freeze_sha256": _sha(freeze), "device": "cuda:0", "python": "3.11.18"}
        runner |= {"seq2cause_file": "/srv/work/src/seq2cause/__init__.py"}

        def probe(record, runner=runner, freeze=freeze):
            record.update(runner=dict(runner), model_dir="input/model", device="cuda")
            record.update(freeze={"path": f"/srv/earlier/{freeze.name}", "sha256": _sha(freeze)})
            record.update(reading="hop0", select="window", subtract="none", cap=500)
            record["code"]["cell"] = CELL

        def given(record, freeze=freeze):
            record["arguments"].update(SETTINGS, model_dir="input/model", device="cuda")
            record["arguments"].update(freeze=f"/srv/earlier/{freeze.name}", pre_record="none")

        _edit(folder / "rank" / "run" / "results.json", probe)
        _edit(folder / "rank" / "run" / "arguments.json", given)
        _rehash(folder)
        # the subtracted configuration: the same ranking and score, and a ranking before
        subtracted = folder / "hop0-subpre"
        shutil.copytree(folder / "rank", subtracted / "rank")
        shutil.copytree(folder / "rank", subtracted / "pre" / "rank")
        shutil.copytree(folder / "run", subtracted / "run")
        for name in ("ranking.json", "score-rca.json"):
            shutil.copy(folder / name, subtracted / name)
        before = subtracted / "pre" / "rank" / "run"
        _edit(before / "results.json", lambda d: d.update(phase="pre", ranking_sha256="b" * 64))
        _edit(
            subtracted / "rank" / "run" / "results.json",
            lambda d, before=before: d.update(
                subtract="pre",
                pre_record={"path": "out/pre/rank", "sha256": _sha(before / "results.json")},
            ),
        )
        _edit(
            subtracted / "rank" / "run" / "arguments.json",
            lambda d: d["arguments"].update(subtract="pre", pre_record="out/pre/rank"),
        )
        _rehash(subtracted)
    rows = [
        _row(".", "target", SETTINGS),
        _row("hop0-subpre", "other", SETTINGS | {"subtract": "pre"}),
    ]
    _targets(earlier, ARM, FOLDER, rows, per_trace)
    return earlier.rc_corpus(1) / FOLDER, earlier.rc_corpus(1) / FOLDER / "hop0-subpre"


PER_TRACE = {"reading": "hop0", "subtract": "none", "select": "post-nonok", "cap": 0}
TRACE_ROWS = """ranking_trace = "provenance"
"""


def _score_row(mode, value, **more):
    """One row of a per-trace score file, as the benchmark's scorer writes it."""
    return {
        "axis": "trace",
        "bootstrap": {"b": 2000, "seed": 0, "level": 0.95, "intervals": {}},
        "c": 1,
        "cap": 0,
        "counts": {"n_candidates": 7},
        "max_len": 64,
        "metrics": {"s@1": value, "n_cases": 2, "n_traces": 7},
        "mode": mode,
        "random": {"s@1": 0.2},
        "select": "post-nonok",
        **more,
    }


def held_ranking(earlier, seed):
    return earlier.held / f"out/trace-axis/xs-s{seed}/{FOLDER}/trace/rank/ranking-trace.json"


def per_trace(earlier):
    """The sample-graph arm of `trace_arm`, per failed trace too, on every corpus: a rank run
    whose ranking the tag does not track and the work folders hold, and a score file with
    the arm's two readings beside a row the scorer computed with no prediction and a row
    from another arm's case ranking. Returns the configuration's folder on seed 1."""
    trace_arm(earlier, [_row("trace", "target", PER_TRACE)])
    table = earlier.root / "imports" / NAME / "classification.toml"
    table.write_text(table.read_text().replace("[arguments]\n", "[arguments]\n" + TRACE_ROWS, 1))
    for seed in SEEDS:
        corpus_id = f"xs/latent/seed={seed}"
        arm, folder = earlier.rc_corpus(seed) / FOLDER, earlier.rc_corpus(seed) / FOLDER / "trace"
        ranking = held_ranking(earlier, seed)
        _write(ranking, {"arm": ARM, "cases": {}, "readings": ["hop1", "hop0"], "seed": seed})
        wrote = ranking.parent.relative_to(earlier.held).as_posix()
        # the rank run: the case-level one's probe, at the per-trace selection
        given = json.loads((arm / "rank" / "run" / "arguments.json").read_text())["arguments"]
        ranked = json.loads((arm / "rank" / "run" / "results.json").read_text())
        ranked.pop("status")
        given |= {"select": "post-nonok", "cap": 0, "output_folder": wrote}
        ranked |= {"select": "post-nonok", "cap": 0, "stage": "rank-trace"}
        ranked |= {"ranking_file": ranking.name, "ranking_sha256": _sha(ranking)}
        ranked |= {"readings": ["hop1", "hop0"], "n_traces_candidates": 7, "services": ["a"]}
        earlier._run(folder / "rank", "rank-trace", given, ranked, _meta("rank-trace", 33))
        rows = {
            f"{ARM}/hop0": _score_row("arm", 0.5 + seed / 100, hop0=1),
            f"{ARM}/hop1": _score_row("arm", 0.4, hop0=0),
            "control/trace-random": _score_row("random", 0.2),
            "broadcast/rca/y": _score_row("broadcast", 0.3, source_ranking_sha256="c" * 64),
        }
        _write(folder / "score-trace.json", {"rows": rows})
        own = rows[f"{ARM}/hop0"]
        earlier._run(
            folder,
            "score-trace",
            {"bootstrap_b": 2000, "bootstrap_seed": 0, "rank_record": f"{wrote}"}
            | {"ranking_trace": f"{wrote}/{ranking.name}"}
            | {"corpus_dir": f"corpora/instances/{corpus_id}"}
            | {"output_folder": f"results/{corpus_id}/{FOLDER}/trace"},
            {"arm": ARM, "axis": "trace", "corpus_id": corpus_id, "rung": "xs", "seed": seed}
            | {"stage": "score-trace", "select": "post-nonok", "cap": 0, "c": 1, "max_len": 64}
            | {"device": "cuda", "primary_reading": "hop0", "readings": ["hop1", "hop0"]}
            | {"rows": sorted(rows), "rows_mode": "all", "n_cases": 2, "n_traces": 7}
            | {"metrics": {name: row["metrics"] for name, row in rows.items()}}
            | {"random": own["random"], "counts": own["counts"]}
            | {"rank_record_sha256": _sha(folder / "rank" / "run" / "results.json")}
            | {"ranking_trace_sha256": _sha(ranking)}
            | {"score_trace_sha256": _sha(folder / "score-trace.json")}
            | {"score_trace_traces_file": "score-trace-traces.json"}
            | {"score_trace_traces_sha256": "d" * 64},
            _meta("score-trace", 34),
        )
    return earlier.rc_corpus(1) / FOLDER / "trace"


def _rescore_trace(folder):
    """Make a per-trace configuration's score record state its files' hashes again."""
    _edit(
        folder / "run" / "results.json",
        lambda d: d.update(
            rank_record_sha256=_sha(folder / "rank" / "run" / "results.json"),
            score_trace_sha256=_sha(folder / "score-trace.json"),
        ),
    )


def _entry(earlier, folder):
    importing = earlier.importing()
    written, reasons = dryrun._build(importing)
    cell = folder.relative_to(earlier.folder).as_posix()
    found = [(d, f) for d, f in written if f["cell"] == cell]
    return found[0] if found else reasons[cell]


@pytest.fixture
def earlier(tmp_path):
    return Earlier(tmp_path)


def test_a_sample_graph_arms_entries_are_written_and_every_count_is_zero(earlier):
    trace_arm(earlier)
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0)
    assert report["not_run_yet"] == [dryrun.ROOT_CAUSE_TABLES]
    assert report["configurations"] == 11 and report["entries"] == 25 + 10
    # the target alone sets the arm's benchmarking conditions
    block = declared.Block("rootcause-case", "0.3.0", "xs", "latent", "request", ARM)
    _, stated = declared.current(earlier.tmp / "out-a", block)
    assert stated["conditions"]["settings"] == SETTINGS
    assert report["checks"]["one conditions"]["count"] == 0


def test_a_sample_graph_entry_states_the_freeze_and_the_steps_of_the_cell_it_reads(earlier):
    target, subtracted = trace_arm(earlier)
    document, facts = _entry(earlier, target)
    home, _ = entries.entry(earlier.importing(), earlier.corpus(1) / CORE / "frozen" / "request")
    assert document["coordinates"]["scenario"] == "rootcause-case"
    assert document["conditions"]["settings"] == SETTINGS
    assert document["freeze"] == home["freeze"] and document["freeze"]["cut"]["value"] == 0.07
    assert document["budget"]["planned"] == home["budget"]["planned"]
    names = [step["step"] for step in document["steps"]]
    assert set(rootcause.CELL_STEPS) & set(names) and names[-3:] == ["export", "test-read", "score"]
    for step in home["steps"]:
        assert (step in document["steps"]) == (step["step"] in rootcause.CELL_STEPS)
    (read,) = [step for step in document["steps"] if step["step"] == "test-read"]
    assert read["hashes"]["model_sha256"] == MODEL_SHA
    assert read["hashes"]["freeze_sha256"] == _sha(earlier.trace_freeze(1))
    reads = document["unscored"]["reads"]
    assert reads["cell"] == CELL and reads["conditions_digest"] == home["conditions_digest"]
    # the probe's plain facts are carried; where it ran and its local paths are not
    assert reads["probe"] == {"N": 8, "c": 1, "g": 1, "cell": CELL, "tau": 0.07}
    assert dryrun.place_fault(document) is None
    assert facts["family"] == rootcause.TRACE_CASE and facts["main_results"] is True
    # the subtracted ranking names the ranking before the fault, which is a step
    other, other_facts = _entry(earlier, subtracted)
    (before,) = [step for step in other["steps"] if step["step"] == "pre-read"]
    assert before["hashes"] == {"ranking_sha256": "b" * 64}
    assert other["conditions"]["settings"]["subtract"] == "pre"
    assert other_facts["main_results"] is False and other_facts["results"].endswith("hop0-subpre")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda d: d["freeze"].update(sha256="e" * 64), "0 entries of"),
        (lambda d: d["runner"].update(model_sha256="e" * 64), "the model its probe read"),
        (lambda d: d["runner"].update(tau=0.5), "the cut of its probe"),
        (lambda d: d["runner"].update(N=2), "the chosen values of its probe"),
        (
            lambda d: d["runner"].update(cell="trace/other/x/frozen/request"),
            "the cell of its probe",
        ),
        (lambda d: d.update(pre_record={"path": "x", "sha256": "e" * 64}), "0 rank records"),
    ],
)
def test_a_link_the_records_do_not_bear_out_is_not_walked(earlier, change, reason):
    target, _ = trace_arm(earlier)
    _edit(target / "rank" / "run" / "results.json", change)
    _rehash(target)
    assert reason in _entry(earlier, target)


def test_a_field_of_a_probe_the_import_does_not_know_stops_it(earlier):
    target, _ = trace_arm(earlier)
    _edit(target / "rank" / "run" / "results.json", lambda d: d["runner"].update(new_field=1))
    _rehash(target)
    with pytest.raises(entries.ImportRefused, match="new_field"):
        _entry(earlier, target)


def test_a_subtraction_the_targets_table_does_not_state_is_not_walked(earlier):
    _, subtracted = trace_arm(earlier)
    _edit(subtracted / "rank" / "run" / "results.json", lambda d: d.pop("pre_record"))
    _rehash(subtracted)
    assert "whether it subtracts" in _entry(earlier, subtracted)


def test_two_exports_with_the_same_bytes_are_told_apart_by_the_folder_the_rank_names(earlier):
    target, _ = trace_arm(earlier)
    corpus = earlier.rc_corpus(1)
    shutil.copytree(corpus / "export", corpus / "export-again")
    _edit(
        corpus / "export-again" / "run" / "arguments.json",
        lambda d: d["arguments"].update(output_folder="results/elsewhere/export"),
    )
    document, _ = _entry(earlier, target)
    assert [step["step"] for step in document["steps"]].count("export") == 1
    # with nothing to tell them apart, the hash is that of two records and is no link
    _edit(
        corpus / "export-again" / "run" / "arguments.json",
        lambda d: d["arguments"].update(output_folder="results/xs/latent/seed=1/export"),
    )
    assert "2 export records" in _entry(earlier, target)


def test_the_earliest_error_control_reads_no_model_and_has_no_freeze(earlier):
    earlier.trace()
    earlier.rootcause("control/trace-earliest", grain="request")
    table = earlier.root / "imports" / NAME / "classification.toml"
    table.write_text(table.read_text().replace("[arguments]\n", "[arguments]\n" + ROWS, 1))
    settings = {"select": "window", "cap": 500}
    for seed in SEEDS:
        folder = earlier.rc_corpus(seed) / "control-trace-earliest"
        _edit(folder / "rank" / "run" / "results.json", lambda d: d.update(settings, code=None))
        _edit(folder / "rank" / "run" / "arguments.json", lambda d: d["arguments"].update(settings))
        _rehash(folder)
    _targets(
        earlier, "control/trace-earliest", "control-trace-earliest", [_row(".", "target", settings)]
    )
    document, facts = _entry(earlier, earlier.rc_corpus(1) / "control-trace-earliest")
    assert document["freeze"] is None and document["conditions"]["settings"] == settings
    assert "reads" not in document["unscored"] and facts["family"] == rootcause.TRACE_CASE
    # a control that states a probe of a model is not one
    _edit(
        earlier.rc_corpus(1) / "control-trace-earliest" / "rank" / "run" / "results.json",
        lambda d: d.update(runner={}),
    )
    _rehash(earlier.rc_corpus(1) / "control-trace-earliest")
    assert "states a probe of a model" in _entry(
        earlier, earlier.rc_corpus(1) / "control-trace-earliest"
    )


def test_the_per_trace_entries_are_written_and_every_count_is_zero(earlier):
    per_trace(earlier)
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0)
    assert report["not_run_yet"] == [dryrun.ROOT_CAUSE_TABLES]
    # the graph configuration of the fixture, ten at the case level and five per trace
    assert report["configurations"] == 16 and report["entries"] == 25 + 15
    out = earlier.tmp / "out-a"
    assert len(list((out / "record" / "rootcause-trace").rglob("v0-*.json"))) == 5
    block = declared.Block("rootcause-trace", "0.3.0", "xs", "latent", "request", ARM)
    _, stated = declared.current(out, block)
    assert stated["conditions"]["settings"] == PER_TRACE
    # the five held rankings are staged, and scored again where truth is held (seeds 0 to 3)
    saved = report["reported"][dryrun.SAVED_PREDICTIONS]
    # by corpus: two files of each of two floors and of three cells of TRACE, two case-level
    # rankings and one per-trace ranking
    assert saved["by the predecessor"] == 5 * (6 + 2 + 1)
    assert report["checks"]["inventory"]["of"] == 5 * 13
    assert report["checks"]["re-scoring"]["of"] == 4 * 13


def test_a_per_trace_entry_carries_its_score_file_and_names_its_row(earlier):
    folder = per_trace(earlier)
    document, facts = _entry(earlier, folder)
    case_level, _ = _entry(earlier, folder.parent)
    assert document["coordinates"] == {**case_level["coordinates"], "scenario": "rootcause-trace"}
    assert document["conditions"]["settings"] == PER_TRACE
    assert document["freeze"] == case_level["freeze"]
    assert facts["family"] == rootcause.TRACE_AXIS and facts["main_results"] is True
    # the score file is the entry's score, rows that are no run of the arm among them
    landed = json.loads((folder / "score-trace.json").read_text())
    score = document["scores"]["per-trace"]
    assert score["output"] == landed and score["source"]["sha256"] == _sha(
        folder / "score-trace.json"
    )
    assert document["unscored"]["row"] == f"{ARM}/hop0"
    # the arm's other reading is named as what it is, and so is the row the record summarised
    assert document["unscored"]["other_readings"] == {"hop1": f"{ARM}/hop1"}
    assert document["unscored"]["score_record_row"] == f"{ARM}/hop0"
    assert "deprecated" not in document["unscored"]
    # the prediction is the held ranking, under the hash the score record states
    ranking = held_ranking(earlier, 1)
    assert document["predictions"]["per-trace"] == {
        "hash": "sha256:" + _sha(ranking),
        "bytes": ranking.stat().st_size,
        "hashed": "by the predecessor",
    }
    assert facts["held"] == {"per-trace": ranking}
    assert facts["wrote"] == {"per-trace": ranking.relative_to(earlier.held).as_posix()}
    steps = {step["step"]: step for step in document["steps"]}
    assert (steps["test-read"]["command"], steps["score"]["command"]) == (
        "rank-trace",
        "score-trace",
    )
    assert steps["test-read"]["hashes"]["ranking_sha256"] == _sha(ranking)
    assert steps["score"]["hashes"] == {
        "rank_record_sha256": _sha(folder / "rank" / "run" / "results.json"),
        "ranking_trace_sha256": _sha(ranking),
        "score_trace_sha256": _sha(folder / "score-trace.json"),
        "score_trace_traces_sha256": "d" * 64,
    }
    # what the score record says beside the score; where the rank step ran is not carried
    assert document["unscored"]["score"] == {
        "c": 1,
        "max_len": 64,
        "n_cases": 2,
        "n_traces": 7,
        "primary_reading": "hop0",
        "readings": ["hop1", "hop0"],
        "rows_mode": "all",
        "score_trace_traces_file": "score-trace-traces.json",
    }
    assert document["unscored"]["rank"]["readings"] == ["hop1", "hop0"]
    assert dryrun.place_fault(document) is None


def test_a_per_trace_ranking_that_is_not_held_is_not_walked(earlier):
    folder = per_trace(earlier)
    held_ranking(earlier, 1).unlink()
    assert rootcause.NOT_HELD in _entry(earlier, folder)
    report = earlier.dry_run("a")
    assert report["checks"]["not walked"]["count"] == 1
    assert report["checks"]["closure"]["count"] == 0
    # a folder given as a path of the machine the run was on is no held folder
    _edit(
        folder / "rank" / "run" / "arguments.json",
        lambda d: d["arguments"].update(output_folder=str(held_ranking(earlier, 2).parent)),
    )
    _rescore_trace(folder)
    assert rootcause.NOT_HELD in _entry(earlier, folder)


def test_a_held_per_trace_ranking_that_is_not_the_recorded_content_does_not_land(earlier):
    per_trace(earlier)
    held_ranking(earlier, 2).write_text('{"another": "ranking"}')
    report = earlier.dry_run("a")
    assert report["checks"]["inventory"]["count"] == 1
    assert report["checks"]["landing"]["count"] == 1


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda d: d["rows"][f"{ARM}/hop0"]["metrics"].update({"s@1": 0.9}), "metrics in its"),
        (lambda d: d["rows"].pop(f"{ARM}/hop1"), "metrics in its"),
        (lambda d: d["rows"][f"{ARM}/hop0"].update(select="window"), "select of"),
        (lambda d: d["rows"][f"{ARM}/hop0"].update(mode="broadcast"), "holds no row"),
        (lambda d: d.update(other={}), "not a per-trace score file of rows"),
    ],
)
def test_a_per_trace_score_file_that_is_not_its_records_is_not_walked(earlier, change, reason):
    folder = per_trace(earlier)
    _edit(folder / "score-trace.json", change)
    _rescore_trace(folder)
    assert reason in _entry(earlier, folder)


def test_a_per_trace_entry_without_the_row_of_its_target_reading_is_not_walked(earlier):
    folder = per_trace(earlier)

    def without(document):
        document["rows"].pop(f"{ARM}/hop0")

    _edit(folder / "score-trace.json", without)
    _edit(
        folder / "run" / "results.json",
        lambda d: (d["metrics"].pop(f"{ARM}/hop0"), d["rows"].remove(f"{ARM}/hop0")),
    )
    _rescore_trace(folder)
    assert f"holds no row {ARM}/hop0 of its arm" in _entry(earlier, folder)


def test_a_per_trace_entry_names_the_row_its_score_record_summarised(earlier):
    """The first two arms' score records name no primary reading: the earlier scoring step
    summarised the `hop1` row. The entry's number is the `hop0` row all the same, and the
    entry says which row the record's own numbers are from."""
    folder = per_trace(earlier)
    _edit(folder / "run" / "results.json", lambda d: d.pop("primary_reading"))
    document, _ = _entry(earlier, folder)
    assert document["unscored"]["row"] == f"{ARM}/hop0"
    assert document["unscored"]["score_record_row"] == f"{ARM}/hop1"
    assert document["unscored"]["other_readings"] == {"hop1": f"{ARM}/hop1"}
    assert "primary_reading" not in document["unscored"]["score"]
    # a score record whose random level is not that of the row it summarised
    _edit(folder / "run" / "results.json", lambda d: d.update(random={"s@1": 0.9}))
    assert f"not those of the row it summarised, {ARM}/hop1" in _entry(earlier, folder)


def test_a_field_of_a_per_trace_score_record_the_import_does_not_know_stops_it(earlier):
    folder = per_trace(earlier)
    _edit(folder / "run" / "results.json", lambda d: d.update(new_field=1))
    with pytest.raises(entries.ImportRefused, match="new_field"):
        _entry(earlier, folder)


def test_a_per_trace_ranking_scored_again_gives_back_the_rows_of_its_arm(earlier):
    folder = per_trace(earlier)
    document, facts = _entry(earlier, folder)
    # the call: the per-trace scorer, with the bootstrap the entry's own row states
    assert rootcause.call(document, "per-trace", facts["held"]["per-trace"]) == (
        "score_rca_trace",
        {"prediction": "ranking-trace.json", "bootstrap_b": 2000, "bootstrap_seed": 0},
    )
    again = rootcause.landed_score(document, "per-trace")
    assert sorted(again["rows"]) == [f"{ARM}/hop0", f"{ARM}/hop1"]

    def one_differs(document, scored_object, file):
        output = landed_again(document, scored_object, file)
        if scored_object == "per-trace" and document["coordinates"]["seed"] == 2:
            output["rows"][f"{ARM}/hop1"]["metrics"]["s@1"] += 1e-12
        return output

    report = earlier.dry_run("a", rescore=one_differs)
    assert report["checks"]["re-scoring"]["count"] == 1

    def whole_file(document, scored_object, file):
        # a scorer that gave back the rows that are no run of the arm too would differ
        if document["coordinates"]["seed"] == 4:
            return None
        return json.loads(json.dumps(document["scores"][scored_object]["output"]))

    report = earlier.dry_run("b", rescore=whole_file)
    assert report["checks"]["re-scoring"]["count"] == 4


def test_what_a_corpus_must_hold_to_score_a_per_trace_ranking_again(tmp_path):
    (tmp_path / "labels").mkdir()
    (tmp_path / "labels" / "cases.json").write_text("{}")
    assert rootcause.truth_held(tmp_path, "case-level") is True
    assert rootcause.truth_held(tmp_path, "per-trace") is False
    (tmp_path / "labels" / "sequence-labels.parquet").write_text("")
    (tmp_path / "views").mkdir()
    assert rootcause.truth_held(tmp_path, "per-trace") is True
    # an object that no call scores again yet is not asked for anywhere
    assert rootcause.truth_held(tmp_path, "graph") is False
