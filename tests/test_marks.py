"""The two marks of a host (PRD Non-Negotiable 5; acceptance scenario 10, the mark clauses).

A host is marked as holding truth for a corpus, or as having run a method for it; neither mark
is ever removed. These tests reach the marks through a `Marks` object on a scratch folder,
which is the only way to reach any marks but the machine's own."""

import ast
import inspect
import json
import multiprocessing
import sys
from pathlib import Path

import pytest
import racing
from fixture_corpus import CORPUS

from tbharness.corpus import Corpus, CorpusRefused
from tbharness.host import identity, marks

NOW = "2026-12-03T10:00:00Z"
NAME = CORPUS.name


@pytest.fixture
def kept(tmp_path):
    (tmp_path / "marks").mkdir()
    return marks.Marks(tmp_path / "marks")


def test_a_fresh_host_has_no_mark(kept):
    assert not kept.holds_truth(NAME) and not kept.ran_method(NAME)
    assert kept.listing() == []


def test_a_mark_is_set_once_and_stays(kept):
    with kept.lock():
        assert kept.set(marks.HOLDS_TRUTH, NAME, "a test", NOW) is True
        assert kept.set(marks.HOLDS_TRUTH, NAME, "a second time", "2027-01-01T00:00:00Z") is False
    assert kept.holds_truth(NAME) and not kept.ran_method(NAME)
    assert kept.listing() == [
        {"mark": marks.HOLDS_TRUTH, "corpus": NAME, "how": "a test", "set": NOW}
    ]


def test_a_mark_is_set_under_the_lock_only(kept):
    with pytest.raises(RuntimeError, match="under the folder's lock"):
        kept.set(marks.RAN_METHOD, NAME, "a test", NOW)
    assert not kept.ran_method(NAME)


def test_a_mark_is_a_small_read_only_file_in_the_one_folder(kept):
    with kept.lock():
        kept.set(marks.RAN_METHOD, NAME, "a test", NOW)
    files = [path for path in kept.root.iterdir() if path.name != marks.LOCK_FILE]
    assert len(files) == 1
    assert json.loads(files[0].read_text()) == {
        "mark": marks.RAN_METHOD,
        "corpus": NAME,
        "how": "a test",
        "set": NOW,
    }
    assert files[0].stat().st_mode & 0o222 == 0


def test_a_mark_that_cannot_be_read_is_still_a_mark(kept):
    with kept.lock():
        kept.set(marks.HOLDS_TRUTH, NAME, "a test", NOW)
    path = next(p for p in kept.root.iterdir() if p.name.startswith(marks.HOLDS_TRUTH))
    path.chmod(0o644)
    path.write_text("not json")
    assert kept.holds_truth(NAME)
    assert kept.listing()[0]["corpus"].startswith("unreadable")


def test_a_mark_names_a_corpus_across_revisions_and_grains():
    """A corpus's name holds its dataset and its path, and nothing else: no revision of the
    dataset and no grain. So one mark covers them all (plan reading R11)."""
    assert CORPUS.name == "someone/bench:instances/xs/latent/seed=0"
    assert set(Corpus.__dataclass_fields__) == {"dataset", "rung", "variant", "seed"}
    assert Corpus.parse(CORPUS.name) == CORPUS


@pytest.mark.parametrize(
    "name",
    [
        "someone/bench",
        "someone/bench:instances/xs/latent",
        "someone/bench:instances/xs/latent/seed=00",
        "bench:instances/xs/latent/seed=0",
        "someone/bench:instances/../latent/seed=0",
        "someone/bench:instances/xs/latent/seed=0/",
    ],
)
def test_a_corpus_has_one_written_name(name):
    with pytest.raises(CorpusRefused):
        Corpus.parse(name)


def test_marks_of_different_corpora_are_apart(kept):
    other = Corpus(CORPUS.dataset, CORPUS.rung, CORPUS.variant, 1).name
    with kept.lock():
        kept.set(marks.HOLDS_TRUTH, NAME, "a test", NOW)
    assert not kept.holds_truth(other)


