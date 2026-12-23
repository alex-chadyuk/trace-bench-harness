"""Reference records: the written form, its reader, and where a record sits
(`docs/reference-records.md`; the form was approved by the owner on 2026-12-18).

A record holds the reference rows of one corpus under one scenario, each whole at each
context length, with the landed score files it was read from. It is superseded, never
edited."""

import copy
import json
import subprocess

import pytest

from tbharness import canon
from tbharness.record import reference, store

SHA = "a" * 64


def _row(context, value):
    return {"c": context, "metrics": {"s@1": value}, "mode": "callees"}


def record(**changed):
    """A complete reference record: a row held at two context lengths, read from three
    score files, and a broadcast row."""
    document = {
        "format": 0,
        "scenario": "rootcause-trace",
        "benchmark": "0.3.0",
        "corpus": {"rung": "xs", "variant": "latent", "seed": 1},
        "scored_object": "per-trace",
        "imported_from": {"repository": "https://example.org/earlier", "commit": "1" * 40},
        "rows": [
            {
                "name": "control/trace-callees",
                "reading": "upstream-closure",
                "landed_as": "control/trace-callees/hop0",
                "computed": {
                    "mode": "callees",
                    "select": "post-nonok",
                    "cap": 0,
                    "max_len": 64,
                    "bootstrap": {"b": 2000, "seed": 0, "level": 0.95},
                },
                "by_context": {"1": _row(1, 0.25), "2": _row(2, 0.25)},
                "copies": [
                    {"path": "results/a/score-trace.json", "sha256": SHA, "context": "1"},
                    {"path": "results/b/score-trace.json", "sha256": SHA, "context": "2"},
                    {"path": "results/c/score-trace.json", "sha256": SHA, "context": "1"},
                ],
            }
        ],
        "broadcast": [
            {
                "entry": "rca/y",
                "ranking": canon.content_hash(b"the case-level ranking"),
                "landed_as": "broadcast/rca/y",
                "by_context": {"1": _row(1, 0.3)},
                "copies": [{"path": "results/a/score-trace.json", "sha256": SHA, "context": "1"}],
            }
        ],
        "supersedes": None,
    }
    document.update(changed)
    return document


def block(**changed):
    """A record of a row with no window: one block of a score file."""
    document = record(scenario="rootcause-case", scored_object="case-level", broadcast=[])
    document["rows"] = [
        {
            "name": "control/random",
            "reading": None,
            "landed_as": "random",
            "computed": {"mode": "random"},
            "by_context": {"none": {"ac@1": 0.2}},
            "copies": [{"path": "results/a/score-rca.json", "sha256": SHA, "context": "none"}],
        }
    ]
    document.update(changed)
    return document


def test_a_complete_record_is_read_and_says_where_it_sits():
    document = record()
    assert reference.check(document, "the record") is document
    assert reference.check(block(), "the record")
    sha8 = canon.hash_of(document).removeprefix(canon.PREFIX)[:8]
    assert (reference.folder(document) / reference.file_name(document)).as_posix() == (
        f"record/_reference/rootcause-trace/0.3.0/xs/latent/seed=1/r0-{sha8}.json"
    )


@pytest.mark.parametrize(
    "change, fault",
    [
        (lambda d: d.pop("supersedes"), "the record.supersedes is missing"),
        (lambda d: d.update(conditions={}), "the record.conditions is not a field of this format"),
        (lambda d: d.update(format=1), "the record.format is 1, not 0"),
        (lambda d: d["rows"][0].pop("landed_as"), r"rows\[0\].landed_as is missing"),
        # a per-trace row states the whole selection it was computed on, but for c
        (lambda d: d["rows"][0]["computed"].pop("max_len"), r"computed.max_len is missing"),
        (lambda d: d["rows"][0]["copies"][0].update(sha256="xyz"), "not a hex64"),
        (lambda d: d["broadcast"][0].update(ranking=SHA), "ranking is .*, not a hash"),
        (lambda d: d.update(rows=[], broadcast=[]), "the record holds no row"),
        (lambda d: d["rows"].append(d["rows"][0]), "rows are not in order of name, each once"),
        (lambda d: d["rows"][0].update(by_context={}), "by_context is empty"),
        (
            lambda d: d["rows"][0]["by_context"].update(none={"c": 1}),
            "holds 'none' beside a context length",
        ),
        (
            lambda d: d["rows"][0]["by_context"].update({"01": _row(1, 0.25)}),
            "by_context.01 is neither a context length nor 'none'",
        ),
        (
            lambda d: d["rows"][0]["by_context"]["2"].update(c=3),
            "by_context.2 does not state that context length",
        ),
        (
            lambda d: d["rows"][0]["copies"].reverse(),
            "copies are not in order of path, each once",
        ),
        (
            lambda d: d["rows"][0]["copies"][1].update(context="3"),
            r"copies\[1\] is at context 3, at which the row is not held",
        ),
        (
            lambda d: d["rows"][0].update(copies=d["rows"][0]["copies"][:1]),
            "by_context.2 names no landed score file it was read from",
        ),
        (lambda d: d["corpus"].update(rung="../xs"), "cannot be part of a path"),
    ],
)
def test_a_record_that_is_not_one_is_refused_naming_the_fault(change, fault):
    document = record()
    change(document)
    with pytest.raises(Exception, match=fault) as refusal:
        reference.check(document, "the record")
    assert isinstance(refusal.value, reference.Refusal)


