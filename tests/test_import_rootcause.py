"""The import's root-cause entry writer (plan D7; Verification, M4).

One family is written: the published methods and the rule control at the case level, each
with the one configuration it landed. `Earlier.rootcause` adds such an arm to the exported
tag of `test_import_entries`: an export, a fetch, a rank record, a ranking keyed by case, a
score and its record, each record stating the hash of the one it read. Each test below
breaks one of them and reads what the import says.
"""

import json

import pytest
from test_import_entries import NAME, Earlier, _counts, _edit, _sha, landed_again

from tbharness import canon
from tbharness.importer import dryrun, entries, inventory, rootcause
from tbharness.importer import targets as targeting
from tbharness.importer.source import ImportRefused
from tbharness.record import declared, formats

CASE = rootcause.CASE_LEVEL


@pytest.fixture
def earlier(tmp_path):
    return Earlier(tmp_path)


def _configuration(earlier, name, seed):
    """One landed configuration of a roster entry, as the writer is given it."""
    importing = earlier.importing()
    found = [
        (row, axis, item, file)
        for row, axis, item, file in rootcause.configurations(importing)
        if row["name"] == name and file.parts[-3] == f"seed={seed}"
    ]
    (one,) = found
    return importing, one


def _entry(earlier, name="rca/y", seed=1):
    importing, one = _configuration(earlier, name, seed)
    return rootcause.entry(importing, *one, {})


def test_a_published_arms_entries_are_written_and_every_count_is_zero(earlier):
    earlier.rootcause()
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0)
    # one check is not built for this family, and the dry run says so and does not pass
    assert report["not_run_yet"] == [dryrun.ROOT_CAUSE_TABLES] and report["passes"] is False
    assert (report["cells"], report["configurations"], report["entries"]) == (11, 6, 15)
    assert report["score_files"] == {
        "in the tag": 32,
        "in an entry": 25,
        "listed as not imported": 7,
    }
    # the structure tables are compared with the structure entries only
    assert report["checks"]["table parity"]["of"] == 2 * 9
    # both scenarios are scored again where truth is held: seeds 0 to 3
    assert report["checks"]["re-scoring"]["of"] == 16 + 4
    assert report["checks"]["one conditions"]["of"] == 3
    saved = report["reported"][dryrun.SAVED_PREDICTIONS]
    assert (saved["files"], saved[inventory.BY_THE_PREDECESSOR]) == (25, 5)
    out = earlier.tmp / "out-a"
    landed = sorted((out / "record" / "rootcause-case").rglob("v0-*.json"))
    assert len(landed) == 5
    assert landed[0].relative_to(out / "record").parts[:5] == (
        "rootcause-case",
        "0.3.0",
        "xs",
        "latent",
        "rca__y",
    )
    # the first benchmarking conditions of the arm, in the block of its grain
    assert report["benchmarking_conditions_declared"] == 3
    block = declared.Block("rootcause-case", "0.3.0", "xs", "latent", "time-series", "rca/y")
    _, declaration = declared.current(out, block)
    assert declaration["conditions"] == {
        "settings": {"bin_width_s": 30},
        "grain": "time-series",
        "data": "whole",
    }


