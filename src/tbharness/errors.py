"""Refusals.

The harness refuses rather than guesses: a missing field, a mismatched hash, an environment
that is not what its pin says. Every such refusal is a `Refusal`, raised with a message that
names the fault. `tbh` prints the message and exits with status 1.
"""


class Refusal(Exception):
    """The harness will not do what was asked; the message says why."""
