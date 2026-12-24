"""Plans and their resolution (PRD, Behavior step 2; Non-Negotiables 8 and 9; acceptance
scenarios 11, 24, 27 and 30).

A plan states the rule for every choice before any run. Resolution labels each point from the
record: run, reuse, rerun, or in need of a declared re-run; and derives its route."""

import copy

import pytest
from fixture_chain import (
    BIGRAM,
    GRAPH_ENTRY,
    TOPOLOGY,
    add_graph_adapter,
    checkout,
    graph_entry,
    plan_entry,
)
from fixture_entries import format_0, format_1, plant

from tbharness import cli, conditions
from tbharness import plan as plans
from tbharness.record import declared, store

NOW = "2026-12-03T12:00:00Z"
FIXED = {"ordering": "end", "num_sequences": 0, "sequence_sample": "head", "max_len": 64}
KINDS = {
    "ordering": "str",
    "num_sequences": "int",
    "sequence_sample": "str",
    "max_len": "int",
}
CONDITIONS = conditions.build(FIXED, KINDS, "request", "whole")


def _resolve(tmp_path, *entries, **plan):
    root, path = checkout(tmp_path / "checkout", *entries, **plan)
    return root, plans.resolve(root, plans.load(root, path))


def _coordinates(seed):
    return {
        "scenario": "structure-population",
        "entry": BIGRAM,
        "benchmark": "0.3.0",
        "rung": "xs",
        "variant": "latent",
        "seed": seed,
        "split": "test",
    }


def _land(root, tmp_path, seed):
    """Land a version 1 result at the plan's coordinates for one seed."""
    staging = tmp_path / f"staging-{seed}"
    staging.mkdir()
    document, kept = format_1(staging, _coordinates(seed), CONDITIONS, f1=0.25 + seed / 100)
    plant(root, document, kept=False)
    _, landed = store.land(root, document, kept, NOW)
    assert landed
    return document


def test_a_plan_resolves_to_one_point_per_rung_variant_grain_and_seed(tmp_path):
    _, resolution = _resolve(
        tmp_path, plan_entry(grains=["request", "session"], seeds=[0, 1, 2]), plan_entry(TOPOLOGY)
    )
    assert len(resolution.points) == 2 * 3 + 1
    assert {point.label for point in resolution.points} == {plans.RUN}
    assert {point.route for point in resolution.points} == {plans.ROUTE_A}
    first = resolution.points[0]
    assert first.conditions == CONDITIONS and first.digest == conditions.digest(CONDITIONS)
    assert first.corpus.name == "someone/bench:instances/xs/latent/seed=0"
    assert first.name == f"floor__bigram__none__frozen/xs/latent/request/{first.digest}/seed=0"
    assert resolution.plan.path == "plans/2026-12-03-floors.toml"
    assert resolution.plan.hash.startswith("sha256:")


def test_five_seeds_asked_and_two_landed_runs_three_and_reuses_two(tmp_path):
    """Acceptance scenario 24: "three seeds run and two are reported as reused"."""
    root, _ = checkout(tmp_path / "checkout")
    for seed in (1, 3):
        _land(root, tmp_path, seed)
    _, resolution = _resolve(tmp_path, plan_entry(seeds=[0, 1, 2, 3, 4]))
    labels = {point.coordinates.seed: point.label for point in resolution.points}
    assert labels == {0: plans.RUN, 1: plans.REUSE, 2: plans.RUN, 3: plans.REUSE, 4: plans.RUN}
    assert "has landed and is reused" in resolution.labelled(plans.REUSE)[0].reason

    from tbharness import describe

    document = describe.describe(root, resolution)
    assert len(document["points"]) == 3
    assert [(item["label"], item["point"][-6:]) for item in document["not_run"]] == [
        (plans.REUSE, "seed=1"),
        (plans.REUSE, "seed=3"),
    ]