def test_an_entry_states_no_freeze_and_holds_what_the_records_state(earlier):
    earlier.rootcause()
    document, facts = _entry(earlier)
    folder = earlier.rc_corpus(1) / "rca-y"
    assert document["coordinates"] == {
        "scenario": "rootcause-case",
        "entry": "rca/y",
        "benchmark": "0.3.0",
        "rung": "xs",
        "variant": "latent",
        "seed": 1,
        "split": "test",
    }
    # nothing was chosen on validation: no freeze, and the test read's start all the same
    assert document["freeze"] is None
    assert document["test_read_started"] == "2026-10-10T02:31:00Z"
    assert document["conditions"] == {
        "settings": {"bin_width_s": 30},
        "grain": "time-series",
        "data": "whole",
    }
    assert [(step["step"], step["command"]) for step in document["steps"]] == [
        ("export", "export"),
        ("test-read", "rank"),
        ("score", "score-rca"),
    ]
    assert {step["place"] for step in document["steps"]} == {"no replica named"}
    read, score = document["steps"][1], document["steps"][2]
    assert read["hashes"] == {
        "export_record_sha256": _sha(earlier.rc_corpus(1) / "export" / "run" / "results.json"),
        "ranking_sha256": "a" * 64,
    }
    assert score["hashes"] == {
        "rank_record_sha256": _sha(folder / "rank" / "run" / "results.json"),
        "ranking_sha256": _sha(folder / "ranking.json"),
        "score_rca_sha256": _sha(folder / "score-rca.json"),
    }
    # the prediction is the tracked ranking, under the hash the earlier score step recorded
    assert document["predictions"] == {
        CASE: {
            "hash": canon.PREFIX + _sha(folder / "ranking.json"),
            "bytes": (folder / "ranking.json").stat().st_size,
            "hashed": "by the predecessor",
        }
    }
    assert facts["held"] == {CASE: folder / "ranking.json"}
    assert document["scores"][CASE]["output"] == json.loads((folder / "score-rca.json").read_text())
    assert document["scores"][CASE]["source"]["path"].endswith("seed=1/rca-y/score-rca.json")
    assert document["versions"]["dataset_revision"] == "v0.3.0"
    assert document["budget"] == {
        "planned": "no budget stated",
        "actual": {"amount": 90.0, "unit": "seconds"},
    }
    # what the records say beside the score, field by field from fixed lists
    assert document["unscored"]["rank"] == {
        "code": {"commit": "5" * 40, "repo": "x/y"},
        "misses_by_reason": {},
        "n_cases": 2,
        "n_empty_rankings": 0,
        "n_filled_cells": 0,
        "n_metrics_lt_min_pre": 0,
        "n_unranked_cases": 0,
        "ranking_file": "ranking-positional.json",
        "staging": {"form": "smallest-rung", "previous_rung": None, "rung": "xs"},
    }
    assert document["unscored"]["score"] == {"n_missing": 0, "n_unranked_cases": 0}
    assert document["unscored"]["export"]["labels_fields_read"] == ["inject_time_s", "end_time_s"]
    # neither the label values the export read nor where it wrote is in the entry
    text = canon.canonical_text(document)
    assert 'inject_time"' not in text and "/srv/work" not in text
    # every tracked file it was built from is named, the fetch of the corpus among them
    named = [record["path"] for record in document["imported_from"]["records"]]
    assert sum(path.endswith("pull-rca/run/arguments.json") for path in named) == 1
    assert sum("/rca-y/" in path for path in named) == 7
    assert facts["main_results"] is True and facts["family"] == rootcause.PUBLISHED
    # it lands through the record's door, and reads back with no freeze
    earlier.dry_run("a")
    landed = sorted(
        (earlier.tmp / "out-a" / "record" / "rootcause-case").rglob("seed=1/test/v0-*.json")
    )
    read_back = formats.read(json.loads(landed[0].read_text()), "the entry")
    assert read_back.freeze is None and read_back.predictions[CASE]["held"] is True


def test_an_entry_that_reads_traces_carries_no_bin_width(earlier):
    earlier.rootcause("rca/spans", grain="request")
    document, _ = _entry(earlier, "rca/spans")
    assert document["conditions"] == {"settings": {}, "grain": "request", "data": "whole"}


