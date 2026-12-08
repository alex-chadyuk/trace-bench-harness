"""A scoring environment is refused unless it holds exactly the pinned benchmark
(Non-Negotiable 6, acceptance scenario 37).

These tests judge reports of what an environment holds, written out by hand, so they run with
no scoring environment built. `tests/test_scoring_env.py` checks a real one."""

import dataclasses
from pathlib import Path

import pytest

from tbharness.bench import envs, pins

ROOT = Path(__file__).resolve().parents[1]
PIN = pins.pin(ROOT, sorted(pins.load(ROOT))[0])
OWN = PIN.own

GOOD = {
    "python": "3.11.0",
    "prefix": "/envs/bench",
    "n_distributions": 1,
    "providers": [PIN.distribution],
    "direct_url": {"url": PIN.repository, "vcs_info": {"vcs": "git", "commit_id": PIN.commit}},
    "distribution_version": PIN.version,
    "module_version": PIN.version,
    "module_file": f"/envs/bench/lib/python3.11/site-packages/{PIN.module}/__init__.py",
    "numpy": "2.4.6",
}

WRONG = {
    "no benchmark installed": ({"n_distributions": 0}, "exactly one"),
    "two benchmark distributions": ({"n_distributions": 2}, "exactly one"),
    "a second provider of the module": (
        {"providers": ["other-bench", PIN.distribution]},
        "not by trace-bench alone",
    ),
    "another commit": (
        {"direct_url": {"url": PIN.repository, "vcs_info": {"commit_id": "0" * 40}}},
        "installed commit is",
    ),
    "an equivalent commit, which is still not the pin": (
        {
            "direct_url": {
                "url": PIN.repository,
                "vcs_info": {"commit_id": PIN.equivalent_commits[0]},
            }
        },
        "installed commit is",
    ),
    "another repository": (
        {"direct_url": {"url": "https://example.org/fork", "vcs_info": {"commit_id": PIN.commit}}},
        "installed from https://example.org/fork",
    ),
    "an editable install": (
        {"direct_url": {"url": "file:///somewhere", "dir_info": {"editable": True}}},
        "editable install",
    ),
    "installed from an index, with no commit": (
        {"direct_url": None},
        "not installed from a commit",
    ),
    "another version": ({"module_version": "0.4.0"}, "module version is 0.4.0"),
    "another minor version of Python": (
        {"python": "3.12.0"},
        "its interpreter is Python 3.12.0, the pin is Python 3.11",
    ),
    "a minor version that only starts with the pin's": (
        {"python": "3.110.0"},
        "its interpreter is Python 3.110.0",
    ),
    "the module loaded from elsewhere": (
        {"module_file": "/elsewhere/tracebench/__init__.py"},
        "outside the environment",
    ),
}


def test_an_environment_that_matches_its_pin_has_no_problem():
    assert envs.problems(GOOD, OWN) == []


def test_a_scenarios_environment_is_held_to_its_own_interpreter():
    """What passes as the version's environment is refused as the root-cause scenario's,
    and the other way round: the two differ in the interpreter."""
    scenario = PIN.scored_in("rootcause-case")
    assert scenario.name != OWN.name
    found = envs.problems(GOOD, scenario)
    assert len(found) == 1 and "the pin is Python 3.12" in found[0]
    assert envs.problems({**GOOD, "python": "3.12.16"}, scenario) == []
    assert envs.problems({**GOOD, "python": "3.12.16"}, OWN) != []


@pytest.mark.parametrize("case", sorted(WRONG))
def test_an_environment_that_differs_from_its_pin_is_refused_naming_how(case):
    changed, expected = WRONG[case]
    found = envs.problems({**GOOD, **changed}, OWN)
    assert found, case
    assert any(expected in problem for problem in found), found


def test_an_environment_that_is_not_built_is_refused():
    nowhere = dataclasses.replace(OWN, name="tbh-bench-that-nobody-built")
    with pytest.raises(envs.EnvironmentRefused, match="tbh bench env build .* --scenario"):
        envs.interpreter(nowhere)
    with pytest.raises(envs.EnvironmentRefused):
        envs.check(nowhere)
