"""Scenarios: what is predicted, in which files, and how each file is scored.

A scenario is a module of this package (`base` describes what one supplies). Scenarios are
found by scanning the package, so a new one adds a module here and a scoring program under
`scoring/`, and edits no existing file (PRD Goal 5; acceptance scenario 5).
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
