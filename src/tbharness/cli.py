"""The one command, `tbh`.

Every setting of every sub-command is a required argument with no default
(PRD Non-Negotiable 9, acceptance scenario 18). The rule is enforced where an
argument is registered: `StrictParser.add_argument` refuses anything that would
give a setting a value the caller did not type. Every parser in the package is
built here, by `build_parser`; `tests/test_no_defaults.py` fails on one built
anywhere else.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from . import __version__, hygiene

# argparse actions that give an option a value when it is left out
_IMPLICIT_VALUE_ACTIONS = frozenset(
    {"store_true", "store_false", "store_const", "append_const", "count"}
)
# nargs forms under which an argument may be left out
_OMITTABLE_NARGS = frozenset({argparse.OPTIONAL, argparse.ZERO_OR_MORE})
# actions that are not settings
_NOT_A_SETTING = frozenset({"help", "version"})


class SettingRefused(ValueError):
    """An argument was registered in a form that would let a setting be left out."""


class StrictParser(argparse.ArgumentParser):
    """An argument parser in which no setting can have a default."""

    def __init__(self, **kwargs):
        kwargs["allow_abbrev"] = False  # a setting is named in full, as its record will name it
        super().__init__(**kwargs)

    def add_argument(self, *names, **kwargs):
        if kwargs.get("action") in _NOT_A_SETTING:
            return super().add_argument(*names, **kwargs)
        label = "/".join(names)
        if "default" in kwargs:
            raise SettingRefused(f"{label}: a setting may not have a default")
        if kwargs.get("action") in _IMPLICIT_VALUE_ACTIONS:
            raise SettingRefused(
                f"{label}: action {kwargs['action']!r} gives the setting a value when it is left "
                "out; take the value as a required argument"
            )
        if kwargs.get("nargs") in _OMITTABLE_NARGS:
            raise SettingRefused(f"{label}: nargs {kwargs['nargs']!r} lets the setting be left out")
        if names[0].startswith("-") and kwargs.get("required") is not True:
            raise SettingRefused(f"{label}: an option must be registered with required=True")
        return super().add_argument(*names, **kwargs)

    def set_defaults(self, **kwargs):
        unexpected = sorted(set(kwargs) - {"handler"})
        if unexpected:
            raise SettingRefused(
                f"set_defaults may only bind a sub-command's handler, not {unexpected}"
            )
        super().set_defaults(**kwargs)


def _run_hygiene(args):
    offences = hygiene.check_tree(args.root)
    for offence in offences:
        print(offence)
    return 1 if offences else 0


def _register_hygiene(commands):
    parser = commands.add_parser(
        "hygiene",
        help="check a repository tree against the public-repository rules",
        description=(
            "Report every private identifier, patch file, generated-data file and infrastructure "
            "definition among the files git tracks or would not ignore. Exit status 1 if any."
        ),
    )
    parser.add_argument("--root", required=True, type=Path, help="the repository to check")
    parser.set_defaults(handler=_run_hygiene)


# One entry per sub-command; each takes the sub-command registry and adds its parser.
COMMANDS = (_register_hygiene,)


def build_parser():
    parser = StrictParser(
        prog="tbh",
        description="trace-bench-harness: benchmark algorithms on trace-bench datasets.",
    )
    parser.add_argument("--version", action="version", version=f"tbh {__version__}")
    commands = parser.add_subparsers(
        dest="command", required=True, parser_class=StrictParser, metavar="<command>"
    )
    for register in COMMANDS:
        register(commands)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.handler(args)