def test_a_result_of_another_version_needs_a_declared_rerun_and_the_other_points_run(tmp_path):
    root, _ = checkout(tmp_path / "checkout")
    imported = format_0(_coordinates(2))
    imported["conditions"] = CONDITIONS
    imported["conditions_digest"] = conditions.digest(CONDITIONS)
    path, _ = store.land(root, imported, None, NOW)
    entry_hash = "sha256:" + __import__("hashlib").sha256((root / path).read_bytes()).hexdigest()

    _, resolution = _resolve(tmp_path, plan_entry(seeds=[1, 2]))
    assert [point.label for point in resolution.points] == [
        plans.RUN,
        plans.NEEDS_DECLARED_RERUN,
    ]
    assert "the plan declares no re-run" in resolution.points[1].reason

    for declared_rerun in ({"rerun_versions": [0]}, {"rerun_entries": [entry_hash]}):
        _, resolution = _resolve(tmp_path, plan_entry(seeds=[1, 2], **declared_rerun))
        point = resolution.points[1]
        assert (point.label, point.supersedes) == (plans.RERUN, {"test": entry_hash, "val": None})

    with pytest.raises(plans.PlanRefused, match="rerun.versions names the plan's own adapter"):
        _resolve(tmp_path, plan_entry(rerun_versions=[1]))


def test_a_declared_rerun_of_the_plans_own_version_names_the_entry_and_runs_once(tmp_path):
    root, _ = checkout(tmp_path / "checkout")
    _land(root, tmp_path, 0)
    current = store.current(
        root, plans.coords.Coordinates(**_coordinates(0)), conditions.digest(CONDITIONS)
    )
    _, resolution = _resolve(tmp_path, plan_entry(rerun_entries=[current.hash]))
    assert [(p.label, p.supersedes) for p in resolution.points] == [
        (plans.RERUN, {"test": current.hash, "val": None})
    ]
    # once the re-run has landed, the entry the plan names is no longer the current one
    staging = tmp_path / "staging-rerun"
    staging.mkdir()
    again, kept = format_1(
        staging,
        _coordinates(0),
        CONDITIONS,
        f1=0.5,
        supersedes=current.hash,
        rerun_entries=[current.hash],
    )
    plant(root, again, kept=False)
    store.land(root, again, kept, NOW)
    _, resolution = _resolve(tmp_path, plan_entry(rerun_entries=[current.hash]))
    assert [point.label for point in resolution.points] == [plans.REUSE]


def test_a_plan_for_one_rung_asks_nothing_of_any_other_rung(tmp_path):
    """Acceptance scenario 27: "no step is refused for lack of a result on another rung"."""
    root, path = checkout(tmp_path / "checkout")
    text = path.read_text().replace('rungs = ["xs"]', 'rungs = ["l"]')
    path.write_text(text)
    resolution = plans.resolve(root, plans.load(root, path))
    assert [(p.label, p.corpus.rung) for p in resolution.points] == [(plans.RUN, "l")]
    assert not (root / "record").exists()


@pytest.mark.parametrize("setting", ["max_len", "sequence_sample", "ordering"])
def test_a_setting_neither_fixed_nor_swept_refuses_the_plan_naming_it(tmp_path, setting):
    """Acceptance scenario 11: "a plan that leaves one of the adapter's declared settings
    neither fixed nor covered by a selection rule ... is refused, with a message naming the
    setting"."""
    with pytest.raises(plans.PlanRefused) as refusal:
        _resolve(tmp_path, plan_entry(unfixed=[setting]))
    assert f"setting {setting!r}" in str(refusal.value)
    assert "neither fixed by the plan nor covered by its sweep" in str(refusal.value)


def test_no_rule_for_the_cut_of_an_entry_that_emits_scores_refuses_the_plan(tmp_path):
    with pytest.raises(
        plans.PlanRefused, match="emits scores, and the plan states no rule for the cut"
    ):
        _resolve(tmp_path, plan_entry(cut=None, select=None))
    with pytest.raises(plans.PlanRefused, match="states no rule that picks the winner"):
        _resolve(tmp_path, plan_entry(select=None))
    with pytest.raises(plans.Refusal, match="does not say how a tie over 'cut' is broken"):
        _resolve(
            tmp_path,
            plan_entry(
                select={
                    "rule": "arg-max",
                    "object": "type-level",
                    "metric": "directed.f1",
                    "ties": [],
                }
            ),
        )
    with pytest.raises(plans.Refusal, match="does not say how a tie over 'max_len'"):
        _resolve(
            tmp_path,
            plan_entry(
                sweep={"max_len": [2, 64]},
                select={
                    "rule": "arg-max",
                    "object": "type-level",
                    "metric": "directed.f1",
                    "ties": [{"by": "cut", "prefer": "larger"}],
                },
            ),
        )


