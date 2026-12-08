"""Scenarios: what is predicted, in which files, and how each file is scored.

A scenario is one truth and one scorer, and its name alone says which (owner's ruling,
2026-12-06). It is a module of this package (`base` describes what one supplies), named as
the scenario with `_` for `-`. Scenarios are found by scanning the package, so a new one adds
a module here and, where its scorer is not a call of a program already there, a scoring
program under `scoring/`, and edits no existing file (PRD Goal 5; acceptance scenario 5).

The benchmark's pin table names a scoring program for five scenarios (`benchmarks/pins.toml`):
`structure-population`, `structure-sequence`, `rootcause-case`, `rootcause-trace` and
`rootcause-servicegraph`. A module is here for each one a method program can be run for
today; the others have landed results of the earlier harness and no adapter yet.
"""

from __future__ import annotations

import importlib
import pkgutil

from ..errors import Refusal

_NOT_A_SCENARIO = ("base",)


class ScenarioRefused(Refusal):
    """No such scenario, or a scenario is asked for something it does not declare."""


def every():
    """`{name: module}` for every scenario of this harness."""
    found = {}
    for info in pkgutil.iter_modules(__path__):
        if info.name in _NOT_A_SCENARIO:
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        found[module.NAME] = module
    return found


def of(name):
    """The scenario called `name`."""
    known = every()
    if name not in known:
        raise ScenarioRefused(f"{name!r} is not a scenario of this harness; it has {sorted(known)}")
    return known[name]
