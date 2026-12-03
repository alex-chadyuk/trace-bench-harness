"""The pin table: one scoring environment per benchmark version (Non-Negotiable 6)."""

import re
from pathlib import Path

import pytest

from tbharness.bench import pins

ROOT = Path(__file__).resolve().parents[1]

TABLE = """
[versions."9.9.9"]
distribution = "trace-bench"
module = "tracebench"
repository = "https://example.org/bench"
commit = "0123456789abcdef0123456789abcdef01234567"
equivalent_commits = []
environment = "tbh-bench-9.9.9"
dataset = "someone/bench"
dataset_revision = "v9"
headline = "scoring/headline.py"

[versions."9.9.9".programs]
structure = "scoring/structure/program.py"
"""


def _checkout(tmp_path, text):
    (tmp_path / "benchmarks").mkdir()
    (tmp_path / pins.PINS_FILE).write_text(text, encoding="utf-8")
    return tmp_path


def test_a_complete_table_loads(tmp_path):
    pin = pins.pin(_checkout(tmp_path, TABLE), "9.9.9")
    assert pin.commit == "0123456789abcdef0123456789abcdef01234567"
    assert str(pin.folder) == "benchmarks/9.9.9"
    assert str(pin.program("structure")) == "scoring/structure/program.py"


@pytest.mark.parametrize("field", pins.FIELDS)
def test_a_missing_field_is_refused_naming_it(tmp_path, field):
    if field == "programs":
        text = TABLE.split('[versions."9.9.9".programs]')[0]
    else:
        text = "\n".join(line for line in TABLE.splitlines() if not line.startswith(f"{field} ="))
    with pytest.raises(pins.PinRefused, match=f"missing '{field}'"):
        pins.load(_checkout(tmp_path, text))


def test_an_unknown_field_is_refused(tmp_path):
    text = TABLE.replace('module = "tracebench"', 'module = "tracebench"\nbranch = "main"')
    with pytest.raises(pins.PinRefused, match="unknown field.*branch"):
        pins.load(_checkout(tmp_path, text))


def test_a_short_commit_is_refused(tmp_path):
    text = TABLE.replace("0123456789abcdef0123456789abcdef01234567", "0123456")
    with pytest.raises(pins.PinRefused, match="not a full commit hash"):
        pins.load(_checkout(tmp_path, text))


def test_an_unpinned_version_is_refused_naming_the_pinned_ones(tmp_path):
    with pytest.raises(pins.PinRefused, match=r"'1.0.0' is not pinned.*9.9.9"):
        pins.pin(_checkout(tmp_path, TABLE), "1.0.0")


def test_a_scenario_without_a_program_is_refused(tmp_path):
    with pytest.raises(pins.PinRefused, match="no scoring program for scenario 'rootcause'"):
        pins.pin(_checkout(tmp_path, TABLE), "9.9.9").program("rootcause")


# ---- this repository's own table ----


def test_every_pinned_version_has_its_folder_and_programs():
    for version, pin in pins.load(ROOT).items():
        folder = ROOT / pin.folder
        for name in ("environment.yml", "environment.lock", "build.sh"):
            assert (folder / name).is_file(), f"{version}: {name}"
        assert (ROOT / pin.headline).is_file(), version
        for scenario in pin.programs:
            assert (ROOT / pin.program(scenario)).is_file(), f"{version}: {scenario}"


def test_the_build_script_repeats_the_pin():
    """`build.sh` can be read and run on its own, so it repeats three values of the table."""
    for version, pin in pins.load(ROOT).items():
        script = (ROOT / pin.folder / "build.sh").read_text(encoding="utf-8")
        given = dict(re.findall(r'^(name|repository|commit)="([^"]+)"$', script, re.M))
        assert given == {
            "name": pin.environment,
            "repository": pin.repository,
            "commit": pin.commit,
        }, version
        assert "--no-deps" in script, version


def test_the_recipe_names_the_environment_and_not_the_benchmark():
    for version, pin in pins.load(ROOT).items():
        recipe = (ROOT / pin.folder / "environment.yml").read_text(encoding="utf-8")
        assert f"\nname: {pin.environment}\n" in recipe, version
        lines = [
            line
            for line in (ROOT / pin.folder / "environment.lock").read_text().splitlines()
            if line and not line.startswith("#")
        ]
        assert lines and all(re.fullmatch(r"[A-Za-z0-9_.-]+==[0-9][^\s]*", line) for line in lines)
        locked = [line.split("==")[0].lower().replace("_", "-") for line in lines]
        assert pin.distribution not in locked, f"{version}: the benchmark is installed by build.sh"


def test_no_two_versions_share_an_environment():
    names = [pin.environment for pin in pins.load(ROOT).values()]
    assert len(names) == len(set(names))
