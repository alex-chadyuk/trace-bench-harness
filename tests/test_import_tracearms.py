"""The import's root-cause writer, for the arms that read traces at the case level (plan D7).

`trace_arm` turns a published arm of the fixture of `test_import_entries` into a
sample-graph arm: its rank record states the probe of a structure cell's model, the hash of
that cell's freeze file, and its settings; a second configuration subtracts the ranking
before the fault, which it names by hash. Each test breaks one link and reads what the
import says.
"""

import json
import shutil

import pytest
from test_import_entries import CORE, MODEL_SHA, NAME, SEEDS, Earlier, _counts, _edit, _sha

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


def _targets(earlier, name, arm, rows):
    path = earlier.root / "imports" / NAME / targeting.FILE
    text = path.read_text()
    head = f'name = "{name}"\narm = "{arm}"\ngrain = "request"\n'
    old = head + 'case = [{ folder = ".", is = "target", settings = {} }]\n'
    assert old in text
    path.write_text(text.replace(old, head + "case = [\n" + "".join(rows) + "]\n"))


def _row(folder, role, settings):
    stated = ", ".join(f"{name} = {json.dumps(value)}" for name, value in settings.items())
    return f'    {{ folder = "{folder}", is = "{role}", settings = {{ {stated} }} }},\n'


def trace_arm(earlier):
    """A sample-graph arm on every corpus: its target configuration, and one that subtracts
    the ranking before the fault. Returns the folders of the two on seed 1."""
    earlier.reference()
    earlier.rootcause(ARM, grain="request")
    table = earlier.root / "imports" / NAME / "classification.toml"
    table.write_text(table.read_text().replace("[arguments]\n", "[arguments]\n" + ROWS, 1))
    for seed in SEEDS:
        folder = earlier.rc_corpus(seed) / FOLDER
        freeze = earlier.ref_freeze(seed)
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
    _targets(earlier, ARM, FOLDER, rows)
    return earlier.rc_corpus(1) / FOLDER, earlier.rc_corpus(1) / FOLDER / "hop0-subpre"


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
    assert read["hashes"]["freeze_sha256"] == _sha(earlier.ref_freeze(1))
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
    earlier.reference()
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
