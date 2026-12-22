"""The import's entries of the service graph (`rootcause-servicegraph`; plan D7).

A method that learns a graph over services for every case: the earlier case-level score step
wrote the graphs beside its ranking and recorded the file's hash, and a later step scored
the file as a service graph at a cut. The cut was chosen on the corpus of seed 0 over a
grid and written to a freeze file, after the method had run on the test corpora and before
any of them was scored with it. `service_graph` adds all of it to a published arm of
`Earlier.rootcause`; each test below breaks one record and reads what the import says.
"""

import json

import pytest
from test_import_entries import (
    NAME,
    ROOTCAUSE,
    SEEDS,
    Earlier,
    _counts,
    _edit,
    _meta,
    _sha,
    _write,
    landed_again,
)

from tbharness.importer import dryrun, entries, referencerows, rootcause, sequence
from tbharness.importer import targets as targeting
from tbharness.record import declared, formats

ENTRY, ARM, SERIES = "rca/g", "rca-g", "all"
GRID = [0.0, 0.1, 0.5]
# The mean F1 of the validation corpus at each cut of the grid: 0.1 is the rule's pick.
VAL_F1 = {"0.0": 0.25, "0.1": 0.5, "0.5": 0.125}
CUT = 0.1
FREEZE = "freezes/2026-10-10-xs-rca-g-graph.json"
RULE = "argmax of the mean directed F1 over the seed-0 cases; ties to the larger tau"
GRAPH = rootcause.GRAPH
ROWS = (
    """score_record = "provenance"
val_read = "provenance"
freezes_dir = "mechanics"
""",
    """[commands."rootcause.graph-axis"]
taus = "cut"
""",
)


def _scoring(earlier, seed, split, cuts, freeze, minute):
    """One scoring of the graph axis on one corpus: the score file and its record."""
    corpus_id = f"xs/latent/seed={seed}"
    series = earlier.rc_corpus(seed) / ARM
    folder = series / f"graph-{split}"
    by_cut = {repr(cut): {"f1": VAL_F1[repr(cut)] + seed / 100} for cut in cuts}
    if split == "val":
        by_cut = {key: {"f1": value} for key, value in VAL_F1.items()}
    score = {
        "arm": ENTRY,
        "axis": "graph",
        "cases": [{"case_id": f"xs_svc-{seed}_crash_0", "by_tau": by_cut, "auroc": 0.5}],
        "corpus_id": corpus_id,
        "floor_topology": {"f1": 1.0},
        "freeze": freeze,
        "mean_over_cases": by_cut,
        "n_cases": 1,
        "n_cases_without_graph": 0,
        "rung": "xs",
        "seed": seed,
        "series": SERIES,
        "split": split,
        "taus": list(cuts),
    }
    _write(folder / "score-service.json", score)
    earlier._run(
        folder,
        "graph-axis",
        {"corpus_dir": f"corpora/instances/{corpus_id}", "split": split, "taus": list(cuts)}
        | {"freeze": "none" if freeze is None else freeze["path"]}
        | {"score_record": f"results/{corpus_id}/{ARM}"}
        | {"output_folder": f"results/{corpus_id}/{ARM}/graph-{split}"},
        {"arm": ENTRY, "corpus_id": corpus_id, "rung": "xs", "series": SERIES, "split": split}
        | {"stage": "graph-axis", "floor_topology": score["floor_topology"]}
        | {"mean_over_cases": by_cut}
        | {"score_record_sha256": _sha(series / "run" / "results.json")}
        | {"score_service_sha256": _sha(folder / "score-service.json")},
        _meta("graph-axis", minute),
    )
    return folder


