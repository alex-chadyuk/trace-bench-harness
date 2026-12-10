"""The import's per-sequence entry writer (plan D7; owner's rulings, 2026-12-07).

`sequence_scores` adds to the exported tag of `test_import_entries`, on every corpus, what
the earlier harness landed under the counterfactual truth rule: a truth-building run, the
per-sequence score of TRACE's cell, and the floors laid over that cell's
read. Each test breaks one thing and reads what the import says.
"""

import copy
import hashlib
import json

import pytest
from test_import_entries import (
    ARMS,
    CORE,
    CUTS,
    MODEL_SHA,
    NAME,
    SEEDS,
    STRUCTURE,
    Earlier,
    _counts,
    _meta,
)

from tbharness import summary
from tbharness.importer import dryrun, entries, sequence
from tbharness.record import declared, formats

RULE = sequence.RULE
OBJECT = sequence.OBJECT
MAIN_CELL = f"{CORE}/frozen"
TRUTH = "truth-forced-ok-counterfactual/request"
TRUTH_FILE = "seqtruth-forced-ok-counterfactual-request.json"
# What a score run copied from its truth-building run: the replay's counts, and three under
# the earlier harness's first rule, which is deprecated.
REPLAY_COUNTS = {
    "candidates": 7,
    "sequences": 9,
    "sequences_with_candidates": 5,
    "sequences_with_truth": 4,
    "sequences_without_candidates_fully_healthy": 3,
    "sequences_without_candidates_other": 1,
    "truth_directed": 3,
}
FIRST_RULE_COUNTS = {
    "candidates_landed": 20,
    "sequences_with_candidates_landed": 8,
    "truth_directed_landed": 11,
}
ROWS = (
    """floor_cell = "entry"
reference_cell = "entry"
row = "setting"
rule = "scoring"
shards = "scoring"
null_forcing_ops = "scoring"
floor_read = "provenance"
reference_seqscore = "provenance"
truth_file = "provenance"
read_dir = "mechanics"
""",
    """[commands."structure.seqscore"]
max_lag = "scoring"

[commands."structure.floorseq"]
max_lag = "scoring"

[commands."structure.truthbuild"]
max_lag = "scoring"
""",
)


def _output(seed, cell, tau, **more):
    return {
        "axis": OBJECT,
        "c": 1,
        "cell": cell,
        "corpus_id": f"xs/latent/seed={seed}",
        "grain": "request",
        "dropped_candidates": {"ok_target": 2, "same_request": 1},
        "max_lag": 63,
        "n_links_lost": 0,
        "n_scoreable": 4,
        "n_sequences": 9,
        "n_unscoreable": 5,
        "pooled": {"directed": {"f1": 0.5 + seed / 100}},
        "rule": RULE,
        "split": "test",
        "tau": tau,
        **more,
    }