def test_what_a_plan_may_not_say(tmp_path):
    for changed, fault in (
        ({"fixed": {"tau": "0.5"}}, "setting 'tau' is not one adapter floor declares"),
        ({"sweep": {"max_len": [64, 64]}}, "sweep.max_len lists a value twice"),
        ({"sweep": {"max_len": ["long"]}}, "is not of its declared type int"),
        ({"cut": [0.1, 0.1]}, "cut.values lists a value twice"),
        ({"grains": ["trace"]}, "grain 'trace' is not one of"),
        ({"mode": "paper"}, "mode is not one of"),
        ({"seeds": [0, 0]}, "seeds is not a list of distinct"),
        (
            {
                "select": {
                    "rule": "arg-max",
                    "object": "per-sequence",
                    "metric": "directed.f1",
                    "ties": [{"by": "cut", "prefer": "larger"}],
                }
            },
            "select.object 'per-sequence' is not a scored object of this entry",
        ),
        (
            {
                "select": {
                    "rule": "arg-max",
                    "object": "type-level",
                    "metric": "shd",
                    "ties": [{"by": "cut", "prefer": "larger"}],
                }
            },
            "select.metric 'shd' is not one of",
        ),
    ):
        with pytest.raises(plans.Refusal, match=fault):
            _resolve(tmp_path, plan_entry(**copy.deepcopy(changed)))
    with pytest.raises(plans.PlanRefused, match="no adapter of this checkout registers"):
        _resolve(tmp_path, plan_entry("floor/trigram/none/frozen"))
    with pytest.raises(plans.PlanRefused, match="two of its entries name the same point"):
        _resolve(tmp_path, plan_entry(mode="study"), plan_entry(mode="study"))


def test_every_field_of_a_plan_is_required_and_a_missing_one_is_named(tmp_path):
    root, path = checkout(tmp_path / "checkout")
    text = path.read_text()
    for line, field in (
        ('method_hosts = "one"\n', "method_hosts"),
        ("poll_seconds = 1\n", "poll_seconds"),
        ('data = "whole"\n', "data"),
        ('budget = "no budget stated"\n', "budget"),
        ("replaces_benchmarking_conditions = false\n", "replaces_benchmarking_conditions"),
        ("threads = 1\n", "threads"),
    ):
        assert text.count(line) == 1
        path.write_text(text.replace(line, ""))
        with pytest.raises(plans.PlanRefused, match=f"{field!r} is missing"):
            plans.load(root, path)
    path.write_text(text + "\nextra = 1\n")
    with pytest.raises(plans.PlanRefused, match="unknown field"):
        plans.load(root, path)
    path.write_text(text.replace("seconds = 20", "seconds = 2000"))
    with pytest.raises(plans.PlanRefused, match="the estimate of seconds .* is above its cap"):
        plans.load(root, path)
    path.write_text(text.replace('data = "whole"', 'data = "half"'))
    with pytest.raises(plans.PlanRefused, match="a share of the corpus is not built yet"):
        plans.resolve(root, plans.load(root, path))
    path.write_text(text.replace("adapter_version = 1", "adapter_version = 0"))
    with pytest.raises(plans.PlanRefused, match="version 0 is the import's and is never run"):
        plans.load(root, path)
    path.write_text(text.replace("adapter_version = 1", "adapter_version = 2"))
    with pytest.raises(plans.PlanRefused, match="names version 2 of adapter floor"):
        plans.resolve(root, plans.load(root, path))


def test_a_plan_is_a_dated_file_under_plans(tmp_path):
    root, path = checkout(tmp_path / "checkout")
    undated = path.with_name("floors.toml")
    undated.write_bytes(path.read_bytes())
    with pytest.raises(plans.PlanRefused, match="plans are dated files"):
        plans.load(root, undated)
    elsewhere = tmp_path / "2026-12-03-floors.toml"
    elsewhere.write_bytes(path.read_bytes())
    with pytest.raises(plans.PlanRefused, match="is not inside the harness checkout"):
        plans.load(root, elsewhere)
    with pytest.raises(plans.PlanRefused, match="does not exist"):
        plans.load(root, path.with_name("2026-12-04-other.toml"))


