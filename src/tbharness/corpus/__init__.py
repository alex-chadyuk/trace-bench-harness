"""Corpora: how one is named, fetched, and given to a method process.

A corpus is one instance of the benchmark's dataset: a rung, a variant and a seed. Its name is
the dataset it is published in and its path there,

    <dataset>:instances/<rung>/<variant>/seed=<k>

and names it across every revision of the dataset and at both grains. The host marks are kept
under this name (`tbharness.host.marks`), so a corpus fetched again at another revision is the
same corpus to them. A share of a corpus cut for a study carries its parent's name.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..errors import Refusal

_DATASET = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_NAME = re.compile(r"([^:]+):instances/([^/]+)/([^/]+)/seed=(\d+)")


class CorpusRefused(Refusal):
    """A corpus is not named in the one form, or its files are not what its manifest says."""


@dataclass(frozen=True)
class Corpus:
    dataset: str
    rung: str
    variant: str
    seed: int

    def __post_init__(self):
        if not isinstance(self.dataset, str) or not _DATASET.fullmatch(self.dataset):
            raise CorpusRefused(f"dataset {self.dataset!r} is not written <owner>/<name>")
        for field in ("rung", "variant"):
            value = getattr(self, field)
            if not isinstance(value, str) or not _SEGMENT.fullmatch(value):
                raise CorpusRefused(f"{field} {value!r} cannot be part of a corpus's path")
        if type(self.seed) is not int or self.seed < 0:
            raise CorpusRefused(f"seed {self.seed!r} is not a non-negative integer")

    @property
    def path(self):
        """The corpus's folder inside its dataset."""
        return f"instances/{self.rung}/{self.variant}/seed={self.seed}"

    @property
    def name(self):
        return f"{self.dataset}:{self.path}"

    @classmethod
    def parse(cls, name):
        """The corpus a name names; the name must be in the one written form."""
        match = _NAME.fullmatch(name) if isinstance(name, str) else None
        if not match:
            raise CorpusRefused(
                f"{name!r} is not a corpus's name, <dataset>:instances/<rung>/<variant>/seed=<k>"
            )
        corpus = cls(match.group(1), match.group(2), match.group(3), int(match.group(4)))
        if corpus.name != name:
            raise CorpusRefused(f"{name!r} is not written in the one form, {corpus.name!r}")
        return corpus