class Sequences:
    """The per-sequence records of the fixture, over an `Earlier` with its TRACE family."""

    def __init__(self, earlier):
        self.earlier = earlier
        earlier.trace()
        table = earlier.root / "imports" / NAME / "classification.toml"
        text = table.read_text()
        text = text.replace("[arguments]\n", "[arguments]\n" + ROWS[0], 1)
        table.write_text(text.replace("[commands]\n", "[commands]\n\n" + ROWS[1], 1))
        for seed in SEEDS:
            self._corpus(seed)
        self._table()

    def table(self):
        return self.earlier.folder / STRUCTURE / "tables" / "xs-latent-perseq" / "perseq.json"

    def _table(self):
        """The earlier per-sequence table of the rule: a row for each floor and the row it
        was laid over, with the floor's numbers and the reference cell's."""

        def stated(folders):
            values = [
                json.loads((folder / "seqscore.json").read_text())["pooled"]["directed"]["f1"]
                for folder in folders
            ]
            found = {"pooled.directed.f1": {"values": values, **summary.five_seed_summary(values)}}
            return found

        cell = f"{MAIN_CELL}/request"
        rows = [
            {
                "floor_cell": f"{arm}/none/frozen/request",
                "reference_cell": cell,
                "row": row,
                "seeds": list(SEEDS),
                "tau": [CUTS[arm]] * len(SEEDS),
                "floor": stated([self.floor(seed, arm, row) for seed in SEEDS]),
                "reference": stated([self.main_cell(seed) for seed in SEEDS]),
                "paired": {"pooled.directed.f1": {"pvalue": 0.5}},
            }
            for arm, row in ((ARMS[0], "broadcast"), (ARMS[0], "adjacent"), (ARMS[1], "broadcast"))
        ]
        self.table().parent.mkdir(parents=True)
        self.table().write_text(json.dumps({"tables": rows}), encoding="utf-8")
        self.earlier._run(
            self.table().parent,
            "floorseqtable",
            {"results_dir": "results", "rung": "xs", "variant": "latent", "rule": RULE},
            {"tables": "perseq.json"},
            _meta("floorseqtable", 30),
        )

    def results(self, seed):
        return f"results/xs/latent/seed={seed}"

    def main_cell(self, seed):
        return self.earlier.corpus(seed) / MAIN_CELL / "request" / f"seqscore-{RULE}"

    def floor(self, seed, arm, row):
        return self.earlier.cell(seed, arm) / f"seqscore-{row}-on-trace-core-{RULE}"

    def truth(self, seed):
        return self.earlier.corpus(seed) / TRUTH

    def _corpus(self, seed):
        earlier = self.earlier
        instance = f"corpora/instances/xs/latent/seed={seed}"
        wrote = self.results(seed)
        truth_file = f"{wrote}/{TRUTH}/{TRUTH_FILE}"
        read = earlier.trace_work(seed, "discover-request-core")
        earlier._run(
            self.truth(seed),
            "truthbuild",
            {"corpus": instance, "max_lag": 63, "null_forcing_ops": 10, "shards": "auto"}
            | {"run_dir": read, "output_folder": f"{wrote}/{TRUTH}"},
            {"c": 1, "corpus_id": f"xs/latent/seed={seed}", "grain": "request", "max_lag": 63}
            | {"rule": RULE, "split": "test", "truth_file": TRUTH_FILE, "read": "the-read"}
            | {"counts": REPLAY_COUNTS | FIRST_RULE_COUNTS}
            | {"old_against_new": {"landed_kept": 1}},
            _meta("truthbuild", 20),
        )
        cell = f"{MAIN_CELL}/request"
        scored = f"{wrote}/{cell}/seqscore-{RULE}"
        counts = {"truth_counts": REPLAY_COUNTS | FIRST_RULE_COUNTS}
        _write(self.main_cell(seed), _output(seed, cell, 0.07, model_sha256=MODEL_SHA, **counts))
        earlier._run(
            self.main_cell(seed),
            "seqscore",
            {"cell": cell, "corpus": instance, "max_lag": 63, "rule": RULE, "run_dir": read}
            | {"truth_file": truth_file, "output_folder": scored},
            {"cell": cell, "n_scoreable": 4, "pooled_directed_f1": 0.5, "seqscore": "seqscore.json"}
            | {"scoreable_fraction": 0.4},
            _meta("seqscore", 21),
        )
        for arm in ARMS:
            for row in ("broadcast", "adjacent") if arm == ARMS[0] else ("broadcast",):
                floor_cell = f"{arm}/none/frozen/request"
                more = {"model_sha256": "none", "reference_cell": cell, "row": row}
                more |= {"reference_model_sha256": MODEL_SHA}
                more |= {"reference_read": "discover-request-core"}
                _write(self.floor(seed, arm, row), _output(seed, floor_cell, CUTS[arm], **more))
                earlier._run(
                    self.floor(seed, arm, row),
                    "floorseq",
                    {"corpus": instance, "floor_cell": floor_cell, "max_lag": 63, "rule": RULE}
                    | {"floor_read": f"{wrote}/test-read/floors-request", "row": row}
                    | {"read_dir": f"input/copy-s{seed}/discover-request-core"}
                    | {"reference_cell": cell, "reference_seqscore": f"{scored}/seqscore.json"}
                    | {"truth_file": truth_file}
                    | {"output_folder": f"{wrote}/{floor_cell}/{self.floor(seed, arm, row).name}"},
                    {"cell": floor_cell, "n_scoreable": 4, "pooled_directed_f1": 0.4}
                    | {"reference_cell": cell, "row": row, "seqscore": "seqscore.json"},
                    _meta("floorseq", 22),
                )

    def written(self):
        importing = self.earlier.importing()
        return importing, dryrun._build(importing)

    def entry(self, folder):
        _, (written, reasons) = self.written()
        cell = folder.relative_to(self.earlier.folder).as_posix()
        found = [(d, f) for d, f in written if f["cell"] == cell]
        return found[0] if found else reasons[cell]