def test_an_entry_with_nothing_to_choose_resolves_to_route_b(tmp_path):
    root, _ = checkout(tmp_path / "checkout")
    add_graph_adapter(root)
    _, resolution = _resolve(tmp_path, graph_entry(), plan_entry())
    assert [(p.plan_entry.entry, p.route) for p in resolution.points] == [
        (GRAPH_ENTRY, plans.ROUTE_B),
        (BIGRAM, plans.ROUTE_A),
    ]
    _, resolution = _resolve(tmp_path, graph_entry(sweep={"first": [0, 1]}))
    assert [point.route for point in resolution.points] == [plans.ROUTE_A]
    with pytest.raises(plans.PlanRefused, match="emits a graph, which has no cut"):
        _resolve(
            tmp_path,
            plan_entry(GRAPH_ENTRY, unfixed=list(FIXED), fixed={"ordering": '"end"', "first": "0"}),
        )


def test_benchmarking_conditions_are_replaced_only_by_a_plan_that_says_so(tmp_path):
    """Acceptance scenario 30: a benchmarking plan that names other conditions for an entry
    and block without declaring the replacement is refused; a study plan is not, and neither
    is a benchmarking plan for another block."""
    root, _ = checkout(tmp_path / "checkout")
    block = declared.Block("structure-population", "0.3.0", "xs", "latent", "request", BIGRAM)
    other = conditions.build({**FIXED, "max_len": 32}, KINDS, "request", "whole")
    source = {"plan": {"path": "plans/2026-11-01-earlier.toml", "hash": "sha256:" + "0" * 64}}
    first = declared.declare(root, block, other, source, None)
    assert first.parts[:2] == ("record", "_declared")
    assert declared.declare(root, block, other, source, None) is None  # the same conditions

    with pytest.raises(plans.PlanRefused) as refusal:
        _resolve(tmp_path, plan_entry())
    assert "without declaring that it replaces them" in str(refusal.value)
    assert f"{BIGRAM} in the latent · request block" in str(refusal.value)

    _resolve(tmp_path, plan_entry(mode="study"))
    _resolve(tmp_path, plan_entry(grains=["session"]))
    _resolve(tmp_path, plan_entry(replaces="true"))
    _resolve(tmp_path, plan_entry(fixed={"max_len": "32"}))  # the declared conditions
    with pytest.raises(plans.PlanRefused, match="names two sets of conditions"):
        _resolve(
            tmp_path,
            plan_entry(replaces="true"),
            plan_entry(replaces="true", fixed={"max_len": "8"}),
        )

    head, document = declared.current(root, block)
    assert document["conditions"] == other and document["replaces"] is None
    with pytest.raises(declared.DeclarationConflict, match="says it replaces none"):
        declared.declare(root, block, CONDITIONS, source, None)
    declared.declare(root, block, CONDITIONS, source, head)
    assert declared.current(root, block)[1]["conditions"] == CONDITIONS
    assert [d["replaces"] for _, d in declared.chain(root, block)] == [None, head]
    _resolve(tmp_path, plan_entry())
    assert store.problems(root) == []  # a declaration is not an entry


def test_tbh_plan_resolve_and_tbh_roster_print_what_they_found(tmp_path, capsys):
    root, path = checkout(tmp_path / "checkout")
    assert cli.main(["plan", "resolve", "--root", str(root), "--plan", str(path)]) == 0
    printed = capsys.readouterr().out
    assert '"run": 1' in printed and '"route": "A"' in printed
    path.write_text(path.read_text().replace("max_len = 64\n", ""))
    assert cli.main(["plan", "resolve", "--root", str(root), "--plan", str(path)]) == 1
    assert "setting 'max_len'" in capsys.readouterr().err
    add_graph_adapter(root)
    assert cli.main(["roster", "--root", str(root)]) == 0
    listed = capsys.readouterr().out
    assert GRAPH_ENTRY in listed and BIGRAM in listed and TOPOLOGY in listed