def service_graph(earlier):
    """A published arm with a service graph: its case-level results on every corpus
    (`Earlier.rootcause`), each with the graph file its score step wrote; a validation
    scoring of seed 0 over a grid, the freeze of the cut and the run that wrote it; and a
    test scoring of seeds 1 to 4 at the frozen cut. Returns the test scoring's folder on
    seed 1."""
    earlier.rootcause(ENTRY)
    with open(earlier.root / "imports" / NAME / targeting.FILE, "a") as handle:
        handle.write(
            'graph = [\n    { folder = "graph-test", is = "target", settings = {} },\n'
            '    { folder = "graph-val", is = "validation", settings = {} },\n]\n'
        )
    table = earlier.root / "imports" / NAME / "classification.toml"
    text = table.read_text().replace("[arguments]\n", "[arguments]\n" + ROWS[0], 1)
    table.write_text(text.replace("[commands]\n", "[commands]\n\n" + ROWS[1], 1))
    for seed in SEEDS:
        series = earlier.rc_corpus(seed) / ARM
        _write(series / "graph.json", {"cases": {f"xs_svc-{seed}_crash_0": {"directed": []}}})
        _edit(
            series / "run" / "results.json",
            lambda d, series=series: d.update(graph_sha256=_sha(series / "graph.json")),
        )
    validation = _scoring(earlier, 0, "val", GRID, None, 40)
    frozen = {
        "arm": ENTRY,
        "at_grid_edge": False,
        "grid": GRID,
        "mean_f1_by_tau": VAL_F1,
        "rule": RULE,
        "rung": "xs",
        "schema": "earlier/graph-freeze@1",
        "series": SERIES,
        "tau": CUT,
        "val_mean_f1": VAL_F1[repr(CUT)],
        "val_read_sha256": _sha(validation / "run" / "results.json"),
        "validation_corpus": "xs/latent/seed=0",
    }
    _write_freeze(earlier, frozen)
    for seed in SEEDS[1:]:
        _scoring(earlier, seed, "test", [CUT], _named(earlier), 42)
    return earlier.rc_corpus(1) / ARM / "graph-test"


def _freeze_file(earlier):
    return earlier.folder / ROOTCAUSE / FREEZE


def _named(earlier):
    cut = json.loads(_freeze_file(earlier).read_text())["tau"]
    return {"path": FREEZE, "sha256": _sha(_freeze_file(earlier)), "tau": cut}


def _write_freeze(earlier, frozen):
    """The freeze file, and the run of seed 0 that wrote it and states its hash."""
    _freeze_file(earlier).parent.mkdir(parents=True, exist_ok=True)
    _freeze_file(earlier).write_text(json.dumps(frozen), encoding="utf-8")
    wrote = f"results/xs/latent/seed=0/{ARM}"
    earlier._run(
        earlier.rc_corpus(0) / ARM / "graph-freeze",
        "graph-freeze",
        {"freezes_dir": "freezes", "val_read": f"{wrote}/graph-val"}
        | {"output_folder": f"{wrote}/graph-freeze"},
        {"freeze": FREEZE, "freeze_sha256": _sha(_freeze_file(earlier)), "rung": "xs"}
        | {"series": SERIES, "stage": "graph-freeze", "tau": frozen["tau"]}
        | {"val_mean_f1": frozen["val_mean_f1"]},
        _meta("graph-freeze", 41),
    )


def _refreeze(earlier, change):
    """Change the freeze file, and make the freeze run and the test scorings name it again,
    each scored at the cut the changed file states."""
    frozen = json.loads(_freeze_file(earlier).read_text())
    change(frozen)
    _write_freeze(earlier, frozen)
    cut = frozen["tau"]
    by_cut = {repr(cut): {"f1": 0.25}}
    for seed in SEEDS[1:]:
        folder = earlier.rc_corpus(seed) / ARM / "graph-test"
        _edit(
            folder / "score-service.json",
            lambda d: d.update(freeze=_named(earlier), taus=[cut], mean_over_cases=by_cut),
        )
        _edit(folder / "run" / "arguments.json", lambda d: d["arguments"].update(taus=[cut]))
        _edit(folder / "run" / "results.json", lambda d: d.update(mean_over_cases=by_cut))
        _restate(folder)


