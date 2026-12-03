"""Fetching a corpus in tiers, and the one door to its truth (PRD Non-Negotiable 5;
acceptance scenario 10: "when the first truth file arrives, the host is already marked", and
"a host that has run a method ... the fetch is refused").

The dataset host is a stand-in that copies files out of a local folder and records what each
call was served, and what the host's marks said at that moment."""

import json

import pytest
from fixture_corpus import CORPUS, REVISION, VERSION, VIEW, DatasetHost, publish, readable_files

from tbharness.corpus import CorpusRefused, fetch, inputs
from tbharness.host import marks

NOW = "2026-12-03T10:00:00Z"
TRUTH_FILES = {
    "graphs/scoring-target.json",
    "graphs/alphabet.json",
    "labels/cases.json",
    "instantiation.json",
}


@pytest.fixture
def host(tmp_path):
    """`(marks, dataset host stand-in, fetcher)` of one scratch machine."""
    publish(tmp_path / "dataset")
    (tmp_path / "marks").mkdir()
    (tmp_path / "cache").mkdir()
    kept = marks.Marks(tmp_path / "marks")
    served = DatasetHost(tmp_path / "dataset", lambda: kept.holds_truth(CORPUS.name))
    return kept, served, fetch.Fetcher(tmp_path / "cache", served)


def test_the_first_truth_file_arrives_on_a_host_already_marked(host):
    kept, served, fetcher = host
    folder = fetcher.fetch_truth(CORPUS, REVISION, VERSION, kept, NOW)
    assert served.served, "nothing was fetched"
    assert all(marked for _, marked in served.served), served.served[0]
    assert TRUTH_FILES <= set(served.served_files())
    assert (folder / "graphs" / "scoring-target.json").is_file()
    assert kept.holds_truth(CORPUS.name) and not kept.ran_method(CORPUS.name)
    assert kept.listing()[0]["how"] == fetch.HOW_FETCHED


def test_truth_is_refused_to_a_host_that_has_run_a_method(host):
    kept, served, fetcher = host
    with kept.lock():
        kept.set(marks.RAN_METHOD, CORPUS.name, "a test", NOW)
    with pytest.raises(fetch.TruthRefused, match="has run a method"):
        fetcher.fetch_truth(CORPUS, REVISION, VERSION, kept, NOW)
    assert served.served == []  # not one file, the manifest included
    assert not kept.holds_truth(CORPUS.name)
    assert not fetcher.folder(CORPUS).exists()


def test_the_method_tier_holds_the_declared_files_and_no_truth(host):
    kept, served, fetcher = host
    folder, files = fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])
    assert files == [
        f"{VIEW}/model-vocab.json",
        f"{VIEW}/sequences/split=test/part-00000.parquet",
        f"{VIEW}/sequences/split=val/part-00000.parquet",
    ]
    assert sorted(set(served.served_files())) == sorted([*files, "COMPLETE", "manifest.json"])
    assert not TRUTH_FILES & set(fetch.files_present(folder))
    assert kept.listing() == []  # fetching what a method may read marks nothing


def test_a_declared_path_that_is_not_method_readable_is_refused_before_it_is_fetched(host):
    _, served, fetcher = host
    for read in ("graphs", "labels/cases.json", "instantiation.json"):
        with pytest.raises(fetch.TruthRefused, match="not method-readable"):
            fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW, read])
    assert set(served.served_files()) == {"manifest.json", "COMPLETE"}


def test_a_declared_path_the_corpus_does_not_have_is_refused(host):
    _, _, fetcher = host
    with pytest.raises(CorpusRefused, match="lists no file under 'views/start-request'"):
        fetcher.fetch_method(CORPUS, REVISION, VERSION, ["views/start-request"])
    with pytest.raises(CorpusRefused, match="lists no file under"):
        fetcher.fetch_method(CORPUS, REVISION, VERSION, ["../raw"])


def test_the_prior_is_fetched_without_marking_the_host(host):
    kept, served, fetcher = host
    folder = fetcher.fetch_prior(CORPUS, REVISION, VERSION)
    assert (folder / "topology" / "prior.json").is_file()
    assert set(served.served_files()) == {
        "manifest.json",
        "COMPLETE",
        "topology/prior.json",
        "topology/callgraph.json",
    }
    assert kept.listing() == []
    fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])  # the prior is not a stray file


