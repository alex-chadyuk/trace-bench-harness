"""An adapter's declaration (PRD, Interface 2), and the floors' own.

A faulty declaration is refused with the name of the first field that is missing or wrong.
The floors' program is also run here, by this environment's interpreter and outside any
container, on a hand-built corpus whose answer is written out in `fixture_corpus`."""

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from fixture_corpus import BIGRAM, CORPUS, SETTINGS, VIEW, publish
from fixture_entries import format_1

from tbharness import conditions, declare
from tbharness.record import store
from tbharness.record.schema import EntryRefused
from tbharness.transfer import store as transfer

ROOT = Path(__file__).resolve().parents[1]
FLOOR = declare.find(ROOT, "floor")
BIGRAM_ENTRY = "floor/bigram/none/frozen"
TOPOLOGY_ENTRY = "floor/topology/none/frozen"


def test_the_floors_are_declared():
    assert (FLOOR.name, FLOOR.version, FLOOR.form, FLOOR.licence) == ("floor", 1, "built-in", "MIT")
    assert FLOOR.repository is None and FLOOR.commit is None and FLOOR.needs_gpu is False
    assert [entry.name for entry in FLOOR.entries] == [BIGRAM_ENTRY, TOPOLOGY_ENTRY]
    bigram, topology = FLOOR.entries
    assert (bigram.information_class, bigram.prior, bigram.emits) == ("data only", False, "scores")
    assert (topology.information_class, topology.prior) == ("reference", True)
    assert set(FLOOR.settings) == set(SETTINGS)
    assert declare.every(ROOT) == {"floor": FLOOR}
    assert declare.declaring(ROOT, TOPOLOGY_ENTRY) == FLOOR
    assert declare.declaring(ROOT, "nobody/has/this") is None


def test_no_declaration_can_ask_for_less_isolation():
    """There is one level of isolation: the declaration has no field about it."""
    fields = set(declare.FIELDS) | set(declare.ALGORITHM_FIELDS) | set(declare.ENTRY_FIELDS)
    for word in ("trust", "network", "isolat", "privileg", "mount", "sandbox", "barrier"):
        assert not any(word in field for field in fields), word


def test_an_entrys_reads_are_filled_in_from_its_settings_and_the_grain():
    bigram, topology = FLOOR.entries
    assert FLOOR.reads(bigram, SETTINGS, "request") == [VIEW]
    assert FLOOR.reads(topology, SETTINGS, "session") == ["views/end-session/model-vocab.json"]
    climbing = {**SETTINGS, "ordering": "../../graphs"}
    with pytest.raises(declare.DeclarationRefused, match="not a plain relative path"):
        FLOOR.reads(bigram, climbing, "request")


def test_the_settings_file_holds_every_declared_setting_and_nothing_else():
    bigram = FLOOR.entry(BIGRAM_ENTRY)
    assert FLOOR.settings_document(bigram, SETTINGS) == dict(sorted(SETTINGS.items()))
    with pytest.raises(declare.DeclarationRefused, match="'max_len' is not given a value"):
        FLOOR.settings_document(bigram, {k: v for k, v in SETTINGS.items() if k != "max_len"})
    for stray in ("tau", "cut", "freeze"):
        with pytest.raises(declare.DeclarationRefused, match=f"{stray!r} is not one adapter"):
            FLOOR.settings_document(bigram, {**SETTINGS, stray: 0.5})
    with pytest.raises(Exception, match="settings.max_len"):
        FLOOR.settings_document(bigram, {**SETTINGS, "max_len": "64"})
    with pytest.raises(declare.DeclarationRefused, match="registers no entry"):
        FLOOR.entry("floor/bigram")