def _restate(folder):
    """Make a scoring's record state the hash of its score file again."""
    _edit(
        folder / "run" / "results.json",
        lambda d: d.update(score_service_sha256=_sha(folder / "score-service.json")),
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


def test_the_service_graph_entries_are_written_and_every_count_is_zero(earlier):
    service_graph(earlier)
    report = earlier.dry_run("a")
    # the deployment topology's row is computed again from truth on the four corpora whose
    # truth is held, and seed 4's is counted as not computed
    not_computed = referencerows.NOT_COMPUTED
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | {not_computed: 1}
    assert report["checks"][referencerows.RESCORING] == {"count": 0, "of": 4, "examples": []}
    assert report["checks"][not_computed]["examples"] == [
        "rootcause-servicegraph · 0.3.0 · xs · latent · seed 4: floor/topology: "
        "the corpus's truth is not held"
    ]
    assert report["not_run_yet"] == [] and report["passes"] is False
    # five at the case level, four test scorings and one validation scoring
    assert report["configurations"] == 10 and report["entries"] == 10 + 5 + 4
    assert report["checks"]["not walked"]["of"] == 10 + 5 + 4
    assert report["checks"]["shared reads"] == {"count": 0, "of": 4, "examples": []}
    out = earlier.tmp / "out-a"
    landed = sorted((out / "record" / "rootcause-servicegraph").rglob("v0-*.json"))
    assert len(landed) == 4
    entry = formats.read(json.loads(landed[0].read_text()), "the entry")
    assert entry.freeze["cut"] == {"rule": RULE, "value": CUT, "applied_by": "score"}
    # the validation scoring is listed, with its reason, and is no fault
    listed = json.loads((out / dryrun.NOT_IMPORTED).read_text())["not_imported"]
    assert (rootcause.VALIDATION_SCORING, 1) in [(i["reason"], i["count"]) for i in listed]
    # a cell of four seeds is exploratory: it declares no benchmarking conditions, so it
    # has no row in a comparison table, and the dry run says so (owner's ruling,
    # 2026-12-17). Its case-level entry, with five seeds, declares its own
    block = declared.Block("rootcause-servicegraph", "0.3.0", "xs", "latent", "time-series", ENTRY)
    assert declared.current(out, block) is None
    other = declared.Block("rootcause-case", "0.3.0", "xs", "latent", "time-series", ENTRY)
    assert declared.current(out, other)[1]["conditions"]["grain"] == "time-series"
    assert not (out / "record" / "_declared" / "rootcause-servicegraph").exists()
    assert report["reported"][dryrun.FEWER_SEEDS] == {
        "cells": 1,
        "examples": [f"rootcause-servicegraph: xs/latent: {ENTRY}/time-series: 4 seeds"],
    }


def test_a_service_graph_entry_is_built_on_the_case_level_entry_of_its_series(earlier):
    folder = service_graph(earlier)
    document, facts = _entry(earlier, folder)
    home, home_facts = _entry(earlier, folder.parent)
    assert document["coordinates"] == {**home["coordinates"], "scenario": "rootcause-servicegraph"}
    assert document["conditions"] == home["conditions"]
    assert document["test_read_started"] == home["test_read_started"]
    assert sequence.read_of(facts) == sequence.read_of(home_facts)
    assert facts["shares"] == {"scenario": "rootcause-case", "adds": []}
    assert facts["family"] == rootcause.SERVICE_GRAPH and facts["main_results"] is True
    # the steps: the validation corpus's, the freeze, and its own; the export and the test
    # read in the case-level entry's words, and that entry's score step under another name
    assert [(step["step"], step["command"]) for step in document["steps"]] == [
        ("validation-export", "export"),
        ("export", "export"),
        ("validation-read", "rank"),
        ("test-read", "rank"),
        ("validation-case-level-score", "score-rca"),
        ("case-level-score", "score-rca"),
        ("validation-scoring", "graph-axis"),
        ("freeze", "graph-freeze"),
        ("score", "graph-axis"),
    ]
    steps = {step["step"]: step for step in document["steps"]}
    shared = {step["step"]: step for step in home["steps"]}
    assert steps["export"] == shared["export"] and steps["test-read"] == shared["test-read"]
    assert steps["case-level-score"] == {**shared["score"], "step": "case-level-score"}
    assert steps["case-level-score"]["hashes"]["graph_sha256"] == _sha(folder.parent / "graph.json")
    validation = earlier.rc_corpus(0) / ARM / "graph-val"
    assert steps["freeze"]["hashes"] == {
        "freeze_sha256": _sha(_freeze_file(earlier)),
        "val_read_sha256": _sha(validation / "run" / "results.json"),
    }
    assert steps["score"]["hashes"] == {
        "freeze_sha256": _sha(_freeze_file(earlier)),
        "score_record_sha256": _sha(folder.parent / "run" / "results.json"),
        "score_service_sha256": _sha(folder / "score-service.json"),
    }
    # the freeze: the file the score file names, at the end of the run that wrote it, with
    # a cut that the score step applied
    assert document["freeze"] == {
        "path": FREEZE,
        "commit": "8" * 40,
        "time": "2026-10-10T02:41:30Z",
        "cut": {"rule": RULE, "value": CUT, "applied_by": "score"},
        "chosen": {},
        "validation_settings": {},
    }
    assert document["freeze"]["time"] > document["test_read_started"]
    assert document["freeze"]["time"] < steps["score"]["started"]
    # the prediction is the tracked graph file, under the hash the case-level step recorded
    graph = folder.parent / "graph.json"
    assert document["predictions"] == {
        GRAPH: {
            "hash": "sha256:" + _sha(graph),
            "bytes": graph.stat().st_size,
            "hashed": "by the predecessor",
        }
    }
    assert facts["held"] == {GRAPH: graph}
    score = document["scores"][GRAPH]
    assert score["output"] == json.loads((folder / "score-service.json").read_text())
    assert score["source"]["sha256"] == _sha(folder / "score-service.json")
    # what the freeze file says beside the cut, the corpus it was chosen on, and the label
    assert document["unscored"]["freeze"] == {
        "at_grid_edge": False,
        "grid": GRID,
        "mean_f1_by_tau": VAL_F1,
        "schema": "earlier/graph-freeze@1",
        "val_mean_f1": 0.5,
        "validation_corpus": "xs/latent/seed=0",
    }
    assert document["unscored"]["cut_chosen_on"] == {"corpus": "xs/latent/seed=0", "split": "val"}
    assert document["unscored"]["exploratory"] == rootcause.EXPLORATORY
    assert document["unscored"]["rank"] == home["unscored"]["rank"]
    # the time spent: both corpora's export, rank and case-level score, and the three steps
    # of the graph axis
    assert document["budget"]["actual"] == {"amount": 9 * 30.0, "unit": "seconds"}
    paths = [record["path"] for record in document["imported_from"]["records"]]
    assert not any(path.endswith("/score-rca.json") for path in paths)
    assert any(path.endswith(FREEZE) for path in paths)
    assert dryrun.place_fault(document) is None


def test_a_validation_scoring_is_listed_and_is_no_entry(earlier):
    service_graph(earlier)
    validation = earlier.rc_corpus(0) / ARM / "graph-val"
    assert _entry(earlier, validation) == rootcause.VALIDATION_SCORING
    # a scoring the table lists as one, and that is none, is not walked
    _edit(validation / "score-service.json", lambda d: d.update(freeze={"path": "x"}))
    _restate(validation)
    assert "listed as a validation scoring, and is none" in _entry(earlier, validation)


def test_a_freeze_later_than_the_score_step_that_applied_its_cut_is_counted(earlier):
    """Owner's ruling, 2026-12-09: the freeze of a cut the score step applies is earlier than
    that score step. The fixture's freeze run ends at 02:41:30 and its scorings start at
    02:42:00; the method's run on the test corpus started at 02:31:00."""
    folder = service_graph(earlier)
    report = earlier.dry_run("a")
    assert report["checks"]["timing"]["count"] == 0
    _edit(
        earlier.rc_corpus(0) / ARM / "graph-freeze" / "run" / "run_meta.json",
        lambda d: d.update(finished="2026-10-10T02:42:00Z"),
    )
    report = earlier.dry_run("b")
    assert report["checks"]["timing"]["count"] == 4
    assert report["checks"]["landing"]["count"] == 4
    assert "the score step that applied its cut" in report["checks"]["landing"]["examples"][0]
    assert folder.relative_to(earlier.folder).as_posix() in report["checks"]["timing"]["examples"]


def _another_graph(earlier, folder):
    (folder.parent / "graph.json").write_text('{"cases": {}}')


def _no_freeze_run(earlier, folder):
    _edit(
        earlier.rc_corpus(0) / ARM / "graph-freeze" / "run" / "results.json",
        lambda d: d.update(freeze_sha256="0" * 64),
    )


def _another_case_level_record(earlier, folder):
    _edit(folder / "run" / "results.json", lambda d: d.update(score_record_sha256="0" * 64))


def _scored_at_another_cut(earlier, folder):
    _edit(folder / "score-service.json", lambda d: d.update(taus=[0.5]))
    _restate(folder)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (_another_graph, "the hash of the graph file"),
        (_no_freeze_run, "0 graph-freeze records of xs/latent/seed=0 state the hash"),
        (_another_case_level_record, "0 score-rca records of the corpus have the hash"),
        (_scored_at_another_cut, "the cut it was scored at"),
    ],
)
def test_a_service_graph_whose_records_do_not_link_is_not_walked(earlier, change, reason):
    folder = service_graph(earlier)
    change(earlier, folder)
    assert reason in _entry(earlier, folder)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda d: d.update(tau=0.5, val_mean_f1=0.125), "the cut its freeze's rule picks"),
        (lambda d: d["mean_f1_by_tau"].update({"0.1": 0.75}), "the validation numbers its freeze"),
        (lambda d: d.update(validation_corpus="xs/latent/seed=1"), "its cut was chosen on"),
        (lambda d: d.update(val_read_sha256="0" * 64), "0 graph-axis records of the corpus"),
        (lambda d: d.update(series="another"), "series of its freeze"),
    ],
)
def test_a_freeze_that_is_not_what_its_records_say_is_not_walked(earlier, change, reason):
    folder = service_graph(earlier)
    _refreeze(earlier, change)
    assert reason in _entry(earlier, folder)