def test_a_fetched_file_that_is_not_the_manifests_is_refused(host, tmp_path):
    _, _, fetcher = host
    tampered = tmp_path / "dataset" / CORPUS.path / VIEW / "model-vocab.json"
    tampered.write_text(tampered.read_text() + " ")
    with pytest.raises(CorpusRefused, match="model-vocab.json is not the file its manifest names"):
        fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])


def test_a_corpus_of_another_benchmark_version_is_refused(host):
    _, _, fetcher = host
    with pytest.raises(CorpusRefused, match="written by benchmark version '0.3.0'"):
        fetcher.fetch_method(CORPUS, REVISION, "0.4.0", [VIEW])


def test_a_truth_file_on_a_method_host_is_refused_naming_it(host):
    """Truth copied into the cache by hand leaves no mark, but the next method-tier fetch
    finds it."""
    _, _, fetcher = host
    folder, _ = fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])
    (folder / "labels").mkdir()
    (folder / "labels" / "cases.json").write_text("{}")
    with pytest.raises(fetch.TruthRefused, match="labels/cases.json is on this host"):
        fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])


def test_truth_is_declared_by_hand_for_a_host_that_already_holds_it(host):
    kept, _, _ = host
    assert fetch.declare_truth(kept, CORPUS.name, NOW) is False
    assert kept.listing()[0]["how"] == fetch.HOW_DECLARED
    # on a host that has run a method the fact is still recorded, and reported
    other = "someone/bench:instances/xs/latent/seed=1"
    with kept.lock():
        kept.set(marks.RAN_METHOD, other, "a test", NOW)
    assert fetch.declare_truth(kept, other, NOW) is True
    assert kept.holds_truth(other) and kept.ran_method(other)


def test_the_inputs_folder_is_built_by_explicit_file_list(host, tmp_path):
    _, _, fetcher = host
    folder, files = fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])
    fetcher.fetch_prior(CORPUS, REVISION, VERSION)
    listing = inputs.build(
        folder, files, readable_files(folder), True, tmp_path / "inputs", CORPUS.name
    )
    assert [row[0] for row in listing] == [
        f"corpus/{VIEW}/model-vocab.json",
        f"corpus/{VIEW}/sequences/split=test/part-00000.parquet",
        f"corpus/{VIEW}/sequences/split=val/part-00000.parquet",
        "prior/callgraph.json",
        "prior/prior.json",
    ]
    inputs.unchanged(tmp_path / "inputs", listing, CORPUS.name)
    without = inputs.build(
        folder, files[:1], readable_files(folder), False, tmp_path / "inputs-2", CORPUS.name
    )
    assert [row[0] for row in without] == [f"corpus/{VIEW}/model-vocab.json"]


def test_a_file_the_benchmark_does_not_call_readable_is_not_given(host, tmp_path):
    """The corpus manifest and the benchmark's own rule must agree. A path that climbs out of
    a readable folder passes a prefix test on its text; it is not in the benchmark's list."""
    _, _, fetcher = host
    folder, files = fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])
    for stray in ("views/../graphs/scoring-target.json", "graphs/alphabet.json"):
        with pytest.raises(fetch.TruthRefused, match="benchmark's own rule does not"):
            inputs.build(
                folder, [*files, stray], readable_files(folder), False, tmp_path / "in", CORPUS.name
            )
        assert not (tmp_path / "in").exists()


def test_an_inputs_folder_is_built_once_and_a_change_to_it_is_noticed(host, tmp_path):
    _, _, fetcher = host
    folder, files = fetcher.fetch_method(CORPUS, REVISION, VERSION, [VIEW])
    listing = inputs.build(
        folder, files, readable_files(folder), False, tmp_path / "in", CORPUS.name
    )
    with pytest.raises(CorpusRefused, match="already exists"):
        inputs.build(folder, files, readable_files(folder), False, tmp_path / "in", CORPUS.name)
    vocabulary = tmp_path / "in" / "corpus" / VIEW / "model-vocab.json"
    vocabulary.write_text(json.dumps({"changed": True}))
    with pytest.raises(CorpusRefused, match="changed while the method process ran"):
        inputs.unchanged(tmp_path / "in", listing, CORPUS.name)
