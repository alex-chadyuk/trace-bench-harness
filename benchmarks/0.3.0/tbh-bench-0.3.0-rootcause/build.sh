#!/usr/bin/env bash
# Build the scoring environment of the root-cause scenario for benchmark version 0.3.0, from
# nothing.
#
#     bash benchmarks/0.3.0/tbh-bench-0.3.0-rootcause/build.sh
#
# Two steps, because a conda recipe's pip list cannot carry --no-deps. The recipe installs
# the benchmark's dependencies at exact versions; this script then installs the benchmark
# itself, alone, at its pinned commit. `tbh bench env build` runs this script and then checks
# the result; `tbh bench env check` repeats the check at any time.
#
# The three values below repeat benchmarks/pins.toml, so that this file can be read and run
# on its own. A test fails if they differ.
set -euo pipefail

name="tbh-bench-0.3.0-rootcause"
repository="https://github.com/alex-chadyuk/trace-bench"
commit="d86d822a307e612997be0c3412c4f7fc3f8e5277"

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if conda env list | awk '{print $1}' | grep --quiet --line-regexp "$name"; then
    echo "environment $name already exists; to rebuild it, first run: conda env remove --name $name" >&2
    exit 1
fi

conda env create --file "$here/environment.yml"
conda run --name "$name" python -m pip install --no-deps "git+$repository@$commit"