def test_a_control_declares_benchmarking_conditions_like_any_roster_entry(earlier):
    """Owner's ruling, 2026-12-06: a control that ranks declares benchmarking conditions, at
    most one set per entry and block. What keeps its row out of the methods' block is the
    kind of entry it is."""
    earlier.rootcause()
    earlier.rootcause("control/rule")
    _, facts = _entry(earlier, "control/rule")
    assert facts["main_results"] is True
    assert rootcause.is_control("control/rule") and not rootcause.is_control("rca/y")
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0) and report["entries"] == 20
    # the two floors, the method and the control
    assert report["benchmarking_conditions_declared"] == 4
    block = declared.Block("rootcause-case", "0.3.0", "xs", "latent", "time-series", "control/rule")
    _, declaration = declared.current(earlier.tmp / "out-a", block)
    assert declaration["conditions"] == {
        "settings": {"bin_width_s": 30},
        "grain": "time-series",
        "data": "whole",
    }
    # the control is held against the method of its block, and states what it states
    assert report["checks"]["controls beside methods"] == {"count": 0, "of": 1, "examples": []}
    assert report["reported"][dryrun.STATED_BY_ONE] == {"pairs": 0, "examples": []}


def test_a_control_beside_no_method_at_its_grain_is_counted(earlier):
    earlier.rootcause("rca/spans", grain="request")
    earlier.rootcause("control/rule")
    found = earlier.dry_run("a")["checks"]["controls beside methods"]
    assert (found["count"], found["of"]) == (1, 1)
    assert "control/rule" in found["examples"][0]
    assert "no method of its table and variant is declared at its grain" in found["examples"][0]


def _declared(entry, grain="request", rung="xs", **settings):
    block = declared.Block("rootcause-case", "0.3.0", rung, "latent", grain, entry)
    return block, {"settings": settings, "grain": grain, "data": "whole"}


def test_a_control_is_held_to_the_settings_of_the_methods_of_its_block():
    """The grain, the export's bin, and which traces are read and how many: a control whose
    declared conditions differ there from a method it is shown beside is counted."""
    same = dict(
        [
            _declared("control/trace-earliest", select="window", cap=500),
            _declared("rca/trace", select="window", cap=500, reading="hop0"),
            _declared("rca/series", grain="time-series", bin_width_s=30),
            _declared("control/rule", grain="time-series", bin_width_s=30),
        ]
    )
    assert dryrun.control_differences(same) == ([], 2, [])

    def differing(*changed):
        found, controls, _ = dryrun.control_differences(same | dict(changed))
        assert controls == 2
        return found

    (cap,) = differing(_declared("rca/trace", select="window", cap=0, reading="hop0"))
    assert "control/trace-earliest" in cap and "cap is 500, and 0 for rca/trace" in cap
    (select,) = differing(_declared("control/trace-earliest", select="post-nonok", cap=500))
    assert "select is 'post-nonok', and 'window' for rca/trace" in select
    (width,) = differing(_declared("control/rule", grain="time-series", bin_width_s=60))
    assert "control/rule" in width and "bin_width_s is 60, and 30 for rca/series" in width
    # written forms are compared, so 500 is not 500.0
    assert len(differing(_declared("rca/trace", select="window", cap=500.0))) == 1
    # a method of another rung, or of another grain, is not one the control is shown beside
    assert differing(_declared("rca/other", rung="s", select="window", cap=1)) == []
    assert differing(_declared("rca/other", grain="time-series", bin_width_s=30, cap=1)) == []


def test_a_setting_only_one_of_the_two_states_is_reported_and_not_counted():
    """A method that reads the exported spans takes no trace selection: there is no value
    to compare with the control's, and the pair is shown."""
    stated = dict(
        [
            _declared("control/trace-earliest", select="window", cap=500),
            _declared("rca/spans"),
        ]
    )
    differing, controls, by_one = dryrun.control_differences(stated)
    assert (differing, controls) == ([], 1)
    assert by_one == [
        "control/trace-earliest in the latent · request block of rootcause-case · 0.3.0 · xs: "
        f"{name}, beside rca/spans (stated by control/trace-earliest alone)"
        for name in ("select", "cap")
    ]