def _write(folder, document):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "seqscore.json").write_text(json.dumps(document), encoding="utf-8")


def _edit(path, change):
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document), encoding="utf-8")


@pytest.fixture
def sequences(tmp_path):
    return Sequences(Earlier(tmp_path))


def test_the_per_sequence_entries_are_written_and_every_count_is_zero(sequences):
    report = sequences.earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0)
    assert report["not_run_yet"] == [] and report["passes"] is True
    # three rows, each the floor's number and its cut, and the reference's number
    assert report["checks"]["table parity per sequence"]["of"] == 3 * 3
    assert (report["cells"], report["per_sequence_scores"]) == (26, 20)
    assert report["entries"] == 25 + 20
    assert report["checks"]["shared reads"] == {"count": 0, "of": 20, "examples": []}
    out = sequences.earlier.tmp / "out-a"
    landed = sorted((out / "record" / sequence.SCENARIO).rglob("v0-*.json"))
    assert len(landed) == 20
    entry = formats.read(json.loads(landed[0].read_text()), "the entry")
    assert entry.predictions[OBJECT] == {"held": False, "reason": sequence.NOT_HELD}
    # one declaration a roster entry and block: the target row alone
    blocks = sorted(
        path.parent.name
        for path in (out / "record" / "_declared" / sequence.SCENARIO).rglob("*.json")
    )
    assert blocks == ["floor__bigram__none__frozen", "floor__topology__none__frozen"] + [
        "trace__core__fixed__frozen"
    ]
    listed = json.loads((out / dryrun.NOT_IMPORTED).read_text())["not_imported"]
    assert all(sequence.RULE not in item["reason"] for item in listed)
    assert report["checks"]["deprecated fields"] == {"count": 0, "of": 25 + 20, "examples": []}


def test_an_entry_of_trace_states_its_cells_test_read_in_the_same_words(sequences):
    document, facts = sequences.entry(sequences.main_cell(1))
    home, home_facts = entries.entry(
        sequences.earlier.importing(), sequences.earlier.corpus(1) / MAIN_CELL / "request"
    )
    assert document["coordinates"] == {**home["coordinates"], "scenario": "structure-sequence"}
    assert document["conditions"] == home["conditions"]
    assert document["freeze"] == home["freeze"]
    assert sequence.read_of(facts) == sequence.read_of(home_facts)
    shared = [step for step in home["steps"] if step["step"] != "score"]
    assert all(step in document["steps"] for step in shared)
    assert [step["command"] for step in document["steps"]][-2:] == ["truthbuild", "seqscore"]
    assert document["unscored"]["cut_chosen_in"] == "structure-population"
    # no count under the first rule, or that compares its truth with this one, is carried
    assert document["unscored"]["truth"] == {"c": 1, "max_lag": 63, "read": "the-read"} | {
        "rule": RULE
    }
    assert list(document["scores"]) == [OBJECT]
    paths = [record["path"] for record in document["imported_from"]["records"]]
    assert not any(path.endswith(("/score.json", "/score-ranking.json")) for path in paths)
    assert facts["main_results"] is True and facts["shares"]["adds"] == []


def test_a_score_file_is_carried_but_for_the_fields_named_as_deprecated(sequences):
    folder = sequences.main_cell(1)
    document, _ = sequences.entry(folder)
    landed = json.loads((folder / "seqscore.json").read_text())
    score = document["scores"][OBJECT]
    # the three counts under the first rule and its counter are gone, and nothing else is
    assert score["output"]["truth_counts"] == REPLAY_COUNTS
    assert "n_links_lost" not in score["output"] and landed["n_links_lost"] == 0
    put_back = {"truth_counts": REPLAY_COUNTS | FIRST_RULE_COUNTS, "n_links_lost": 0}
    assert {**score["output"], **put_back} == landed
    # what the replay itself left unscored stays (owner's ruling, 2026-12-09)
    assert score["output"]["dropped_candidates"] == landed["dropped_candidates"]
    # each is listed by name, with the reason, in the unscored block
    links_lost = {"field": "n_links_lost", "reason": sequence.LINKS_LOST_DEPRECATED}
    assert document["unscored"]["deprecated"] == {
        OBJECT: [links_lost]
        + [
            {"field": f"truth_counts.{name}", "reason": sequence.FIRST_RULE_DEPRECATED}
            for name in sorted(FIRST_RULE_COUNTS)
        ]
    }
    # and the entry still states the hash of the file as it landed
    assert (
        score["source"]["sha256"]
        == hashlib.sha256((folder / "seqscore.json").read_bytes()).hexdigest()
    )
    # a floor's score file holds the counter and no count of the first rule
    floor, _ = sequences.entry(sequences.floor(1, ARMS[0], "broadcast"))
    assert floor["unscored"]["deprecated"] == {OBJECT: [links_lost]}
    floor_landed = json.loads(
        (sequences.floor(1, ARMS[0], "broadcast") / "seqscore.json").read_text()
    )
    assert {**floor["scores"][OBJECT]["output"], "n_links_lost": 0} == floor_landed
    assert "dropped_candidates" in floor["scores"][OBJECT]["output"]


