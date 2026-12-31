"""Shared test set-up.

Tests that run a scoring program for real need a scoring environment, which is a conda
environment built by `tbh bench env build`, and one more for a scenario that is scored in
an environment of its own. On a machine that has not built them those tests are skipped and
say so. With `--require-scoring-env` (the test workflow's scoring job) a missing
environment is a failure instead.

Tests that run a container need a container runtime on Linux (`tests/test_containers.py`).
Without one they are skipped and say so; with `--require-container-runtime` (the test
workflow) a missing runtime is a failure.

A container test of a process that ends by a kill hands over what the harness said the
runtime's memory flag did (`memory_flags`), and the run prints it at its end.
"""

from pathlib import Path

import pytest

from tbharness.bench import envs, pins

ROOT = Path(__file__).resolve().parents[1]
MEMORY_FLAGS = pytest.StashKey[list]()


def pytest_addoption(parser):
    parser.addoption(
        "--require-scoring-env",
        action="store_true",
        help="fail, instead of skipping, when a scoring environment is not built",
    )
    parser.addoption(
        "--require-container-runtime",
        action="store_true",
        help="fail, instead of skipping, when no container runtime can be reached",
    )


@pytest.fixture(scope="session", params=sorted(pins.load(ROOT)))
def scoring_pin(request):
    """Each pinned benchmark version whose scoring environments are all built and pass their
    check: the version's own, and the one of every scenario that is scored in another."""
    pin = pins.pin(ROOT, request.param)
    try:
        for environment in pin.environments():
            envs.check(environment)
    except envs.EnvironmentRefused as refusal:
        if request.config.getoption("--require-scoring-env"):
            raise
        pytest.skip(f"needs a scoring environment: {refusal}")
    return pin


@pytest.fixture
def memory_flags(request):
    """A list a container test adds a line to where a process ended by a kill: what the
    harness said the runtime's memory flag did. The lines are printed when the run ends,
    for a test that passed too."""
    return request.config.stash.setdefault(MEMORY_FLAGS, [])


def pytest_terminal_summary(terminalreporter, config):
    said = config.stash.get(MEMORY_FLAGS, [])
    if said:
        terminalreporter.section("a process ended by a kill: the runtime's memory flag")
        for line in said:
            terminalreporter.line(line)