def test_two_arms_of_a_corpus_share_its_export(earlier):
    earlier.rootcause("rca/y")
    earlier.rootcause("rca/z")
    one, _ = _entry(earlier, "rca/y")
    two, _ = _entry(earlier, "rca/z")
    assert one["steps"][0] == two["steps"][0] and one["steps"][0]["step"] == "export"
    assert one["scores"][CASE]["source"] != two["scores"][CASE]["source"]
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0) and report["entries"] == 20


@pytest.mark.parametrize(
    ("file", "change", "fault"),
    [
        (
            "rca-y/rank/run/results.json",
            lambda d: d.update(n_cases=3),
            "0 rank records of the corpus have the hash it states",
        ),
        (
            "export/run/results.json",
            lambda d: d.update(rung="s"),
            "0 export records of the corpus have the hash it states",
        ),
        (
            "rca-y/ranking.json",
            lambda d: d["cases"].clear(),
            "the hash of the ranking beside it",
        ),
        (
            "rca-y/score-rca.json",
            lambda d: d["metrics"].update({"ac@1": 0.75}),
            "the hash its score record states",
        ),
    ],
)
def test_a_file_that_is_not_what_a_record_states_is_not_walked(earlier, file, change, fault):
    earlier.rootcause()
    _edit(earlier.rc_corpus(2) / file, change)
    with pytest.raises(entries.NotImported, match=fault):
        _entry(earlier, seed=2)
    report = earlier.dry_run("a")
    # counted, and its score file listed as not imported with the reason
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | {"not walked": 1}
    assert report["entries"] == 14
    assert fault in report["checks"]["not walked"]["examples"][0]
    listed = json.loads((earlier.tmp / "out-a" / dryrun.NOT_IMPORTED).read_text())["not_imported"]
    assert sum(fault in item["reason"] and item["count"] == 1 for item in listed) == 1


def test_a_score_record_that_disagrees_with_its_score_file_is_not_walked(earlier):
    earlier.rootcause()
    folder = earlier.rc_corpus(2) / "rca-y"
    _edit(folder / "run" / "results.json", lambda d: d["metrics"].update({"ac@1": 0.75}))
    with pytest.raises(entries.NotImported, match="metrics in its score record"):
        _entry(earlier, seed=2)


@pytest.mark.parametrize(
    ("file", "where", "what"),
    [
        ("rca-y/rank/run/results.json", None, "its rank record"),
        ("rca-y/run/results.json", None, "its score record"),
        ("export/run/results.json", "exporter", "its export record"),
        ("rca-y/rank/run/results.json", "staging", "the staging of its rank record"),
    ],
)
def test_a_field_of_a_record_the_import_does_not_know_stops_it(earlier, file, where, what):
    earlier.rootcause()

    def add(document):
        (document[where] if where else document).update(brand_new=1)

    # the records that state this one's hash are written again, so that only the field is new
    corpus = earlier.rc_corpus(3)
    _edit(corpus / file, add)
    rank, score = corpus / "rca-y/rank/run/results.json", corpus / "rca-y/run/results.json"
    _edit(rank, lambda d: d.update(export_record_sha256=_sha(corpus / "export/run/results.json")))
    _edit(score, lambda d: d.update(rank_record_sha256=_sha(rank)))
    with pytest.raises(ImportRefused, match=f"{what} holds the field\\(s\\) \\['brand_new'\\]"):
        _entry(earlier, seed=3)


def test_an_argument_the_table_does_not_name_stops_the_import(earlier):
    earlier.rootcause()
    record = earlier.rc_corpus(3) / "rca-y/rank/run/arguments.json"
    _edit(record, lambda d: d["arguments"].update(brand_new=1))
    with pytest.raises(ImportRefused, match="'brand_new' .* is not classified"):
        _entry(earlier, seed=3)


def test_a_rank_record_with_a_setting_its_configuration_has_none_of_stops_the_import(earlier):
    """The targets table is held against the tree before anything is written."""
    earlier.rootcause()
    record = earlier.rc_corpus(3) / "rca-y/rank/run/arguments.json"
    _edit(record, lambda d: d["arguments"].update(reading="hop1"))
    with pytest.raises(ImportRefused, match="states reading = 'hop1'"):
        rootcause.configurations(earlier.importing())


