"""The rows of a comparison table and what a cell may show (`report/rows.py`).

Acceptance scenarios 17 (fewer than five seeds: a row, and no number), 29 (seeds of two
algorithm versions: no mean), the reading half of 35 (a field a format did not carry is
shown as not recorded) and the refusal of 20 (no number of another scenario's scored object
in a table)."""

from dataclasses import replace
from pathlib import Path

import pytest
from fixture_entries import CONDITIONS, COORDINATES, format_0, format_1, plant

from tbharness import canon, conditions, summary
from tbharness.record import declared, store
from tbharness.record.entry import NOT_RECORDED
from tbharness.report import rows

ROOT = Path(__file__).resolve().parents[1]
NOW = "2026-12-02T00:00:00Z"
TABLE = rows.Table("structure-population", "0.3.0", "xs")
ENTRY = COORDINATES["entry"]
SOURCE = {
    "import": {"name": "a-fixture", "repository": "https://example.org/x", "commit": "9" * 40}
}
VALUES = [0.36, 0.31, 0.4, 0.28, 0.33, 0.37]


def _block(entry, grain):
    return declared.Block("structure-population", "0.3.0", "xs", "latent", grain, entry)


def _land_0(root, seed, value, entry=ENTRY):
    document = format_0({**COORDINATES, "seed": seed, "entry": entry})
    document["scores"]["type-level"]["output"]["directed"]["f1"] = value
    assert store.land(root, document, None, NOW)[1]


def _land_1(root, staging, seed, value):
    document, staging_store = format_1(staging, coordinates={**COORDINATES, "seed": seed}, f1=value)
    plant(root, document, kept=False)
    assert store.land(root, document, staging_store, NOW)[1]


@pytest.fixture
def root(tmp_path):
    (tmp_path / "checkout").mkdir()
    return tmp_path / "checkout"


@pytest.fixture
def staging(tmp_path):
    (tmp_path / "staging").mkdir()
    return tmp_path / "staging"


def _only_row(root):
    ((key, found),) = rows.rows(root, TABLE)
    assert key == ("latent", "request")
    (row,) = found
    return row


def test_a_record_with_no_declaration_has_no_table_and_no_row(root):
    assert rows.tables(root) == [] and rows.rows(root, TABLE) == []
    _land_0(root, 0, 0.36)  # landed, and no benchmarking conditions declared for it
    assert rows.tables(root) == [] and rows.rows(root, TABLE) == []


def test_a_declared_entry_has_its_row_at_its_declared_conditions(root):
    for seed, value in enumerate(VALUES[:5]):
        _land_0(root, seed, value)
    path = declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    assert rows.tables(root) == [TABLE]
    row = _only_row(root)
    assert row.block == _block(ENTRY, "request")
    assert row.digest == conditions.digest(CONDITIONS) and row.conditions == CONDITIONS
    assert row.declaration == canon.content_hash((root / path).read_bytes())
    assert row.source == SOURCE
    assert sorted(row.seeds) == [0, 1, 2, 3, 4] and row.versions() == [0]
    assert row.scored_objects() == ["type-level"] and row.not_run() == {}
    assert row.values("type-level", "directed.f1") == dict(enumerate(VALUES[:5]))


def test_five_seeds_of_one_version_show_the_five_seed_summary_in_seed_order(root):
    for seed, value in enumerate(VALUES):
        _land_0(root, seed, value)
    declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    cell = rows.cell(_only_row(root), "type-level", "directed.f1")
    assert (cell.n_seeds, cell.versions, cell.why) == (6, (0,), None)
    assert canon.canonical(cell.summary) == canon.canonical(summary.five_seed_summary(VALUES))


@pytest.mark.parametrize("landed", [0, 1, 4])
def test_fewer_than_five_seeds_have_a_row_and_no_number(root, landed):
    """Scenario 17."""
    for seed in range(landed):
        _land_0(root, seed, VALUES[seed])
    declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    row = _only_row(root)
    cell = rows.cell(row, "type-level", "directed.f1")
    assert len(row.seeds) == landed and cell.summary is None
    assert (cell.n_seeds, cell.why) == (landed, f"{landed} of the 5 seeds a published number needs")


def test_seeds_of_two_algorithm_versions_show_no_mean_and_say_why(root, staging):
    """Scenario 29. Five seeds, and still no number."""
    for seed in range(4):
        _land_0(root, seed, VALUES[seed])
    _land_1(root, staging, 4, VALUES[4])
    declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    row = _only_row(root)
    cell = rows.cell(row, "type-level", "directed.f1")
    assert row.versions() == [0, 1] and (cell.n_seeds, cell.versions) == (5, (0, 1))
    assert cell.summary is None
    assert cell.why == "its seeds came from algorithm versions 0 and 1, so no mean is shown"


