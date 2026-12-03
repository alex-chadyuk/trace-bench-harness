"""`tbh fetch`: fetch a corpus, in tiers."""

import json
from pathlib import Path

from .. import launch
from ..bench import pins
from ..cli import add_group
from ..corpus import Corpus
from ..corpus.fetch import Fetcher, from_dataset_host
from ..host import marks


def _corpus(args, pin):
    return Corpus(pin.dataset, args.rung, args.variant, args.seed)


def _fetcher(args):
    args.cache.mkdir(parents=True, exist_ok=True)
    return Fetcher(args.cache, from_dataset_host)


def _done(corpus, tier, folder, **more):
    print(json.dumps({"corpus": corpus.name, "tier": tier, "folder": str(folder), **more}))
    return 0


def _run_method(args):
    pin = pins.pin(args.root, args.benchmark)
    corpus = _corpus(args, pin)
    folder, files = _fetcher(args).fetch_method(
        corpus, pin.dataset_revision, pin.version, args.reads
    )
    return _done(corpus, "method", folder, files=len(files))


def _run_prior(args):
    pin = pins.pin(args.root, args.benchmark)
    corpus = _corpus(args, pin)
    folder = _fetcher(args).fetch_prior(corpus, pin.dataset_revision, pin.version)
    return _done(corpus, "prior", folder)


def _run_truth(args):
    pin = pins.pin(args.root, args.benchmark)
    corpus = _corpus(args, pin)
    folder = _fetcher(args).fetch_truth(
        corpus, pin.dataset_revision, pin.version, marks.of_this_host(), launch.now()
    )
    return _done(corpus, "truth", folder)


def _common(parser):
    parser.add_argument("--root", required=True, type=Path, help="the harness checkout")
    parser.add_argument("--benchmark", required=True, help="the benchmark version, e.g. 0.3.0")
    parser.add_argument("--rung", required=True, help="the corpus's rung, e.g. xs")
    parser.add_argument("--variant", required=True, help="the corpus's variant, e.g. latent")
    parser.add_argument("--seed", required=True, type=int, help="the corpus's seed")
    parser.add_argument(
        "--cache", required=True, type=Path, help="the folder corpora are fetched to"
    )


def register(commands):
    fetch = commands.add_parser(
        "fetch",
        help="fetch a corpus, in tiers",
        description=(
            "A corpus is fetched from the dataset its benchmark version is published in, at "
            "the pinned revision, and every file is checked against the corpus's manifest. "
            "Truth is fetched through one door, which first marks the host."
        ),
    )
    group = add_group(fetch, "tier")

    method = group.add_parser(
        "method",
        help="fetch the files a method may read, under the paths named",
        description=(
            "Fetches the corpus's manifest first and alone. A path that is not method-readable "
            "is refused before anything else is asked for."
        ),
    )
    _common(method)
    method.add_argument(
        "--reads",
        required=True,
        nargs="+",
        help="the corpus paths an entry declares it reads, e.g. views/end-request",
    )
    method.set_defaults(handler=_run_method)

    prior = group.add_parser(
        "prior",
        help="fetch the two deployment-topology files; does not mark the host",
    )
    _common(prior)
    prior.set_defaults(handler=_run_prior)

    truth = group.add_parser(
        "truth",
        help="mark this host as holding truth for the corpus, then fetch all of it",
        description=(
            "Refused on a host that has run a method for the corpus. The mark is set and "
            "flushed to disk before the first file is asked for, and is never removed: no "
            "method process for the corpus is started on this host afterwards."
        ),
    )
    _common(truth)
    truth.set_defaults(handler=_run_truth)