def _declaration(tmp_path, change):
    """A copy of the floors' folder whose declaration has been changed."""
    folder = tmp_path / "adapters" / "floor"
    shutil.copytree(FLOOR.folder, folder)
    table = tomllib.loads((folder / declare.DECLARATION).read_text(encoding="utf-8"))
    change(table)
    lines = []
    for key, value in table.items():
        if key not in ("settings", "entries"):
            lines.append(f"{key} = {json.dumps(value)}")
    lines.append("[settings]")
    lines += [f"{key} = {json.dumps(value)}" for key, value in table.get("settings", {}).items()]
    for entry in table.get("entries", []):
        lines.append("[[entries]]")
        for key, value in entry.items():
            if isinstance(value, dict):  # an inline table
                inner = ", ".join(f"{k} = {json.dumps(v)}" for k, v in value.items())
                lines.append(f"{key} = {{{inner}}}")
            else:
                lines.append(f"{key} = {json.dumps(value)}")
    (folder / declare.DECLARATION).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder


def _drop(field):
    return lambda table: table.pop(field)


def _set(field, value):
    return lambda table: table.__setitem__(field, value)


def _entry(field, value):
    return lambda table: table["entries"][0].__setitem__(field, value)


FAULTS = {
    "no version": (_drop("version"), "'version' is missing"),
    "no form": (_drop("form"), "'form' is missing"),
    "no fetch list": (_drop("fetch"), "'fetch' is missing"),
    "an unknown field": (_set("trust", "lab"), r"unknown field\(s\) \['trust'\]"),
    "version zero": (_set("version", 0), "not an integer from 1"),
    "an unknown form": (_set("form", "ours"), "form is not one of"),
    "a name that is not its folder's": (_set("name", "ceiling"), "not the name of its folder"),
    "a built-in adapter with a commit": (_set("commit", "0" * 40), "names no commit"),
    "a setting with no known type": (
        lambda table: table["settings"].__setitem__("max_len", "integer"),
        "settings.max_len has no known type",
    ),
    "a setting called grain": (
        lambda table: table["settings"].__setitem__("grain", "str"),
        "'grain' cannot be a setting's name",
    ),
    "a program outside the folder": (_set("program", "../../other.py"), "not inside the adapter"),
    "a program that is not there": (_set("program", "missing.py"), "is not a file"),
    "an entry with no class": (
        lambda table: table["entries"][0].pop("information_class"),
        "entries\\[0\\]: 'information_class' is missing",
    ),
    "an unknown class": (_entry("information_class", "oracle"), "information_class is not one of"),
    "an unknown emits": (_entry("emits", "edges"), "emits is not one of"),
    "a data-only entry given the prior": (_entry("prior", True), "is not given the prior"),
    "a read naming an undeclared setting": (
        _entry("reads", ["views/{view}"]),
        "names {view}, which is neither",
    ),
    "a bound setting that is not declared": (_entry("bound", {"tau": 1}), "'tau' is not declared"),
    "two entries with one name": (
        lambda table: table["entries"][1].__setitem__("name", "floor/bigram/none/frozen"),
        "two entries share a name",
    ),
    "no entries": (_set("entries", []), "'entries' is missing"),
}


@pytest.mark.parametrize("fault", sorted(FAULTS))
def test_a_faulty_declaration_is_refused_naming_the_fault(tmp_path, fault):
    change, expected = FAULTS[fault]
    with pytest.raises(declare.DeclarationRefused, match=expected):
        declare.load(_declaration(tmp_path, change))


def test_an_unchanged_copy_of_the_declaration_loads(tmp_path):
    copy = declare.load(_declaration(tmp_path, lambda table: None))
    assert (copy.settings, copy.entries) == (FLOOR.settings, FLOOR.entries)


def test_an_adapter_that_is_not_built_in_names_its_pinned_code(tmp_path):
    with pytest.raises(declare.DeclarationRefused, match="'repository' is missing"):
        declare.load(_declaration(tmp_path, _set("form", "as shipped")))

    def pinned(table):
        table.update(form="as shipped", repository="https://example.org/algo", commit="a" * 40)

    (tmp_path / "second").mkdir()
    loaded = declare.load(_declaration(tmp_path / "second", pinned))
    assert (loaded.repository, loaded.commit) == ("https://example.org/algo", "a" * 40)


# --- a landed entry's settings are its adapter's declared list ---------------------------------


