"""The benchmark's own five-seed summary, on given vectors: benchmark versions 0.3.x.

    <scoring environment's python> scoring/headline.py --vectors FILE --out FILE

`tbh bench check-summary` runs this when a benchmark version's scoring environment is added,
to check the harness's five-seed summary against the benchmark's `headline` bit for bit.

--vectors holds `{"vectors": [[<hexadecimal float>, ...], ...]}`. For each vector the output
holds what `tracebench.score.headline` returns for per-seed results `[{"value": v}, ...]` and
the key `value`, unchanged.

This file stands alone on purpose, repeating a few helpers the scoring programs also have.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from importlib import metadata
from pathlib import Path

DISTRIBUTION = "trace-bench"
KEY = "value"


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def benchmark():
    """The benchmark this environment holds: its version, and the commit it was installed
    from. Refused if the module is loaded from anywhere but this environment."""
    import tracebench

    loaded_from = Path(tracebench.__file__).resolve()
    if Path(sys.prefix).resolve() not in loaded_from.parents:
        raise SystemExit(f"tracebench is loaded from {loaded_from}, outside this environment")
    direct = json.loads(metadata.distribution(DISTRIBUTION).read_text("direct_url.json"))
    return {"version": tracebench.__version__, "commit": direct["vcs_info"]["commit_id"]}


def environment():
    import numpy

    return {"python": platform.python_version(), "numpy": numpy.__version__}


def program():
    """This program, by its content hash."""
    this = Path(__file__).resolve()
    return {"files": {this.name: "sha256:" + hashlib.sha256(this.read_bytes()).hexdigest()}}


def build_parser():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument("--vectors", required=True, type=Path, help="the vectors (JSON)")
    parser.add_argument("--out", required=True, type=Path, help="where to write the result")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    from tracebench.score import headline

    vectors = read_json(args.vectors)["vectors"]
    result = {
        "program": program(),
        "benchmark": benchmark(),
        "environment": environment(),
        "call": {"name": "headline", "args": {"key": KEY}},
        "output": [
            headline([{KEY: float.fromhex(value)} for value in vector], KEY) for vector in vectors
        ],
    }
    text = json.dumps(result, sort_keys=True, indent=1, ensure_ascii=False, allow_nan=False)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