def test_a_field_a_format_did_not_carry_reaches_the_row_as_not_recorded(root, staging):
    """Scenario 35, the reading half: no value is supplied on the way to a table."""
    _land_0(root, 0, VALUES[0])
    _land_1(root, staging, 1, VALUES[1])
    declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    row = _only_row(root)
    earlier, current = row.seeds[0], row.seeds[1]
    assert (earlier.format, current.format) == (0, 1)
    assert earlier.plan is NOT_RECORDED and earlier.versions["scorer_commit"] is NOT_RECORDED
    assert earlier.scores["type-level"]["call"] is NOT_RECORDED
    assert current.plan is not NOT_RECORDED and current.versions["scorer_commit"] == "0" * 40


def test_a_number_of_another_scenarios_scored_object_is_refused(root):
    """Scenario 20: a table is of one scenario."""
    _land_0(root, 0, VALUES[0])
    declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    row = _only_row(root)
    with pytest.raises(
        rows.ReportRefused,
        match="holds no scored object 'per-sequence': its results hold .'type-level'., and a "
        "number of another scenario's scored object is in no column, row or aggregate",
    ):
        rows.cell(row, "per-sequence", "f1")
    with pytest.raises(rows.ReportRefused, match="type-level holds no 'directed.shd'"):
        rows.cell(row, "type-level", "directed.shd")


def test_a_seed_recorded_as_not_run_is_no_seed_of_the_cell_and_keeps_its_reason(root):
    for seed in range(5):
        _land_0(root, seed, VALUES[seed])
    declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    row = _only_row(root)
    stopped = {"type-level": {"not_run": "test-read was stopped at its time cap"}}
    row = replace(row, seeds={**row.seeds, 4: replace(row.seeds[4], scores=stopped)})
    assert sorted(row.results()) == [0, 1, 2, 3]
    assert row.not_run() == {4: ["test-read was stopped at its time cap"]}
    cell = rows.cell(row, "type-level", "directed.f1")
    assert cell.summary is None and cell.n_seeds == 4


def test_blocks_and_rows_come_in_order_and_a_block_is_one_variant_and_grain(root):
    session = conditions.build({}, {}, "session", "whole")
    other = "floor/topology/none/frozen"
    _land_0(root, 0, 0.5, entry=other)
    declared.declare(root, _block(other, "request"), CONDITIONS, SOURCE, None)
    declared.declare(root, _block(ENTRY, "request"), CONDITIONS, SOURCE, None)
    declared.declare(root, _block(ENTRY, "session"), session, SOURCE, None)
    found = rows.rows(root, TABLE)
    assert [key for key, _ in found] == [("latent", "request"), ("latent", "session")]
    assert [row.block.entry for row in found[0][1]] == [ENTRY, other]
    assert [len(row.seeds) for row in found[0][1]] == [0, 1]
    assert found[1][1][0].conditions["grain"] == "session" and found[1][1][0].seeds == {}


def test_a_row_is_read_at_the_conditions_that_replaced_the_first(root):
    """Scenario 30, the table's half: the row moves to the declared replacement, and the
    earlier results stay where they are."""
    _land_0(root, 0, VALUES[0])
    block = _block(ENTRY, "request")
    first = declared.declare(root, block, CONDITIONS, SOURCE, None)
    replaced = canon.content_hash((root / first).read_bytes())
    later = conditions.build({"depth": 2}, {"depth": "int"}, "request", "whole")
    declared.declare(root, block, later, SOURCE, replaced)
    row = _only_row(root)
    assert row.digest == conditions.digest(later) and row.seeds == {}
    assert len(store.entry_files(root)) == 1


def test_declared_conditions_of_another_grain_than_their_block_are_refused(root):
    session = conditions.build({}, {}, "session", "whole")
    declared.declare(root, _block(ENTRY, "request"), session, SOURCE, None)
    with pytest.raises(rows.ReportRefused, match="at the grain 'session', not the block's"):
        rows.rows(root, TABLE)


# ---- this repository ----


def test_every_declared_row_of_this_repositorys_record_is_read():
    """Each declaration is one row, and each row of the import has five seeds of version 0:
    an exploratory cell and a study family's results declare none."""
    declarations = sum(1 for _ in (ROOT / declared.FOLDER).rglob("*.json"))
    found = [
        row for table in rows.tables(ROOT) for _, block in rows.rows(ROOT, table) for row in block
    ]
    assert len(found) == declarations > 0
    for row in found:
        if row.source.get("import"):
            assert sorted(row.seeds) == [0, 1, 2, 3, 4] and row.versions() == [0], row.named()
            assert not row.not_run(), row.named()
