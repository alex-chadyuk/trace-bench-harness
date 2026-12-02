"""Non-Negotiable 6: the harness's own installation holds no benchmark version.

The benchmark is reached only as a separate process, in an environment that holds exactly one
version of it. So the core environment must not be able to import it, the core package must
not try to, and the core's dependency list must not name it."""

import importlib.util
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_IMPORT = re.compile(r"^\s*(import|from)\s+tracebench\b", re.M)
BENCHMARK_DISTRIBUTION = re.compile(r"^trace[-_]bench\b(?![-_]harness)", re.I)


def test_the_core_environment_cannot_import_the_benchmark():
    assert importlib.util.find_spec("tracebench") is None


def test_the_core_package_never_imports_the_benchmark():
    offenders = [
        str(path.relative_to(ROOT))
        for path in sorted((ROOT / "src").rglob("*.py"))
        if BENCHMARK_IMPORT.search(path.read_text(encoding="utf-8"))
    ]
    assert not offenders, offenders


def test_the_core_dependencies_do_not_name_the_benchmark():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    declared = list(project["dependencies"])
    for extra in project.get("optional-dependencies", {}).values():
        declared.extend(extra)
    locked = [
        line
        for line in (ROOT / "environment.lock").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    ]
    offenders = [name for name in declared + locked if BENCHMARK_DISTRIBUTION.match(name)]
    assert not offenders, offenders
