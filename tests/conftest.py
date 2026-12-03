"""Shared test set-up.

Tests that run a scoring program for real need a scoring environment, which is a conda
environment built by `tbh bench env build`. On a machine that has not built it those tests are
skipped and say so. With `--require-scoring-env` (the test workflow's scoring job) a missing
environment is a failure instead.

Tests that run a container need a container runtime on Linux (`tests/test_containers.py`).
Without one they are skipped and say so; with `--require-container-runtime` (the test
workflow) a missing runtime is a failure.
"""

from pathlib import Path

import pytest

from tbharness.bench import envs, pins

ROOT = Path(__file__).resolve().parents[1]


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
    """Each pinned benchmark version whose scoring environment is built and passes its check."""
    pin = pins.pin(ROOT, request.param)
    try:
        envs.check(pin)
    except envs.EnvironmentRefused as refusal:
        if request.config.getoption("--require-scoring-env"):
            raise
        pytest.skip(f"needs a scoring environment: {refusal}")
    return pin
