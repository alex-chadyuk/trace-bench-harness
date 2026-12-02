# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench (MIT) -- see NOTICE
# Adapted from alex-chadyuk/trace-cmi-bench@f54776a (MIT) -- see NOTICE
"""Acceptance scenario 18 (Non-Negotiable 9): given any sub-command and any one of its
settings, invoking it with that setting left out is refused, naming the setting.

Three layers. The parser refuses to register a setting that could be left out. Every
sub-command the command has is then exercised, one omitted setting at a time. And the source
is scanned, so that no parser is built outside the factory and no `default=` appears."""

import argparse
import re
from pathlib import Path

import pytest

from tbharness import cli

SRC = Path(__file__).resolve().parents[1] / "src" / "tbharness"


def _parser_chains(parser, above=()):
    """Every leaf sub-command as the chain of (name, parser) pairs that leads to it."""
    chain = (*above, parser)
    registries = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not registries:
        yield chain
        return
    for registry in registries:
        for child in registry.choices.values():
            yield from _parser_chains(child, chain)


def _settings(parser):
    return [
        action
        for action in parser._actions
        if not isinstance(
            action, argparse._HelpAction | argparse._VersionAction | argparse._SubParsersAction
        )
    ]


def _placeholder(action):
    if action.choices:
        value = str(next(iter(action.choices)))
    elif action.type in (int, float):
        value = "1"
    else:
        value = "x"
    count = action.nargs if isinstance(action.nargs, int) else 1
    return [value] * count


def _segments(chain):
    """The full argument list of one leaf sub-command, as (setting label or None, tokens)."""
    segments = []
    for depth, parser in enumerate(chain):
        if depth:
            segments.append((None, [parser.prog.split()[-1]]))
        for action in _settings(parser):
            if action.option_strings:
                flag = action.option_strings[0]
                segments.append((flag, [flag, *_placeholder(action)]))
            else:
                segments.append((action.dest, _placeholder(action)))
    return segments


def _cases():
    for chain in _parser_chains(cli.build_parser()):
        segments = _segments(chain)
        for index, (label, _) in enumerate(segments):
            if label is not None:
                yield pytest.param(segments, index, id=f"{chain[-1].prog} without {label}")


def _argv(segments, leave_out=None):
    return [t for i, (_, tokens) in enumerate(segments) if i != leave_out for t in tokens]


def test_every_sub_command_has_at_least_one_setting_under_test():
    assert list(_cases()), "no sub-command setting was found to test"


@pytest.mark.parametrize(("segments", "index"), list(_cases()))
def test_a_setting_left_out_is_refused_naming_it(segments, index, capsys):
    cli.build_parser().parse_args(_argv(segments))  # the full line parses
    capsys.readouterr()
    with pytest.raises(SystemExit) as stop:
        cli.build_parser().parse_args(_argv(segments, leave_out=index))
    assert stop.value.code == 2
    assert segments[index][0] in capsys.readouterr().err


def test_no_sub_command_named_is_refused(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.build_parser().parse_args([])
    assert stop.value.code == 2
    assert "<command>" in capsys.readouterr().err


REFUSED_FORMS = {
    "an option with a default": (("--tau",), {"required": True, "default": 0.5}),
    "a positional with a default": (("tau",), {"default": 0.5}),
    "an option that is not required": (("--tau",), {}),
    "an option with required=False": (("--tau",), {"required": False}),
    "a flag that is false when absent": (("--fast",), {"action": "store_true"}),
    "a flag that is true when absent": (("--slow",), {"action": "store_false"}),
    "a counter": (("--verbose",), {"action": "count"}),
    "a constant": (("--mode",), {"action": "store_const", "const": "x"}),
    "an optional positional": (("tau",), {"nargs": "?"}),
    "a possibly empty list": (("--seeds",), {"required": True, "nargs": "*"}),
}


@pytest.mark.parametrize("form", sorted(REFUSED_FORMS))
def test_the_parser_refuses_to_register(form):
    names, kwargs = REFUSED_FORMS[form]
    with pytest.raises(cli.SettingRefused):
        cli.StrictParser(prog="t").add_argument(*names, **kwargs)


def test_the_parser_accepts_required_settings():
    parser = cli.StrictParser(prog="t")
    parser.add_argument("--tau", required=True, type=float)
    parser.add_argument("--seeds", required=True, type=int, nargs="+")
    parser.add_argument("corpus")
    args = parser.parse_args(["c", "--tau", "0.5", "--seeds", "0", "1"])
    assert (args.tau, args.seeds, args.corpus) == (0.5, [0, 1], "c")


def test_set_defaults_binds_only_the_handler():
    parser = cli.StrictParser(prog="t")
    parser.set_defaults(handler=print)
    with pytest.raises(cli.SettingRefused):
        parser.set_defaults(tau=0.5)


def test_an_abbreviated_setting_is_refused():
    parser = cli.StrictParser(prog="t")
    parser.add_argument("--threshold", required=True)
    with pytest.raises(SystemExit):
        parser.parse_args(["--thresh", "1"])


def test_sub_commands_inherit_the_strict_parser():
    for chain in _parser_chains(cli.build_parser()):
        assert all(isinstance(parser, cli.StrictParser) for parser in chain)


DEFAULT_RE = re.compile(r"\bdefault\s*=")


def test_the_source_holds_no_default_and_no_other_parser():
    offenders = []
    for path in sorted(SRC.rglob("*.py")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            where = f"{path.relative_to(SRC)}:{number}: {line.strip()}"
            if DEFAULT_RE.search(line):
                offenders.append(where)
            if "ArgumentParser(" in line and path.name != "cli.py":
                offenders.append(where)
    assert not offenders, "\n".join(offenders)
