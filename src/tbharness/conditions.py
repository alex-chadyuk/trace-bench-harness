"""Canonical conditions and their digest.

Conditions are everything a plan fixes instead of choosing on validation: each fixed setting
of the algorithm, the grain, and the data condition (the share of the corpus and how it was
drawn; the whole corpus when nothing is cut). Their written form is

    {"settings": {<setting>: <value>, ...}, "grain": <grain>, "data": "whole"}
    {"settings": {...}, "grain": <grain>,
     "data": {"unit": <unit>, "percent": <float>, "draw": <rule>, "seed": <int>}}

with every setting coerced to the type its adapter declares. The digest is the first sixteen
hex characters of the SHA-256 of the canonical JSON; it stands for the conditions in paths
and commands, and the record shows the conditions in full beside it.
"""

from __future__ import annotations

from . import canon
from .errors import Refusal

FIELDS = ("settings", "grain", "data")
WHOLE = "whole"
SHARE_KINDS = {"unit": "str", "percent": "float", "draw": "str", "seed": "int"}
DIGEST_LENGTH = 16


class ConditionsRefused(Refusal):
    """Conditions that have no canonical form."""


def _share(data):
    if data == WHOLE:
        return WHOLE
    if not isinstance(data, dict):
        raise ConditionsRefused(f"data {data!r} is neither {WHOLE!r} nor a share of the corpus")
    for field in SHARE_KINDS:
        if field not in data:
            raise ConditionsRefused(f"data is missing {field!r}")
    unknown = sorted(set(data) - set(SHARE_KINDS))
    if unknown:
        raise ConditionsRefused(f"data holds unknown field(s) {unknown}")
    share = {
        name: canon.coerce(data[name], kind, f"data.{name}") for name, kind in SHARE_KINDS.items()
    }
    if not 0.0 < share["percent"] < 100.0:
        raise ConditionsRefused(
            f"data.percent {share['percent']!r} is not strictly between 0 and 100; "
            f"the whole corpus is written {WHOLE!r}"
        )
    return share


def build(settings, declared, grain, data):
    """Canonical conditions from a plan's fixed settings.

    `declared` maps each setting the adapter declares to its type. A fixed setting the adapter
    does not declare is refused, naming it."""
    if not isinstance(settings, dict):
        raise ConditionsRefused("settings are not an object")
    coerced = {}
    for name in sorted(settings):
        if name not in declared:
            raise ConditionsRefused(f"setting {name!r} is not one the adapter declares")
        coerced[name] = canon.coerce(settings[name], declared[name], f"settings.{name}")
    if not isinstance(grain, str) or not grain:
        raise ConditionsRefused(f"grain {grain!r} is not a name")
    return {"settings": coerced, "grain": grain, "data": _share(data)}


def check(conditions):
    """Refuse conditions that are not in their written form (as far as it can be told without
    the adapter's declaration); return them."""
    if not isinstance(conditions, dict):
        raise ConditionsRefused("conditions are not an object")
    for field in FIELDS:
        if field not in conditions:
            raise ConditionsRefused(f"conditions are missing {field!r}")
    unknown = sorted(set(conditions) - set(FIELDS))
    if unknown:
        raise ConditionsRefused(f"conditions hold unknown field(s) {unknown}")
    if not isinstance(conditions["settings"], dict):
        raise ConditionsRefused("conditions.settings is not an object")
    if not isinstance(conditions["grain"], str) or not conditions["grain"]:
        raise ConditionsRefused(f"conditions.grain {conditions['grain']!r} is not a name")
    # compared as written, not with ==, under which 25 and 25.0 are one value
    if canon.canonical(_share(conditions["data"])) != canon.canonical(conditions["data"]):
        raise ConditionsRefused("conditions.data is not in its written form")
    canon.canonical(conditions)
    return conditions


def digest(conditions):
    """The 16-character digest that stands for these conditions in paths and commands."""
    return canon.hash_of(check(conditions)).removeprefix(canon.PREFIX)[:DIGEST_LENGTH]