def test_a_read_that_names_a_freeze_is_not_an_entry_of_this_family(earlier):
    earlier.rootcause()
    corpus = earlier.rc_corpus(3)
    record = corpus / "rca-y/rank/run/arguments.json"
    _edit(record, lambda d: d["arguments"].update(freeze="freezes/x.json"))
    with pytest.raises(entries.NotImported, match="carries \\['freeze'\\]"):
        _entry(earlier, seed=3)


def test_fetches_that_state_two_revisions_give_none(earlier):
    earlier.rootcause()
    corpus = earlier.rc_corpus(1)
    earlier._run(
        corpus / "pull-again",
        "pull",
        {"repo": "example/bench", "revision": "v0.3.1", "rung": "xs", "seed": 1}
        | {"variant": "latent", "tier": "rca", "dest": "corpora", "output_folder": "x"},
        {},
        {},
    )
    document, _ = _entry(earlier)
    assert document["versions"]["dataset_revision"] is None


def test_a_configuration_of_another_family_is_listed_with_its_reason(earlier):
    table = earlier.root / "imports" / NAME / targeting.FILE
    table.write_text(
        table.read_text() + '\n[[entries]]\nname = "rca/g"\narm = "rca-g"\ngrain = "time-series"\n'
        'graph = [{ folder = "graph-test", is = "target", settings = {} }]\n'
    )
    score = earlier.rc_corpus(0) / "rca-g" / "graph-test" / "score-service.json"
    score.parent.mkdir(parents=True)
    score.write_text("{}")
    report = earlier.dry_run("a")
    assert _counts(report) == dict.fromkeys(report["checks"], 0)
    listed = json.loads((earlier.tmp / "out-a" / dryrun.NOT_IMPORTED).read_text())["not_imported"]
    assert (rootcause.GRAPH_AXIS, 1) in [(item["reason"], item["count"]) for item in listed]
    assert (rootcause.TRACE_READERS, 1) in [(item["reason"], item["count"]) for item in listed]


def test_a_landed_score_file_the_targets_table_does_not_name_stops_the_import(earlier):
    stray = earlier.rc_corpus(0) / "rca-unlisted" / "score-rca.json"
    stray.parent.mkdir(parents=True)
    stray.write_text("{}")
    with pytest.raises(ImportRefused, match="a configuration the targets table does not name"):
        earlier.dry_run("a")


def test_the_call_that_scores_a_ranking_again(earlier):
    earlier.rootcause()
    document, facts = _entry(earlier)
    assert rootcause.call(document, CASE, facts["held"][CASE]) == (
        "score_rca",
        {"prediction": "ranking.json", "keys": "case_id", "bootstrap_b": 2000}
        | {"bootstrap_seed": 0},
    )
    # a score record that states an aggregation over a case's runs is the run-averaged call
    document["unscored"]["score"]["aggregation"] = "per-run metrics averaged"
    assert rootcause.call(document, CASE, facts["held"][CASE])[0] == "run_averaged"
    with pytest.raises(ImportRefused, match="no call scores a per-trace prediction"):
        rootcause.call(document, "per-trace", facts["held"][CASE])


def test_a_ranking_that_does_not_re_score_to_its_landed_score_is_counted(earlier):
    earlier.rootcause()

    def one_differs(document, scored_object, file):
        output = landed_again(document, scored_object, file)
        if scored_object == CASE and document["coordinates"]["seed"] == 2:
            output["metrics"]["ac@1"] += 1e-12
        return output

    report = earlier.dry_run("a", rescore=one_differs)
    assert _counts(report) == dict.fromkeys(report["checks"], 0) | {"re-scoring": 1}
    assert report["checks"]["re-scoring"]["examples"][0].endswith(f"seed=2/rca-y: {CASE}")