def test_a_field_of_a_freeze_file_the_import_does_not_know_stops_it(earlier):
    folder = service_graph(earlier)
    _refreeze(earlier, lambda d: d.update(new_field=1))
    with pytest.raises(entries.ImportRefused, match="new_field"):
        _entry(earlier, folder)


def test_a_service_graph_with_no_case_level_entry_of_its_series_is_not_walked(earlier):
    """The entry is built on the case-level entry of its series. Where that one is not
    written, this one is not either."""
    folder = service_graph(earlier)
    # the case-level score names a rank record that is not the corpus's
    _edit(folder.parent / "run" / "results.json", lambda d: d.update(rank_record_sha256="0" * 64))
    _edit(
        folder / "run" / "results.json",
        lambda d: d.update(score_record_sha256=_sha(folder.parent / "run" / "results.json")),
    )
    assert "the case-level entry of" in _entry(earlier, folder)
    assert "is not written" in _entry(earlier, folder)


def test_a_service_graph_is_scored_again_at_its_cut(earlier):
    folder = service_graph(earlier)
    document, facts = _entry(earlier, folder)
    assert rootcause.call(document, GRAPH, facts["held"][GRAPH]) == (
        "score_service_graphs",
        {"prediction": "graph.json", "cuts": [CUT]},
    )
    # the graphs give back each case's numbers and their mean: not what names the scoring,
    # and not the row the scorer computed with no prediction
    landed = json.loads((folder / "score-service.json").read_text())
    assert rootcause.landed_score(document, GRAPH) == {
        name: landed[name]
        for name in ("cases", "mean_over_cases", "n_cases", "n_cases_without_graph")
    }
    # a host scores it again where it holds the labelled cases and the service view
    truth = earlier.tmp / "truth"
    for name in ("labels/cases.json", "instantiation.json", "graphs/alphabet.json"):
        assert rootcause.truth_held(truth, GRAPH) is False
        (truth / name).parent.mkdir(parents=True, exist_ok=True)
        (truth / name).write_text("{}")
    (truth / "graphs" / "views").mkdir()
    (truth / "graphs" / "views" / "service.json").write_text("{}")
    assert rootcause.truth_held(truth, GRAPH) is True


def test_a_service_graph_that_does_not_re_score_to_its_landed_score_is_counted(earlier):
    service_graph(earlier)

    def one_differs(document, scored_object, file):
        output = landed_again(document, scored_object, file)
        if scored_object == GRAPH and document["coordinates"]["seed"] == 2:
            output["n_cases_without_graph"] += 1
        return output

    report = earlier.dry_run("a", one_differs)
    assert report["checks"]["re-scoring"]["count"] == 1
    # the floors' 16 files, the case-level rankings of seeds 0 to 3, the graphs of 1 to 3
    assert report["checks"]["re-scoring"]["of"] == 16 + 4 + 3
