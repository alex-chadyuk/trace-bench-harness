"""The scoring programs, as far as they can be tested without a scoring environment.

A scoring program is a plain file run by a scoring environment's interpreter. It cannot use the
harness's strict parser, because it never imports the harness, so the rule that every setting
is a required argument (Non-Negotiable 9, scenario 18) is checked here from outside: by reading
each program's source, and by running each one with one argument left out.

Tests that run a program for real are in `tests/test_scoring_env.py`."""

import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCORING = ROOT / "scoring"
CHECKS = ROOT / "checks"  # scripts that drive the command; held to the same rule on arguments
PROGRAMS = sorted(
    path
    for folder in (SCORING, CHECKS)
    for path in folder.rglob("*.py")
    if 'if __name__ == "__main__":' in path.read_text()
)
ALLOWED_THIRD_PARTY = {"numpy", "tracebench"}


def _name(path):
    return str(path.relative_to(ROOT))


def _tree(path):
    return ast.parse(path.read_text(encoding="utf-8"))


def _add_argument_calls(path):
    for node in ast.walk(_tree(path)):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_argument"
        ):
            yield node


def _options(path):
    return [call.args[0].value for call in _add_argument_calls(path)]


def test_there_are_scoring_programs():
    names = [_name(path) for path in PROGRAMS]
    assert "scoring/structure/program.py" in names
    assert "scoring/rootcause/program.py" in names
    assert "scoring/headline.py" in names
    assert "checks/rescore_public.py" in names


@pytest.mark.parametrize("path", sorted(SCORING.rglob("*.py")), ids=_name)
def test_a_scoring_file_imports_only_the_library_numpy_and_the_benchmark(path):
    siblings = {p.stem for p in path.parent.glob("*.py")}
    imported = set()
    for node in ast.walk(_tree(path)):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{_name(path)}: a relative import"
            imported.add(node.module.split(".")[0])
    foreign = imported - set(sys.stdlib_module_names) - ALLOWED_THIRD_PARTY - siblings
    assert not foreign, f"{_name(path)} imports {sorted(foreign)}"
    assert "tbharness" not in imported


@pytest.mark.parametrize("path", PROGRAMS, ids=_name)
def test_every_argument_is_registered_as_required(path):
    calls = list(_add_argument_calls(path))
    assert calls, _name(path)
    for call in calls:
        option = call.args[0].value
        keywords = {keyword.arg: keyword.value for keyword in call.keywords}
        assert option.startswith("--"), f"{_name(path)}: {option} is positional"
        required = keywords.get("required")
        assert isinstance(required, ast.Constant) and required.value is True, (
            f"{_name(path)}: {option} is not registered with required=True"
        )
        assert not {"default", "nargs", "action", "const"} & set(keywords), (
            f"{_name(path)}: {option} could be left out or given a value it was not passed"
        )


@pytest.mark.parametrize("path", sorted([*SCORING.rglob("*.py"), *CHECKS.rglob("*.py")]), ids=_name)
def test_a_scoring_file_holds_no_default(path):
    offenders = [
        f"{_name(path)}:{number}: {line.strip()}"
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"\bdefault\s*=", line)
    ]
    assert not offenders, "\n".join(offenders)


def _omission_cases():
    for path in PROGRAMS:
        options = _options(path)
        for left_out in options:
            yield pytest.param(path, options, left_out, id=f"{_name(path)} without {left_out}")


@pytest.mark.parametrize(("path", "options", "left_out"), list(_omission_cases()))
def test_an_argument_left_out_is_refused_naming_it(path, options, left_out, tmp_path):
    """Run by this environment's interpreter, which holds no benchmark: a program reads its
    arguments before it loads the benchmark, so the refusal needs none."""
    argv = [str(path)]
    for option in options:
        if option != left_out:
            argv += [option, "score_corpus" if option == "--call" else str(tmp_path / "x")]
    done = subprocess.run([sys.executable, "-E", "-s", "-B", *argv], capture_output=True, text=True)
    assert done.returncode == 2
    assert f"required: {left_out}" in done.stderr


@pytest.mark.parametrize("path", PROGRAMS, ids=_name)
def test_an_abbreviated_argument_is_refused(path, tmp_path):
    argv = [str(path)]
    for option in _options(path):
        argv += [option[:-1], str(tmp_path / "x")]
    done = subprocess.run([sys.executable, "-E", "-s", "-B", *argv], capture_output=True, text=True)
    assert done.returncode == 2