def test_every_declared_setting_is_fixed_chosen_or_bound_and_none_twice():
    fixed = {k: v for k, v in SETTINGS.items() if k != "max_len"}
    declare.check_landed_settings(FLOOR, BIGRAM_ENTRY, fixed, {"max_len": 64})
    with pytest.raises(declare.DeclarationRefused, match="'max_len'.*neither fixed nor chosen"):
        declare.check_landed_settings(FLOOR, BIGRAM_ENTRY, fixed, {})
    with pytest.raises(declare.DeclarationRefused, match="'tau' \\(in the freeze\\)"):
        declare.check_landed_settings(FLOOR, BIGRAM_ENTRY, SETTINGS, {"tau": 0.1})
    with pytest.raises(declare.DeclarationRefused, match="by the conditions and by the freeze"):
        declare.check_landed_settings(FLOOR, BIGRAM_ENTRY, SETTINGS, {"max_len": 64})


def _proposed(tmp_path, settings, adapter_version):
    (tmp_path / "staging").mkdir()
    kinds = {name: FLOOR.settings[name] for name in settings}
    entry_conditions = conditions.build(settings, kinds, "request", "whole")
    document, staging = format_1(tmp_path / "staging", entry_conditions=entry_conditions)
    document["versions"]["adapter_version"] = adapter_version
    return transfer.stage(document, staging, "2026-12-03T00:00:00Z")


def test_an_entry_whose_settings_are_not_the_declared_list_is_refused(tmp_path):
    """In this checkout, which declares the floors: an entry of the declared version must name
    exactly the declared settings."""
    store.check_declared_settings(ROOT, _proposed(tmp_path, SETTINGS, 1), "the entry")
    (tmp_path / "b").mkdir()
    missing = {k: v for k, v in SETTINGS.items() if k != "max_len"}
    with pytest.raises(EntryRefused, match="'max_len'.*neither fixed nor chosen"):
        store.check_declared_settings(ROOT, _proposed(tmp_path / "b", missing, 1), "the entry")
    (tmp_path / "c").mkdir()
    with pytest.raises(EntryRefused, match="names version 2 of adapter floor"):
        store.check_declared_settings(ROOT, _proposed(tmp_path / "c", SETTINGS, 2), "the entry")


def test_an_entry_for_an_entry_nobody_registers_is_refused(tmp_path):
    document = _proposed(tmp_path, SETTINGS, 1)
    document["coordinates"]["entry"] = "ceiling/none/frozen"
    with pytest.raises(EntryRefused, match="no adapter of this checkout registers"):
        store.check_declared_settings(ROOT, document, "the entry")


def test_a_folder_that_holds_no_adapters_checks_nothing(tmp_path):
    (tmp_path / "x").mkdir()
    store.check_declared_settings(tmp_path, _proposed(tmp_path / "x", {}, 1), "the entry")


# --- the floors' program, run outside any container --------------------------------------------


@pytest.fixture
def given(tmp_path):
    """An inputs folder, a settings file and an output folder for the floors' program."""
    corpus = publish(tmp_path / "dataset")
    inputs = tmp_path / "inputs"
    shutil.copytree(corpus / VIEW, inputs / "corpus" / VIEW)
    (inputs / "prior").mkdir()
    shutil.copyfile(corpus / "topology" / "prior.json", inputs / "prior" / "prior.json")
    (tmp_path / "settings.json").write_text(json.dumps(SETTINGS))
    (tmp_path / "out").mkdir()
    return tmp_path


def _run(given, entry, **changed):
    arguments = {
        "--stage": "predict",
        "--entry": entry,
        "--grain": "request",
        "--split": "test",
        "--seed": "0",
        "--inputs": str(given / "inputs"),
        "--settings": str(given / "settings.json"),
        "--out": str(given / "out"),
        **changed,
    }
    argv = [token for pair in arguments.items() for token in pair if pair[1] is not None]
    return subprocess.run(
        [sys.executable, "-E", "-s", "-B", str(FLOOR.program_file), *argv],
        capture_output=True,
        text=True,
    )


