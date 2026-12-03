"""The written forms reproduce their golden vectors byte for byte, and the vectors do not
change. A different byte in a canonical form changes every hash and digest after it, so these
are fixed before anything lands."""

import hashlib
import json
import os
from pathlib import Path

import pytest

from tbharness import canon, conditions

VECTORS_FILE = Path(__file__).resolve().parent / "data" / "canonical-vectors.json"
VECTORS_SHA256 = "092e2ff1ab541303af7c5f7ceca99cab7e0088387969fe2f3238db9d54076005"
VECTORS = json.loads(VECTORS_FILE.read_text(encoding="utf-8"))


def test_the_vectors_file_has_not_changed():
    """To change a vector is to change the written forms. If that is ever meant, this constant
    changes in the same pull request, where the owner sees it."""
    assert hashlib.sha256(VECTORS_FILE.read_bytes()).hexdigest() == VECTORS_SHA256


def test_a_content_hash_is_sha256_with_a_prefix():
    for row in VECTORS["hashes"]:
        assert canon.content_hash(row["utf8"].encode("utf-8")) == row["hash"]
    known = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"  # SHA-256("abc")
    assert canon.content_hash(b"abc") == "sha256:" + known == canon.from_hex(known.upper())
    assert canon.is_hash("sha256:" + known) and not canon.is_hash(known)
    with pytest.raises(canon.CanonRefused):
        canon.from_hex("abc")


@pytest.mark.parametrize("row", VECTORS["canonical"], ids=lambda row: row["text"][:40])
def test_canonical_json_reproduces_each_vector(row):
    assert canon.canonical_text(row["value"]) == row["text"]
    assert canon.canonical(row["value"]) == row["text"].encode("utf-8")
    assert canon.hash_of(row["value"]) == row["hash"]
    assert json.loads(row["text"]) == row["value"]


def test_key_order_does_not_matter_and_spacing_is_fixed():
    assert canon.canonical({"b": 1, "a": [1, 2]}) == canon.canonical({"a": [1, 2], "b": 1})
    assert canon.canonical({"b": 1, "a": [1, 2]}) == b'{"a":[1,2],"b":1}'


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        {"a": float("-inf")},
        {1: "a"},
        {"a": (1, 2)},
        {"a": {1, 2}},
        b"x",
    ],
    ids=repr,
)
def test_a_value_with_no_canonical_form_is_refused(value):
    with pytest.raises(canon.CanonRefused):
        canon.canonical(value)


@pytest.mark.parametrize(
    "row", VECTORS["coercion"], ids=lambda row: f"{row['value']!r}:{row['kind']}"
)
def test_coercion_reproduces_each_vector(row):
    assert canon.canonical_text(canon.coerce(row["value"], row["kind"], "x")) == row["text"]


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        (1.5, "int"),
        (1.0, "int"),
        (True, "int"),
        (True, "float"),
        ("1", "float"),
        (1, "str"),
        (1, "bool"),
        (None, "str"),
        ([1, "a"], "list[int]"),
        (1, "list[int]"),
        (1, "decimal"),
        (2**53 + 1, "float"),
        (float("nan"), "float"),
    ],
)
def test_a_value_not_of_its_declared_type_is_refused_naming_it(value, kind):
    with pytest.raises(canon.CanonRefused, match="settings.tau"):
        canon.coerce(value, kind, "settings.tau")


@pytest.mark.parametrize("row", VECTORS["conditions"], ids=lambda row: row["digest"] + row["grain"])
def test_conditions_reproduce_each_vector(row):
    built = conditions.build(row["settings"], row["declared"], row["grain"], row["data"])
    assert built == row["conditions"]
    assert canon.canonical_text(built) == row["text"]
    assert conditions.digest(built) == row["digest"]
    assert len(row["digest"]) == 16


def test_one_setting_has_one_digest_however_it_was_typed():
    declared = {"tau": "float"}
    as_int = conditions.build({"tau": 1}, declared, "request", "whole")
    as_float = conditions.build({"tau": 1.0}, declared, "request", "whole")
    assert conditions.digest(as_int) == conditions.digest(as_float)
    other_grain = conditions.build({"tau": 1.0}, declared, "session", "whole")
    assert conditions.digest(other_grain) != conditions.digest(as_float)


@pytest.mark.parametrize("row", VECTORS["folders"], ids=lambda row: f"{len(row['files'])} files")
def test_a_folder_hash_reproduces_each_vector(row, tmp_path):
    for name, text in reversed(list(row["files"].items())):  # creation order must not matter
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    assert canon.folder_listing(tmp_path) == row["listing"]
    assert canon.folder_hash(tmp_path) == row["hash"]


def test_a_folder_hash_sees_a_changed_byte_a_renamed_file_and_refuses_a_link(tmp_path):
    (tmp_path / "a.txt").write_text("alpha")
    before = canon.folder_hash(tmp_path)
    (tmp_path / "a.txt").write_text("alphb")
    changed = canon.folder_hash(tmp_path)
    (tmp_path / "a.txt").rename(tmp_path / "b.txt")
    assert len({before, changed, canon.folder_hash(tmp_path)}) == 3
    os.symlink(tmp_path / "b.txt", tmp_path / "link.txt")
    with pytest.raises(canon.CanonRefused, match="link.txt is a link"):
        canon.folder_hash(tmp_path)


def test_a_file_that_does_not_match_its_hash_is_refused_naming_it(tmp_path):
    """Acceptance scenario 34, second half."""
    path = tmp_path / "scores.json"
    path.write_bytes(b"what the earlier step wrote")
    named = canon.content_hash(b"what the earlier step wrote")
    assert canon.read_verified(path, named) == b"what the earlier step wrote"
    assert canon.file_hash(path) == (named, 27)
    path.write_bytes(b"what someone changed it to")
    with pytest.raises(canon.CanonRefused, match="scores.json"):
        canon.read_verified(path, named)
