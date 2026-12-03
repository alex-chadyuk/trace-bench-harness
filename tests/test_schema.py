"""The schema validator: a schema is a field list, and a refusal names the first fault."""

import pytest

from tbharness import canon
from tbharness.record import schema

TYPES = {"amount": {"fields": {"amount": "number", "unit": "str"}}}
HASH = canon.content_hash(b"x")

GOOD = [
    ("text", "str"), (3, "int"), (3, "number"), (3.5, "number"), (True, "bool"), (None, "null"),
    ({"a": 1}, "object"), ([1], "any"), (HASH, "hash"), ("a" * 64, "hex64"), ("0123456789abcdef", "hex16"),
    ("2026-12-02T15:30:00Z", "time"), (1, {"const": 1}), (None, {"const": None}),
    ("val", {"enum": ["val", "test"]}), ([1, 2], {"list": "int"}), ({"a": 1, "b": 2}, {"map": "int"}),
    ({"amount": 1.5, "unit": "hours"}, {"ref": "amount"}), (None, {"one_of": ["null", {"ref": "amount"}]}),
    ("no budget stated", {"one_of": [{"const": "no budget stated"}, {"ref": "amount"}]}),
]  # fmt: skip
BAD = [
    (3, "str", "x is 3, not a str"),
    (True, "int", "x is true, not a int"),
    (True, "number", "x is true, not a number"),
    ("3", "number", 'x is "3", not a number'),
    (0, "bool", "x is 0, not a bool"),
    (HASH[7:], "hash", "not a hash"),
    (HASH.upper(), "hash", "not a hash"),
    ("2026-12-02 15:30:00", "time", "not a time"),
    ("20261202T153000Z", "time", "not a time"),
    (1.0, {"const": 1}, "x is 1.0, not 1"),
    (True, {"const": 1}, "x is true, not 1"),
    ("train", {"enum": ["val", "test"]}, 'x is "train", not one of ["val", "test"]'),
    ([1, "2"], {"list": "int"}, 'x[1] is "2", not a int'),
    ({"a": 1, "b": None}, {"map": "int"}, "x.b is null, not a int"),
    ({"amount": 1.5}, {"ref": "amount"}, "x.unit is missing"),
    ({"unit": "hours", "amount": "much"}, {"ref": "amount"}, 'x.amount is "much", not a number'),
    ({"amount": 1, "unit": "h", "per": "seed"}, {"ref": "amount"}, "x.per is not a field of this format"),
    ("none", {"one_of": [{"const": "no budget stated"}, {"ref": "amount"}]}, "none of the forms"),
    ({"amount": 1}, {"one_of": [{"const": "no budget stated"}, {"ref": "amount"}]}, "x.unit is missing"),
]  # fmt: skip


@pytest.mark.parametrize(("value", "kind"), GOOD, ids=repr)
def test_a_value_of_its_type_has_no_fault(value, kind):
    assert schema.fault(value, kind, "x", TYPES) is None


@pytest.mark.parametrize(("value", "kind", "expected"), BAD, ids=repr)
def test_a_value_not_of_its_type_is_named_with_its_place(value, kind, expected):
    assert expected in schema.fault(value, kind, "x", TYPES)


def test_the_first_missing_field_is_the_first_the_schema_lists():
    kind = {"fields": {"zeta": "int", "alpha": "int", "mid": "int"}}
    assert schema.fault({"mid": 1}, kind, "x", {}) == "x.zeta is missing"
    assert schema.fault({"mid": 1, "zeta": 1}, kind, "x", {}) == "x.alpha is missing"


def test_of_two_object_forms_the_fault_is_of_the_one_the_value_resembles():
    held = {"fields": {"hash": "hash", "bytes": "int"}}
    not_held = {"fields": {"held": {"const": False}, "reason": "str"}}
    kind = {"one_of": [held, not_held]}
    assert schema.fault({"held": False}, kind, "x", {}) == "x.reason is missing"
    assert schema.fault({"hash": HASH}, kind, "x", {}) == "x.bytes is missing"
    assert schema.fault({"held": True, "reason": "r"}, kind, "x", {}) == "x.held is true, not false"


def test_check_refuses_naming_the_fault():
    described = {"entry": {"format": {"const": 1}, "budget": {"ref": "amount"}}, "types": TYPES}
    assert schema.check({"format": 1, "budget": {"amount": 1, "unit": "h"}}, described, "the entry")
    with pytest.raises(schema.EntryRefused, match="the entry.budget.unit is missing"):
        schema.check({"format": 1, "budget": {"amount": 1}}, described, "the entry")


def test_a_schema_that_names_an_unknown_type_is_an_error_not_a_refusal():
    with pytest.raises(ValueError, match="unknown type"):
        schema.fault(1, "integer", "x", {})
