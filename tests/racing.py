"""The two sides of the race in `tests/test_marks.py`, as functions a new process can import.

Each waits at a barrier, so that both reach the marks folder's lock together, then does what
the harness does: one opens the truth door, the other passes a method launch's admission."""

import time

from tbharness import launch
from tbharness.corpus import fetch
from tbharness.errors import Refusal
from tbharness.host import marks

NAME = "someone/bench:instances/xs/latent/seed=0"
NOW = "2026-12-03T10:00:00Z"


def fetch_truth(root, barrier, results):
    barrier.wait(timeout=30)
    try:
        fetch.open_door(marks.Marks(root), NAME, "a test", NOW)
    except Refusal:
        results.put(("truth", "refused"))
    else:
        results.put(("truth", "passed"))


def launch_method(root, barrier, results):
    barrier.wait(timeout=30)
    try:
        # the preflight takes a moment, during which the lock is held
        launch.admit(marks.Marks(root), NAME, "off cloud", NOW, lambda: time.sleep(0.05))
    except Refusal:
        results.put(("method", "refused"))
    else:
        results.put(("method", "passed"))
