#!/usr/bin/env bash
# Build the floors' environment at the prefix given as the one argument.
#
#     bash adapters/floor/environment/build.sh <prefix>
#
# Run by `tbh env build --adapter floor`, inside a build container that has `micromamba` on
# its path, the network, and one writable folder. Two steps, because a conda recipe's pip
# list cannot carry --no-deps: the recipe installs the interpreter, and this script then
# installs the two libraries at exact versions and nothing they did not ask for.
set -euo pipefail

prefix="$1"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

micromamba create --yes --prefix "$prefix" --file "$here/environment.yml"
"$prefix/bin/python" -m pip install --no-deps --disable-pip-version-check \
    --requirement "$here/requirements.lock"
