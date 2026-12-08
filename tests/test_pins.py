"""The pin table: one scoring environment per benchmark version (Non-Negotiable 6), and one
more for a scenario the table gives an environment of its own (owner's ruling, 2026-12-06)."""

import re
from pathlib import Path

import pytest

from tbharness.bench import pins

ROOT = Path(__file__).resolve().parents[1]

TABLE = """
[versions."9.9.9"]
distribution = "trace-bench"
module = "tracebench"
repository = "https://example.org/bench"
commit = "0123456789abcdef0123456789abcdef01234567"
equivalent_commits = []
environment = "tbh-bench-9.9.9"
python = "3.11"
dataset = "someone/bench"
dataset_revision = "v9"
headline = "scoring/headline.py"

[versions."9.9.9".programs]
structure = "scoring/structure/program.py"
ranking = "scoring/ranking/program.py"
graphs = "scoring/ranking/program.py"

[versions."9.9.9".scenario_environments]
"""
# Two scenarios scored in one environment of their own.
OWN = """
[versions."9.9.9".scenario_environments.ranking]
environment = "tbh-bench-9.9.9-ranking"
python = "3.12"

[versions."9.9.9".scenario_environments.graphs]
environment = "tbh-bench-9.9.9-ranking"
python = "3.12"
"""
WITH_OWN = TABLE.replace('[versions."9.9.9".scenario_environments]\n', OWN)


def _checkout(tmp_path, text):
    (tmp_path / "benchmarks").mkdir()
    (tmp_path / pins.PINS_FILE).write_text(text, encoding="utf-8")
    return tmp_path


def test_a_complete_table_loads(tmp_path):
    pin = pins.pin(_checkout(tmp_path, TABLE), "9.9.9")
    assert pin.commit == "0123456789abcdef0123456789abcdef01234567"
    assert str(pin.folder) == "benchmarks/9.9.9"
    assert str(pin.program("structure")) == "scoring/structure/program.py"


@pytest.mark.parametrize("field", pins.FIELDS)
def test_a_missing_field_is_refused_naming_it(tmp_path, field):
    if field == "programs":
        text = TABLE.replace('[versions."9.9.9".programs]', '[versions."9.9.9".other]')
    elif field == "scenario_environments":
        text = TABLE.replace('[versions."9.9.9".scenario_environments]', "")
    else:
        text = "\n".join(line for line in TABLE.splitlines() if not line.startswith(f"{field} ="))
    with pytest.raises(pins.PinRefused, match=f"missing '{field}'"):
        pins.load(_checkout(tmp_path, text))


def test_an_unknown_field_is_refused(tmp_path):
    text = TABLE.replace('module = "tracebench"', 'module = "tracebench"\nbranch = "main"')
    with pytest.raises(pins.PinRefused, match="unknown field.*branch"):
        pins.load(_checkout(tmp_path, text))


def test_a_short_commit_is_refused(tmp_path):
    text = TABLE.replace("0123456789abcdef0123456789abcdef01234567", "0123456")
    with pytest.raises(pins.PinRefused, match="not a full commit hash"):
        pins.load(_checkout(tmp_path, text))


def test_an_unpinned_version_is_refused_naming_the_pinned_ones(tmp_path):
    with pytest.raises(pins.PinRefused, match=r"'1.0.0' is not pinned.*9.9.9"):
        pins.pin(_checkout(tmp_path, TABLE), "1.0.0")


def test_a_scenario_without_a_program_is_refused(tmp_path):
    with pytest.raises(pins.PinRefused, match="no scoring program for scenario 'rootcause'"):
        pins.pin(_checkout(tmp_path, TABLE), "9.9.9").program("rootcause")


# ---- a scenario scored in an environment of its own ----


def test_a_scenario_is_scored_in_its_versions_environment_unless_the_table_gives_it_one(tmp_path):
    pin = pins.pin(_checkout(tmp_path, WITH_OWN), "9.9.9")
    own = pin.scored_in("structure")
    assert (own.name, own.python, str(own.recipe)) == (
        "tbh-bench-9.9.9",
        "3.11",
        "benchmarks/9.9.9",
    )
    assert own == pin.own and own.pin is pin
    for scenario in ("ranking", "graphs"):
        other = pin.scored_in(scenario)
        assert (other.name, other.python) == ("tbh-bench-9.9.9-ranking", "3.12")
        assert str(other.recipe) == "benchmarks/9.9.9/tbh-bench-9.9.9-ranking"
        assert other.pin is pin
    # two scenarios that name one environment have one environment
    assert [e.name for e in pin.environments()] == ["tbh-bench-9.9.9", "tbh-bench-9.9.9-ranking"]


def test_a_version_with_no_scenario_environment_has_one_environment(tmp_path):
    pin = pins.pin(_checkout(tmp_path, TABLE), "9.9.9")
    assert pin.environments() == [pin.own]
    assert pin.scored_in("ranking") == pin.own


def test_the_environment_of_a_scenario_without_a_program_is_refused(tmp_path):
    with pytest.raises(pins.PinRefused, match="no scoring program for scenario 'rootcause'"):
        pins.pin(_checkout(tmp_path, WITH_OWN), "9.9.9").scored_in("rootcause")


