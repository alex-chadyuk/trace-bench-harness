"""A schema is a field list, and this is the validator that reads it.

The harness has no schema library among its dependencies, and a refusal has to name the first
field that is missing. So an entry format's schema is a small JSON file, and a type in it is
one of:

    "str" "int" "number" "bool" "null" "any"     a JSON value of that kind (int is not bool;
                                                 number is int or float)
    "object"                                     any JSON object
    "hash"                                       a content hash, sha256:<64 hex>
    "hex64" "hex16"                              that many lowercase hex characters
    "time"                                       a UTC time, YYYY-MM-DDTHH:MM:SSZ
    {"const": value}                             exactly that value
    {"enum": [value, ...]}                       one of those values
    {"list": type}                               a list of that type
    {"map": type}                                an object whose values are of that type
    {"fields": {name: type, ...}}                an object with exactly those fields, all required
    {"one_of": [type, ...]}                      any one of those types
    {"ref": name}                                the type of that name in the schema's "types"

Fields are checked in the order the schema lists them, so "the first missing field" is the
same field on every machine.
"""

from __future__ import annotations

import json
import re

from .. import canon, coords
from ..errors import Refusal

_HEX = {"hex64": re.compile(r"[0-9a-f]{64}"), "hex16": re.compile(r"[0-9a-f]{16}")}


class EntryRefused(Refusal):
    """An entry, or something an entry holds, is not what its format requires."""


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _shown(value):
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, float) else repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def _simple(value, kind):
    if kind == "any":
        return True
    if kind == "str":
        return isinstance(value, str)
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, int | float) and not isinstance(value, bool)
    if kind == "null":
        return value is None
    if kind == "object":
        return isinstance(value, dict)
    if kind == "hash":
        return canon.is_hash(value)
    if kind == "time":
        return coords.is_time(value)
    if kind in _HEX:
        return isinstance(value, str) and _HEX[kind].fullmatch(value) is not None
    raise ValueError(f"the schema names an unknown type {kind!r}")


def _container(kind):
    """The Python type a type describes, for choosing which alternative's fault to report."""
    if isinstance(kind, dict) and ({"fields", "map"} & set(kind)):
        return dict
    if kind == "object":
        return dict
    if isinstance(kind, dict) and "list" in kind:
        return list
    return None


def fault(value, kind, where, types):
    """Why `value` is not of type `kind`, as one sentence naming where; or None if it is."""
    if isinstance(kind, str):
        return None if _simple(value, kind) else f"{where} is {_shown(value)}, not a {kind}"
    if "ref" in kind:
        return fault(value, types[kind["ref"]], where, types)
    if "const" in kind:
        same = type(value) is type(kind["const"]) and value == kind["const"]
        return None if same else f"{where} is {_shown(value)}, not {_shown(kind['const'])}"
    if "enum" in kind:
        if any(type(value) is type(option) and value == option for option in kind["enum"]):
            return None
        return f"{where} is {_shown(value)}, not one of {_shown(kind['enum'])}"
    if "list" in kind:
        if not isinstance(value, list):
            return f"{where} is {_shown(value)}, not a list"
        for index, item in enumerate(value):
            found = fault(item, kind["list"], f"{where}[{index}]", types)
            if found:
                return found
        return None
    if "map" in kind:
        if not isinstance(value, dict):
            return f"{where} is {_shown(value)}, not an object"
        for key in sorted(value):
            found = fault(value[key], kind["map"], f"{where}.{key}", types)
            if found:
                return found
        return None
    if "fields" in kind:
        if not isinstance(value, dict):
            return f"{where} is {_shown(value)}, not an object"
        for name, field_kind in kind["fields"].items():
            if name not in value:
                return f"{where}.{name} is missing"
            found = fault(value[name], field_kind, f"{where}.{name}", types)
            if found:
                return found
        unknown = sorted(set(value) - set(kind["fields"]))
        if unknown:
            return f"{where}.{unknown[0]} is not a field of this format"
        return None
    if "one_of" in kind:
        faults = [fault(value, option, where, types) for option in kind["one_of"]]
        if None in faults:
            return None
        # Report the fault of the alternative the value was most plausibly meant to be: for an
        # object, the one that shares the most field names with it; otherwise the first
        # alternative of the value's own kind.
        resolved = [
            types[option["ref"]] if isinstance(option, dict) and "ref" in option else option
            for option in kind["one_of"]
        ]
        if isinstance(value, dict):
            with_fields = [
                (len(set(value) & set(option["fields"])), -index, found)
                for index, (option, found) in enumerate(zip(resolved, faults, strict=True))
                if isinstance(option, dict) and "fields" in option
            ]
            if with_fields:
                return max(with_fields)[2]
        for option, found in zip(resolved, faults, strict=True):
            if _container(option) is not None and isinstance(value, _container(option)):
                return found
        return f"{where} is {_shown(value)}, which is none of the forms this field may take"
    raise ValueError(f"the schema holds an unknown type {kind!r}")


def check(document, schema, what):
    """Refuse a document that is not of the schema's `entry` type, naming the first fault."""
    found = fault(document, {"fields": schema["entry"]}, what, schema.get("types", {}))
    if found:
        raise EntryRefused(found)
    return document