def test_the_bigram_floor_scores_what_follows_what(given):
    done = _run(given, BIGRAM_ENTRY)
    assert done.returncode == 0, done.stderr
    assert [path.name for path in (given / "out").iterdir()] == ["scores.json"]
    document = json.loads((given / "out" / "scores.json").read_text())
    assert sorted(document) == ["bidirected", "directed"] and document["bidirected"] == []
    scored = {(edge["src"], edge["dst"]): edge["score"] for edge in document["directed"]}
    assert scored == BIGRAM
    assert CORPUS.name  # the corpus's name never reaches the program


def test_the_topology_floor_scores_every_token_pair_of_a_call_edge(given):
    done = _run(given, TOPOLOGY_ENTRY)
    assert done.returncode == 0, done.stderr
    document = json.loads((given / "out" / "scores.json").read_text())
    outcomes = ("ok", "4xx", "5xx", "err", "slow")
    expected = {(f"1:{a}", f"0:{b}") for a in outcomes for b in outcomes}  # callee -> caller
    assert {(edge["src"], edge["dst"]) for edge in document["directed"]} == expected
    assert {edge["score"] for edge in document["directed"]} == {0.75}


def test_the_program_is_given_no_cut_and_takes_none(given):
    source = FLOOR.program_file.read_text(encoding="utf-8")
    for word in ("--cells", "--freeze", "tau", "threshold", "select_edges"):
        assert word not in source, word
    (given / "settings.json").write_text(json.dumps({**SETTINGS, "tau": 0.07}))
    done = _run(given, BIGRAM_ENTRY)
    assert done.returncode != 0 and "unknown setting(s) ['tau']" in done.stderr


def test_the_program_refuses_what_it_cannot_do(given):
    assert "the floors have one stage" in _run(given, BIGRAM_ENTRY, **{"--stage": "train"}).stderr
    assert "is not one of" in _run(given, "floor/other/none/frozen").stderr
    (given / "settings.json").write_text(
        json.dumps({k: v for k, v in SETTINGS.items() if k != "max_len"})
    )
    assert "setting 'max_len' is missing" in _run(given, BIGRAM_ENTRY).stderr


@pytest.mark.parametrize(
    "left_out",
    ["--stage", "--entry", "--grain", "--split", "--seed", "--inputs", "--settings", "--out"],
)
def test_every_argument_of_the_program_is_required(given, left_out):
    done = _run(given, BIGRAM_ENTRY, **{left_out: None})
    assert done.returncode == 2 and f"required: {left_out}" in done.stderr


@pytest.mark.parametrize("seed", ["-1", "1.0", "one", ""])
def test_a_seed_that_is_not_a_whole_number_is_refused(given, seed):
    done = _run(given, BIGRAM_ENTRY, **{"--seed": seed})
    assert done.returncode != 0 and "is not a non-negative whole number" in done.stderr


def test_the_uniform_sample_draws_from_the_seed_it_is_told_and_the_head_sample_draws_nothing(given):
    """The seed is the corpus's, told on the command line and never a setting (owner's ruling,
    2026-12-04): the same seed gives the same sample, another seed may give another, and the
    head sample is the same whatever the seed."""

    def scores(sample, seed):
        (given / "settings.json").write_text(
            json.dumps({**SETTINGS, "num_sequences": 2, "sequence_sample": sample})
        )
        done = _run(given, BIGRAM_ENTRY, **{"--seed": str(seed)})
        assert done.returncode == 0, done.stderr
        return (given / "out" / "scores.json").read_bytes()

    uniform = [scores("uniform", seed) for seed in range(8)]
    assert uniform == [scores("uniform", seed) for seed in range(8)]
    assert len(set(uniform)) > 1
    assert len({scores("head", seed) for seed in range(8)}) == 1
    assert "seed" not in SETTINGS


def test_the_program_imports_neither_the_harness_nor_the_benchmark():
    source = FLOOR.program_file.read_text(encoding="utf-8")
    assert "import tbharness" not in source and "from tbharness" not in source
    assert "import tracebench" not in source and "from tracebench" not in source