@pytest.mark.parametrize(
    ("old", "new", "refusal"),
    [
        ("scenario_environments.graphs]", "scenario_environments.rootcause]", "no scoring program"),
        ('python = "3.12"\n\n[', 'python = "3.13"\n\n[', "is given Python 3.13 and Python 3.12"),
        ('python = "3.12"\n\n[', 'python = "3.12.4"\n\n[', "not a minor version of Python"),
        ('python = "3.12"\n\n[', "\n[", "ranking is missing 'python'"),
        ('python = "3.12"\n\n[', 'python = "3.12"\nnumpy = "2.4"\n\n[', "unknown field.*numpy"),
        (
            'environment = "tbh-bench-9.9.9-ranking"\npython = "3.12"\n\n[',
            'environment = "tbh-bench-9.9.9"\npython = "3.12"\n\n[',
            "names the version's own environment",
        ),
        ('python = "3.11"', 'python = "3"', "not a minor version of Python"),
    ],
)
def test_a_faulty_scenario_environment_is_refused_naming_the_fault(tmp_path, old, new, refusal):
    assert old in WITH_OWN
    with pytest.raises(pins.PinRefused, match=refusal):
        pins.load(_checkout(tmp_path, WITH_OWN.replace(old, new, 1)))


# ---- this repository's own table ----


def _environments():
    """Every scoring environment of this repository's table."""
    return [e for pin in pins.load(ROOT).values() for e in pin.environments()]


def _locked(environment):
    lines = (ROOT / environment.recipe / "environment.lock").read_text().splitlines()
    return [line for line in lines if line and not line.startswith("#")]


def test_every_pinned_version_has_its_folder_and_programs():
    for version, pin in pins.load(ROOT).items():
        assert (ROOT / pin.headline).is_file(), version
        for scenario in pin.programs:
            assert (ROOT / pin.program(scenario)).is_file(), f"{version}: {scenario}"
    for environment in _environments():
        for name in ("environment.yml", "environment.lock", "build.sh"):
            assert (ROOT / environment.recipe / name).is_file(), f"{environment.name}: {name}"


def test_the_build_script_repeats_the_pin():
    """`build.sh` can be read and run on its own, so it repeats three values of the table."""
    for environment in _environments():
        script = (ROOT / environment.recipe / "build.sh").read_text(encoding="utf-8")
        given = dict(re.findall(r'^(name|repository|commit)="([^"]+)"$', script, re.M))
        assert given == {
            "name": environment.name,
            "repository": environment.pin.repository,
            "commit": environment.pin.commit,
        }, environment.name
        assert "--no-deps" in script, environment.name


def test_the_recipe_names_the_environment_its_interpreter_and_not_the_benchmark():
    for environment in _environments():
        recipe = (ROOT / environment.recipe / "environment.yml").read_text(encoding="utf-8")
        assert f"\nname: {environment.name}\n" in recipe, environment.name
        assert re.findall(r"^  - python=(\S+)$", recipe, re.M) == [environment.python]
        lines = _locked(environment)
        assert lines and all(re.fullmatch(r"[A-Za-z0-9_.-]+==[0-9][^\s]*", line) for line in lines)
        locked = [line.split("==")[0].lower().replace("_", "-") for line in lines]
        assert environment.pin.distribution not in locked, (
            f"{environment.name}: the benchmark is installed by build.sh"
        )


def test_a_scenarios_environment_differs_from_its_versions_in_the_interpreter_alone():
    """The exception is for the interpreter (owner's ruling, 2026-12-06): a scenario's own
    environment holds the packages of its version's environment, at the same versions."""
    for pin in pins.load(ROOT).values():
        for environment in pin.environments()[1:]:
            assert environment.python != pin.python, environment.name
            assert _locked(environment) == _locked(pin.own), environment.name


def test_no_two_environments_share_a_name():
    names = [environment.name for environment in _environments()]
    assert len(names) == len(set(names))


def test_root_cause_is_scored_under_the_interpreter_its_landed_scores_were_computed_with():
    pin = pins.pin(ROOT, "0.3.0")
    assert (
        pin.scored_in("structure-population").name,
        pin.scored_in("structure-population").python,
    ) == (
        "tbh-bench-0.3.0",
        "3.11",
    )
    assert (pin.scored_in("rootcause-case").name, pin.scored_in("rootcause-case").python) == (
        "tbh-bench-0.3.0-rootcause",
        "3.12",
    )


def test_five_scenarios_are_scored_by_two_programs_in_two_environments():
    """Owner's rulings, 2026-12-06 and 2026-12-07: a scenario is one truth and one scorer.
    A scoring program holds the calls of every scenario of its family, and the three
    root-cause scenarios name one environment."""
    pin = pins.pin(ROOT, "0.3.0")
    structure = ("structure-population", "structure-sequence")
    rootcause = ("rootcause-case", "rootcause-trace", "rootcause-servicegraph")
    assert sorted(pin.programs) == sorted(structure + rootcause)
    assert {str(pin.program(name)) for name in structure} == {"scoring/structure/program.py"}
    assert {str(pin.program(name)) for name in rootcause} == {"scoring/rootcause/program.py"}
    assert {pin.scored_in(name).name for name in structure} == {"tbh-bench-0.3.0"}
    assert {pin.scored_in(name).name for name in rootcause} == {"tbh-bench-0.3.0-rootcause"}
    assert len(pin.environments()) == 2