def test_a_record_lands_once_and_a_later_one_supersedes_it(tmp_path):
    first = block()
    path, landed = reference.land(tmp_path, first)
    assert landed and (tmp_path / path).read_bytes() == canon.canonical(first)
    assert reference.land(tmp_path, copy.deepcopy(first)) == (path, False)
    # a second record of the corpus that names nothing to supersede
    second = block()
    second["rows"][0]["by_context"]["none"]["ac@1"] = 0.25
    with pytest.raises(reference.ReferenceRefused, match="says it supersedes none"):
        reference.land(tmp_path, second)
    second["supersedes"] = canon.content_hash(b"some other record")
    with pytest.raises(reference.ReferenceRefused, match="the current reference record is"):
        reference.land(tmp_path, second)
    second["supersedes"] = canon.hash_of(first)
    later, landed = reference.land(tmp_path, second)
    assert landed and later != path
    # the earlier record is unchanged, and the later one is the current one
    assert (tmp_path / path).read_bytes() == canon.canonical(first)
    assert reference.current(tmp_path, first)[1] == second
    assert [name for name, _ in reference.chain(tmp_path, first)] == [
        canon.hash_of(first),
        canon.hash_of(second),
    ]
    assert reference.problems(tmp_path) == [] and store.problems(tmp_path) == []


def test_a_record_of_another_corpus_is_no_part_of_the_chain(tmp_path):
    reference.land(tmp_path, block())
    other = block()
    other["corpus"]["seed"] = 2
    assert reference.land(tmp_path, other)[1]
    assert reference.problems(tmp_path) == []


def test_what_is_wrong_with_the_records_is_found_and_named(tmp_path):
    path, _ = reference.land(tmp_path, block())
    edited = json.loads((tmp_path / path).read_bytes())
    edited["rows"][0]["by_context"]["none"]["ac@1"] = 0.9
    (tmp_path / path).write_bytes(canon.canonical(edited))
    (found,) = store.problems(tmp_path)
    assert str(path) in found and "does not sit where its content says" in found
    # two records of one corpus, neither superseding the other
    (tmp_path / path).write_bytes(canon.canonical(block()))
    second = block()
    second["rows"][0]["by_context"]["none"]["ac@1"] = 0.25
    (tmp_path / path.parent / reference.file_name(second)).write_bytes(canon.canonical(second))
    assert any("do not form one chain" in found for found in reference.problems(tmp_path))
    # a file that is not written in canonical JSON
    (tmp_path / path.parent / reference.file_name(second)).unlink()
    (tmp_path / path).write_text(json.dumps(block(), indent=1))
    assert any("not written in canonical JSON" in f for f in reference.problems(tmp_path))


def _git(root, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()


def test_the_reference_schema_may_change_until_the_first_record_lands(tmp_path):
    """As an entry format's: free to change while nothing written in it has landed, and
    frozen from then on."""
    assert store.schema_files(reference.SCHEMA_FILE.parents[3])["r0"] == [
        "src/tbharness/record/reference-0.json"
    ]
    schemas = {"r0": ["reference-0.json"]}
    _git(tmp_path, "init", "--quiet")
    _git(tmp_path, "config", "user.email", "test@example.org")
    _git(tmp_path, "config", "user.name", "test")
    (tmp_path / "reference-0.json").write_text('{"format": 0}\n')
    _git(tmp_path, "add", "--all")
    _git(tmp_path, "commit", "--quiet", "--message", "base, with no record")
    before = _git(tmp_path, "rev-parse", "HEAD")
    reference.land(tmp_path, block())
    (tmp_path / "reference-0.json").write_text('{"format": 0, "changed": true}\n')
    assert store.changed_schemas_since(tmp_path, before, schemas) == []
    _git(tmp_path, "add", "--all")
    _git(tmp_path, "commit", "--quiet", "--message", "the first record lands")
    landed = _git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / "reference-0.json").write_text('{"format": 0, "changed": "again"}\n')
    (found,) = store.changed_schemas_since(tmp_path, landed, schemas)
    assert "reference records of format r0 had already landed" in found
    # and a landed record is never edited, like any file of the record
    path = reference.folder(block()) / reference.file_name(block())
    (tmp_path / path).write_bytes((tmp_path / path).read_bytes() + b"\n")
    assert store.edited_since(tmp_path, landed)[0].startswith(f"{path}: modified")
