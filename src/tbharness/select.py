# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench (MIT) -- see NOTICE
# Adapted from alex-chadyuk/trace-cmi-bench@f54776a (MIT) -- see NOTICE
"""Choosing on validation: the rule a plan names, applied by the harness.

A plan states what is swept, over which values, and how the winner is picked (PRD
Non-Negotiable 8). The candidates are every combination of the swept settings' values with
every value of the cut. Each is scored on validation, and the rule picks one.

The one rule registered so far is the earlier harness's: the candidate with the largest value
of the plan's metric, ties broken in the order the plan lists (`freeze.select_cells` there:
the larger F1, then the smaller N, then the smaller c, then the larger cut). The one cut rule
is its `select.select_edges`: an edge is kept when its score is strictly above the cut. The
cut itself is applied by the scenario (`scenarios.<name>.cut`), on its own prediction format.

A plan's tie-breaks must name every swept setting and the cut, where either has more than one
value, so that no choice is left to the order candidates happened to be scored in.
"""

from __future__ import annotations

from .errors import Refusal

ARG_MAX = "arg-max"
RULES = (ARG_MAX,)
STRICTLY_ABOVE = "strictly-above"
CUT_RULES = (STRICTLY_ABOVE,)
CUT = "cut"
SMALLER, LARGER, FIRST, LAST = "smaller", "larger", "first", "last"
PREFERENCES = (SMALLER, LARGER, FIRST, LAST)


class SelectionRefused(Refusal):
    """A selection rule is incomplete, or has nothing to choose among."""


def _is_number(value):
    return isinstance(value, int | float) and not isinstance(value, bool)


def check_ties(ties, listed, what):
    """Refuse tie-breaks that leave a choice open. `listed` maps each swept setting, and
    `CUT` where there is a cut, to the values the plan lists for it."""
    if not isinstance(ties, list):
        raise SelectionRefused(f"{what}.ties is not a list")
    named = []
    for index, tie in enumerate(ties):
        where = f"{what}.ties[{index}]"
        if not isinstance(tie, dict) or sorted(tie) != ["by", "prefer"]:
            raise SelectionRefused(f"{where} does not hold exactly 'by' and 'prefer'")
        if tie["by"] not in listed:
            raise SelectionRefused(
                f"{where}: {tie['by']!r} is neither a swept setting nor {CUT!r} ({sorted(listed)})"
            )
        if tie["by"] in named:
            raise SelectionRefused(f"{where}: {tie['by']!r} is named twice")
        if tie["prefer"] not in PREFERENCES:
            raise SelectionRefused(f"{where}: prefer is not one of {PREFERENCES}")
        if tie["prefer"] in (SMALLER, LARGER) and not all(map(_is_number, listed[tie["by"]])):
            raise SelectionRefused(
                f"{where}: {tie['by']!r} has values that are not numbers; prefer "
                f"{FIRST!r} or {LAST!r}, by the order the plan lists them"
            )
        named.append(tie["by"])
    for name in sorted(listed):
        if len(listed[name]) > 1 and name not in named:
            raise SelectionRefused(
                f"{what}.ties does not say how a tie over {name!r} is broken; every swept "
                "setting and the cut is named there"
            )
    return ties


def _key(row, ties, listed):
    key = [row["value"]]
    for tie in ties:
        value = row[CUT] if tie["by"] == CUT else row["settings"][tie["by"]]
        if tie["prefer"] in (FIRST, LAST):
            value = listed[tie["by"]].index(value)
        key.append(-value if tie["prefer"] in (SMALLER, FIRST) else value)
    return tuple(key)


def choose(rule, rows, ties, listed):
    """The row the rule picks. A row is `{"settings": {swept setting: value}, "cut": value or
    None, "value": the metric on validation, ...}`."""
    if rule != ARG_MAX:
        raise SelectionRefused(f"selection rule {rule!r} is not one of {RULES}")
    if not rows:
        raise SelectionRefused("no candidate was scored; nothing can be chosen")
    for row in rows:
        if not _is_number(row["value"]) or row["value"] != row["value"]:
            raise SelectionRefused(f"a candidate's metric is {row['value']!r}, not a number")
    return max(rows, key=lambda row: _key(row, ties, listed))