def test_a_host_with_no_marks_folder_is_refused(tmp_path):
    missing = marks.Marks(tmp_path / "nowhere")
    for attempt in (lambda: missing.holds_truth(NAME), lambda: missing.lock().__enter__()):
        with pytest.raises(marks.HostRefused, match="does not exist"):
            attempt()
    assert not (tmp_path / "nowhere").exists()  # the harness never creates the folder


def test_a_marks_folder_that_is_a_link_is_refused(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    with pytest.raises(marks.HostRefused):
        marks.Marks(tmp_path / "link").holds_truth(NAME)


def test_the_machines_marks_folder_is_fixed_in_code():
    expected = {
        "linux": Path("/var", "lib", "tbharness", "marks"),
        "darwin": Path("/", "Users", "Shared", "tbharness", "marks"),
    }
    platform = "linux" if sys.platform.startswith("linux") else sys.platform
    assert marks.fixed_root() == expected[platform]
    assert list(inspect.signature(marks.fixed_root).parameters) == []
    assert list(inspect.signature(marks.of_this_host).parameters) == []
    assert marks.of_this_host().root == marks.fixed_root()


def test_nothing_in_the_marks_module_removes_or_rewrites_a_file():
    """There is no function that deletes a mark. The module is read for every call that could
    remove, rename or rewrite a file: it makes none. A mark is created with `os.open` and
    `O_EXCL`, which cannot replace a file that is there."""
    source = Path(marks.__file__).read_text(encoding="utf-8")
    calls = [node.func for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call)]
    methods = {function.attr for function in calls if isinstance(function, ast.Attribute)}
    builtins = {function.id for function in calls if isinstance(function, ast.Name)}
    forbidden = {
        "unlink",
        "remove",
        "rmdir",
        "rmtree",
        "removedirs",
        "rename",
        "renames",
        "replace",
        "truncate",
        "write_text",
        "write_bytes",
    }
    assert not methods & forbidden, sorted(methods & forbidden)
    assert "open" not in builtins  # the builtin could reopen a mark for writing
    assert "O_TRUNC" not in source and "O_EXCL" in source


def test_the_host_identifier_is_random_and_written_once(kept, tmp_path):
    first = identity.host_id(kept)
    assert identity.host_id(kept) == first
    assert first.startswith("host-") and len(first) == len("host-") + 32
    (tmp_path / "other").mkdir()
    assert identity.host_id(marks.Marks(tmp_path / "other")) != first


def test_a_step_says_where_it_ran(kept):
    assert identity.place("replica:method-1") == "replica:method-1"
    assert identity.place("off cloud") == "off cloud"
    for text in ("", "a laptop", "no replica named", "replica:"):
        with pytest.raises(marks.HostRefused):
            identity.place(text)
    facts = identity.facts(kept, NAME, "off cloud")
    assert facts == {
        "id": identity.host_id(kept),
        "place": "off cloud",
        "holds_truth": False,
        "ran_method": False,
    }


@pytest.mark.parametrize("round_number", range(8))
def test_two_racing_processes_cannot_both_pass(tmp_path, round_number):
    """A truth fetch and a method launch for one corpus, started together on one host:
    exactly one passes, whichever takes the lock first, and the host ends with one mark."""
    (tmp_path / "marks").mkdir()
    context = multiprocessing.get_context("spawn")
    barrier, results = context.Barrier(2), context.Queue()
    workers = [
        context.Process(
            target=racing.fetch_truth, args=(str(tmp_path / "marks"), barrier, results)
        ),
        context.Process(
            target=racing.launch_method, args=(str(tmp_path / "marks"), barrier, results)
        ),
    ]
    for worker in workers:
        worker.start()
    outcomes = dict(results.get(timeout=60) for _ in workers)
    for worker in workers:
        worker.join(timeout=60)
    assert sorted(outcomes.values()) == ["passed", "refused"], outcomes
    kept = marks.Marks(tmp_path / "marks")
    assert kept.holds_truth(racing.NAME) != kept.ran_method(racing.NAME)
    assert kept.holds_truth(racing.NAME) == (outcomes["truth"] == "passed")