def test_a_truth_count_the_import_does_not_know_stops_it(sequences):
    _edit(
        sequences.main_cell(0) / "seqscore.json",
        lambda d: d["truth_counts"].update(truth_adjacent_landed=2),
    )
    with pytest.raises(entries.ImportRefused, match="truth_adjacent_landed"):
        sequences.written()


def test_an_entry_that_holds_a_deprecated_field_is_counted(sequences):
    _, (written, _) = sequences.written()
    assert sequence.deprecated_faults(written) == []
    document, facts = next((d, f) for d, f in written if "shares" in f)
    document["unscored"]["truth"]["old_against_new"] = {"landed_kept": 1}
    document["scores"][OBJECT]["output"]["nested"] = [{"candidates_landed": 3}]
    (fault,) = sequence.deprecated_faults(written)
    assert fault == f"{facts['cell']}: holds candidates_landed, old_against_new"
    # the first rule's counter is such a field too, in a floor's entry as in TRACE's
    floor, floor_facts = next(
        (d, f) for d, f in written if f.get("shares", {}).get("adds") and f is not facts
    )
    floor["scores"][OBJECT]["output"]["n_links_lost"] = 0
    assert f"{floor_facts['cell']}: holds n_links_lost" in sequence.deprecated_faults(written)


def test_a_deprecated_field_the_file_does_not_hold_is_not_listed():
    output = {"a": {"b": 1, "c": 2}, "d": 3}
    carried, listed = entries.without_deprecated(output, {"a.b": "why", "a.x": "why", "e.f": "why"})
    assert carried == {"a": {"c": 2}, "d": 3} and listed == [{"field": "a.b", "reason": "why"}]
    assert output == {"a": {"b": 1, "c": 2}, "d": 3}


def test_a_floor_states_the_read_it_was_laid_over_and_its_row_is_a_setting(sequences):
    document, facts = sequences.entry(sequences.floor(1, ARMS[0], "adjacent"))
    target, target_facts = sequences.entry(sequences.floor(1, ARMS[0], "broadcast"))
    assert document["conditions"]["settings"]["row"] == "adjacent"
    assert target["conditions"]["settings"]["row"] == "broadcast"
    assert document["conditions_digest"] != target["conditions_digest"]
    # the target row sets the benchmarking conditions; the other is in no comparison table
    assert (target_facts["main_results"], facts["main_results"]) == (True, False)
    assert facts["results"] == "results: adjacent" and target_facts["results"] == "results"
    (laid_over,) = [step for step in document["steps"] if step["step"] == "reference-read"]
    assert laid_over["command"] == "discover" and laid_over["hashes"] == {"model_sha256": MODEL_SHA}
    assert document["unscored"]["laid_over"]["cell"] == f"{MAIN_CELL}/request"
    assert facts["shares"] == {"scenario": "structure-population", "adds": ["row"]}
    block = declared.Block(
        "structure-sequence", "0.3.0", "xs", "latent", "request", ARMS[0] + "/none/frozen"
    )
    sequences.earlier.dry_run("b")
    _, stated = declared.current(sequences.earlier.tmp / "out-b", block)
    assert stated["conditions"]["settings"]["row"] == "broadcast"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda d: d.update(tau=0.5), "its cut"),
        (lambda d: d.update(grain="session"), "grain"),
        (lambda d: d.update(model_sha256="f" * 64), "the model"),
    ],
)
def test_a_score_that_disagrees_with_its_cells_entry_is_not_walked(sequences, change, reason):
    _edit(sequences.main_cell(1) / "seqscore.json", change)
    assert reason in sequences.entry(sequences.main_cell(1))
    report = sequences.earlier.dry_run("c")
    # the reference's score is not walked, and neither are the three floors laid over it
    assert report["checks"]["not walked"]["count"] == 4
    assert report["checks"]["closure"]["count"] == 0


def test_a_floor_that_names_another_floor_read_is_not_walked(sequences):
    folder = sequences.floor(2, ARMS[1], "broadcast")
    _edit(
        folder / "run" / "arguments.json", lambda d: d["arguments"].update(floor_read="results/x")
    )
    assert "the floor read it names" in sequences.entry(folder)


def test_a_field_the_import_does_not_know_stops_it(sequences):
    _edit(sequences.truth(0) / "run" / "results.json", lambda d: d.update(new_field=1))
    with pytest.raises(entries.ImportRefused, match="new_field"):
        sequences.written()


def test_a_truth_file_no_run_wrote_is_not_walked(sequences):
    folder = sequences.main_cell(3)
    _edit(
        folder / "run" / "arguments.json",
        lambda d: d["arguments"].update(truth_file="out/elsewhere/truth.json"),
    )
    assert "the truth: 0 run records" in sequences.entry(folder)


def test_shared_reads_counts_an_entry_without_its_one_counterpart(sequences):
    _, (written, _) = sequences.written()
    assert sequence.shared_read_faults(written) == ([], 20)
    # the cell's own entry is gone: nothing states the read in the other scenario
    cell = sequences.main_cell(1).parent.relative_to(sequences.earlier.folder).as_posix()
    without = [(d, f) for d, f in written if f["cell"] != cell]
    faults, shared = sequence.shared_read_faults(without)
    assert shared == 20 and len(faults) == 1 and "0 entries of structure-population" in faults[0]
    # conditions that differ by more than the setting the scenario adds
    changed = copy.deepcopy([(d, {k: v for k, v in f.items() if k != "walk"}) for d, f in written])
    for (document, facts), (_, original) in zip(changed, written, strict=True):
        facts["walk"] = original["walk"]
        if "shares" in facts and document["coordinates"]["seed"] == 2:
            document["conditions"]["settings"]["max_len"] = 1
    faults, _ = sequence.shared_read_faults(changed)
    assert len(faults) == 4 and all("its conditions are not those" in fault for fault in faults)
    # a step of the shared walk in other words
    changed = copy.deepcopy([(d, {k: v for k, v in f.items() if k != "walk"}) for d, f in written])
    for (document, facts), (_, original) in zip(changed, written, strict=True):
        facts["walk"] = original["walk"]
        if "shares" in facts and document["coordinates"]["seed"] == 3:
            for step in document["steps"]:
                if step["step"] == "test-read":
                    step["started"] = "2026-01-01T00:00:00Z"
    faults, _ = sequence.shared_read_faults(changed)
    assert len(faults) == 4 and all("['test-read']" in fault for fault in faults)


def test_a_per_sequence_table_number_the_entries_do_not_give_back_is_counted(sequences):
    def change(table):
        table["tables"][0]["floor"]["pooled.directed.f1"]["values"][2] += 1e-12
        table["tables"][1]["tau"][0] = 0.5
        table["tables"][2]["reference"]["pooled.directed.f1"]["mean"] = 0.0

    _edit(sequences.table(), change)
    report = sequences.earlier.dry_run("t")
    found = report["checks"]["table parity per sequence"]
    assert found["count"] == 3 and found["of"] == 9
    assert any(example.endswith("(adjacent): the cut") for example in found["examples"])


def test_a_per_sequence_entry_in_no_table_row_is_counted(sequences):
    _edit(sequences.table(), lambda table: table["tables"].pop(1))
    report = sequences.earlier.dry_run("u")
    found = report["checks"]["table parity per sequence"]
    assert found["count"] == 1 and "holds its row" in found["examples"][0]
    # a table of another rule is not this scenario's and is not read
    _edit(
        sequences.table().parent / "run" / "arguments.json",
        lambda d: d["arguments"].update(rule="another-rule"),
    )
    report = sequences.earlier.dry_run("v")
    assert report["checks"]["table parity per sequence"] == {
        "count": 4,
        "of": 0,
        "examples": report["checks"]["table parity per sequence"]["examples"],
    }
