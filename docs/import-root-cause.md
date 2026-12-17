# Root cause: the target configuration of version 0

**Ruled by the owner on 2026-12-05, as proposed.** The owner asked for the root-cause
methods' code and the earlier harness to be analysed, and for the target configuration of
version 0 to be identified and proposed. This is that account, and its proposal is now the
ruling, with the proposed answer to each of the three choices that were the owner's. The
short form is the last ruled `[[review]]` item of
`imports/predecessor-2026-11-14/classification.toml`. The roster and the targets are now a
tracked table, checked against the tag (below, *The targets table*). The entry writer has
its first family: the published methods and the rule control at the case level (the last
section). Of the three things the writer needs, the owner approved two on 2026-12-05 (*What
the ruling left open*) and asked for the third to be looked into first: the rows that are no
run of their arm (*The root-cause baselines*). On 2026-12-06 the owner accepted the proposal
of that section, ruled that a control declares benchmarking conditions like any roster
entry, and ruled that the two scenarios become five; the names and the form of a shared
read were ruled on 2026-12-07 ([five scenarios](five-scenarios.md)). Root cause is three of
them: `rootcause-case`, `rootcause-trace` and `rootcause-servicegraph`, one for each axis of
the targets table. "The case level", "per trace" and "the graph axis" below are those.

What was read, on 2026-12-04: the earlier harness's root-cause source, both of its plans with
every dated addendum, its tables and findings, and its 2,361 root-cause run records, all at
the imported commit; and the code of each method at the commit the earlier harness pinned,
with the methods' papers. The code of CausalRCA was not at hand, so that method was read
from the earlier harness's adapter, its plan and the paper. Nothing was run.

## The question

The earlier harness recorded eight arguments on its root-cause commands that say how a
ranking was made or what was scored: `phase`, `reading`, `select`, `series`, `subtract`,
`cap`, `extras` and `axis`. Under one arm it landed several separately scored rankings. If
each were a roster entry of its own, the roster would hold a row per reading of every arm.
If they are settings, only one of an arm's configurations can be its benchmarking conditions
in a table. Either way the import has to know which configuration of an arm is the arm's.

## What the eight arguments are

| Argument | Values | What it does | Which arms it reaches |
|---|---|---|---|
| `reading` | `hop1`, `hop0`, `source` | The rule that turns a trace's sample graph into a ranking of services. `hop1`: services upstream of a failed position. `hop0`: the same, with the failed position's own service. `source`: only failed positions with no failed parent | The seven arms that read TRACE's sample graph |
| `subtract` | `none`, `pre` | `pre`: a service's score is its credit rate in the fault window minus its rate in the stretch before the fault. Case level only | The five context arms |
| `phase` | `post`, `pre` | Which stretch of a case is probed. A `pre` probe is the input of a subtracted ranking and has no score of its own | The same seven arms |
| `select` | `window`, `post-nonok` | Which traces of a case are probed: those that start in the fault window, or those wholly inside it that hold a failed span | The same seven arms, and the earliest-error control |
| `cap` | a count; 0 is all | How many selected traces are probed, in start order | As `select` |
| `series` | `latency-50`, `latency-95` | Which latency series of each service CausalRCA is given | CausalRCA |
| `extras` | `topology`, `spans`, or neither | Optional files the export adds to a case folder; the other files are the same with or without them | Read by CIRCA-topology (the topology) and TraceRCA (the spans) |
| `axis` | `ranking`, `trace` | Whether a run ranks once per fault case or once per failed trace | The seven arms and the earliest-error control |

Three facts decide most of what follows.

1. **Five of the eight never reach a published method.** The rank commands of BARO (both
   rows), CIRCA (both rows), PC-PageRank, RCD, TraceRCA and the rule control take none of
   the eight. Each of those methods compares the fault window with the time before it inside
   its own code, so a subtraction or a phase would repeat what the method already does.
2. **A reading is not a property of TRACE.** It is a rule applied to the
   sample graph after the method has run, written for the earlier harness. On the trace axis
   one run writes all three readings and one score file holds them as rows; the recorded
   `reading` there only names the primary (`hop0` in 95 records, absent in 30).
3. **`select` and `cap` have one value per axis in every record:** `window` and 500 at the
   case level, `post-nonok` and 0 per trace.

## What landed

Counted over the exported tag: 735 case-level score files, 150 per-trace score files and 30
graph-axis score files.

| Arms | Scored configurations | Rungs, five seeds each |
|---|---|---|
| `rca/baro`, `rca/rcd`, `control/rule` | one each | xs, s, m, l, xl |
| `rca/baro-bocpd`, `rca/circa`, `rca/circa-topology`, `rca/pc-pagerank`, `rca/tracerca` | one each | xs, s, m |
| `rca/causalrca` | two at the case level, one per series; the graph axis per series (validation on seed 0, test on seeds 1 to 4) | xs, s, m |
| `rca/trace`, `rca/trace-core` (landed before 2026-10-31) | three at the case level: the folder as landed, which is `hop1`, then `hop0` and `source`; one per-trace score file with rows `hop0` and `hop1` | xs, s, m |
| The five context arms (`rca/trace-ig-overwrite`, `-cmi-overwrite`, `-ig-keep`, `-cmi-keep`, `-atomic-cmi-keep`) | six at the case level: three readings, each with and without the subtraction; one per-trace score file with rows `hop0`, `hop1`, `source` | xs, s, m; per trace also l and xl for the two `keep` arms of the core probe |
| `control/trace-earliest` | one at the case level, one per trace | xs, s, m; per trace also l and xl |

In all: 47 separately scored case-level configurations under 17 arm folders, 36 of them under
the seven arms that read the sample graph; 8 per-trace score files; 4 graph-axis
configurations. A published arm's per-trace number is not a run of the method: it is its
case ranking applied to every failed trace of the case, and it sits as a row in the per-trace
score files of the seven arms.

## What the earlier plan registered

- **Published arms:** one configuration each, at the method's published defaults, with no
  sweep. BARO is two arms: with the injection time given, and with its own detector.
- **CausalRCA:** two rows, one per series, "each its own row on both axes", fixed before any
  CausalRCA code or read. Neither is called primary anywhere.
- **The sample-graph arms.** The first two landed on `hop1`. From 2026-10-31 the plan says
  that `hop0` is the primary row on both axes for every such arm and that `hop1` is reported
  beside it; `source` and the pre-fault subtraction are registered as further rows. For the
  five context arms this was fixed before any of their code or reads. The plan also says
  that nothing landed moves: the first two arms keep their landed rows and gain rows beside
  them.
- **Trace selection:** 500 traces from the fault window at the case level, fixed before any
  read; every failed trace of the window, uncapped, per trace.

## What each method's own code takes

| Arm | What runs | Of the eight |
|---|---|---|
| `rca/baro` | The suite's BARO entry point with the injection time, published defaults | none |
| `rca/baro-bocpd` | BARO's change-point detector, then its scorer from the first change point; a case with no change point is a miss | none |
| `rca/circa` | The suite's CIRCA entry point with the injection time | none |
| `rca/circa-topology` | The same scoring head on a graph built from the exported topology | `extras`: the topology |
| `rca/pc-pagerank` | The suite's PC graph ranked by PageRank; it is given no injection time | none |
| `rca/rcd` | The suite's RCD entry point: `gamma = 5`, `bins = 5`, localised; ten seeded runs averaged | none |
| `rca/causalrca` | The authors' training script on the rows after the injection: `gamma = 0.25`, `eta = 10`, 1,000 epochs; ten seeded trainings averaged | `series`: the method takes one latency series and its paper names no percentile |
| `rca/tracerca` | The suite's reimplementation on the exported spans | `extras`: the spans |
| The seven sample-graph arms | TRACE's probe on each selected trace, then a reading | `reading`, `subtract`, `phase`, `select`, `cap`, `axis`: all written for the earlier harness |

The values in the middle column are fixed in the earlier harness's code at the imported
commit and are recorded as no argument, so version 0 of a published arm has no settings.
Where the suite's port or the earlier adapter departs from a method as published, the
earlier harness's own deviation record says so.

## The target configurations

**One target configuration per roster entry and axis.** It is the entry's benchmarking
conditions at version 0. Every other landed configuration of the arm is the same roster entry
at other conditions: it is in the record and in no comparison table, exactly as the
start-view floors are. The roster is then the earlier registry's arms, not their readings.

| Roster entry | Axis | Target configuration | The arm's other landed configurations |
|---|---|---|---|
| `rca/baro`, `rca/baro-bocpd`, `rca/circa`, `rca/pc-pagerank`, `rca/rcd`, `control/rule` | case | the one landed; none of the eight | none |
| `rca/circa-topology` | case | the one landed; reads the exported topology | none |
| `rca/tracerca` | case | the one landed; reads the exported spans | none |
| `rca/causalrca/latency-50`, `rca/causalrca/latency-95` | case, graph | the one landed for that series; on the graph axis the cut frozen on seed 0 | none |
| The five context arms | case | `reading = hop0`, `subtract = none`, `select = window`, `cap = 500` | `hop1`, `source`, and each reading with `subtract = pre` |
| The five context arms | trace | `reading = hop0`, `select = post-nonok`, `cap = 0` | `hop1`, `source` |
| `rca/trace`, `rca/trace-core` | case | `reading = hop0`, `subtract = none`, `select = window`, `cap = 500` | `hop1` (as landed), `source` |
| `rca/trace`, `rca/trace-core` | trace | `reading = hop0`, `select = post-nonok`, `cap = 0` | `hop1` |
| `control/trace-earliest` | case, trace | the one landed on each axis | none |

What that makes of the eight arguments:

| Argument | Class | Why |
|---|---|---|
| `reading`, `subtract` | `setting` (as now) | They vary within an arm; the target fixes one value of each |
| `select`, `cap` | `setting` (as now) | They change the result; one value per axis, which is the target's |
| `series` | `entry` (was `setting`) | The two series are two roster entries |
| `phase` | `entry` (was `setting`) | It names a step: `post` is the scored probe, `pre` the input of a subtracted ranking. A `pre` probe is never an entry |
| `extras` | `mechanics` (was `setting`) | What an arm reads is declared by its adapter; the export's other files do not depend on it |
| `axis` | `entry` (as now) | It names the scored object |

The import states the targets in a table of its own, beside the classification (next
section). The dry run will declare exactly those as each entry's first benchmarking
conditions.

## The targets table

`imports/predecessor-2026-11-14/rootcause-targets.toml` is the root-cause roster of version
0 and its targets: 18 roster entries from the earlier registry's 17 arms (CausalRCA is two).
For each entry it gives the arm's folder, its grain (`time-series` or `request`: *The
owner's word for the entry writer*) and, on each axis the arm landed on, every landed
configuration: the folder of its score file, whether it is the `target`, an `other`
configuration of the same entry, or a `validation` scoring, and its values of the four
arguments that are settings.

```
tbh import targets --root . --name predecessor-2026-11-14 --tree <folder>
```

holds the table against the exported tag and fails closed. It refuses, naming it:

- a landed score file in a folder the table does not name. An arm with several landed
  configurations and no word on one of them stops here;
- a configuration the table names that is landed nowhere;
- an axis of a roster entry without exactly one target (refused when the table is read);
- a rank record that states another value of a setting than the table gives its
  configuration, or a setting the table gives it none of; and a record that names another
  entry (`series`) than the one it is listed under.

On the tag (2026-12-05) the table fits: 59 configurations (case: 18 targets and 29 others;
per trace: 8 targets; graph: 2 targets and 2 validation scorings), which cover all 915 landed
score files of the root-cause tree (735, 150 and 30). The first run of the check found the
table wrong, not the records: the per-trace rank records of the five context arms state
`subtract = none`, which the ruling's words give on both axes and the first draft of the
table had left out per trace.

**Four configurations are stated by the table alone.** The rank records of `rca/trace` and
`rca/trace-core`, as first landed and per trace, carry none of the settings: the arms
landed before the arguments existed. That the first landing is `hop1`, at `window` and 500,
is the reading of the earlier source and plan the ruling rests on; the table says so in its
header, and the check lists the four.

## The three choices that were the owner's

The evidence did not settle these. The owner took the proposed answer to each.

1. **`rca/trace` and `rca/trace-core`: `hop0`, or `hop1` as landed.** For `hop0`: the plan
   makes it primary for every sample-graph arm on both axes, and one rule then defines the
   target of all seven arms. For `hop1`: it is the row these two arms landed with; the
   earlier case-level tables keep it as the arm's own row and read the arms' hypotheses from
   it; and their `hop0` and `source` rankings come from a later probe of the same selection,
   on other hardware at two rungs, because the first probe's work files were gone.
   **Ruled: `hop0`.** The as-landed `hop1` rows stay in the record, at other conditions.
2. **CausalRCA: two roster entries, or one with a target series.** The plan registered two
   rows before any read and names neither; the method takes one series and its paper does
   not say which. **Ruled: two entries.** One entry would have needed a series picked now, on
   nothing the earlier harness fixed.
3. **`hop0` or `source` as the target reading.** The plan fixed `hop0` as primary before the
   context arms were read, and registered `source` as a further row. **Ruled: `hop0`.** A
   target is not chosen again on results.

## What the ruling left open

The ruling left three things to the roster and the writer. The table above does not decide
them. Two are ruled; the third is the next section.

**1. A per-trace entry and the readings one score file holds. Ruled on 2026-12-05, as
proposed.** On the case axis each reading has a ranking and a score file of its own, so each
is an entry. Per trace it is otherwise: one run of an arm ranks every failed trace under
every reading, and one score file holds the readings as rows (`rca/<arm>/hop0`, `/hop1`, and
`/source` for the five context arms). **One per-trace entry per roster entry, at the
target's conditions.** Its score is the score file, carried as every imported score is
(whole, as ruled that day; since the owner's ruling of 2026-12-08, but for a field the
import names as deprecated, and none is named in a per-trace score file). Its number in a
table is the row of the target reading, `hop0`, which 95 of the 125
score records of the seven arms name as primary (the other 30, of the first two arms, name
none). The rows of the other readings are in the carried file and are no entries: nothing
was scored separately for them, and a score file in two entries is what `closure` counts as
a fault.

**2. Rows that are no run of their arm.** The owner asked for the motivation of these rows
and for a way to represent the root-cause baselines, and accepted the proposal of the next
section on 2026-12-06.

**3. The graph axis of CausalRCA. Ruled on 2026-12-05, as proposed, and written on
2026-12-09 (*The entries: the service graph of CausalRCA*, below).** For each series and
rung the cut was chosen once, on the validation split of seed 0 over 15 candidate values,
written to a freeze file of its own, and read on the test split of seeds 1 to 4. **A
graph-axis entry for each of the four test seeds,** with that freeze; seed 0's score file is
a validation scoring, a step of the freeze, and is listed as not imported with that reason.
A cell of four seeds is exploratory by the PRD's own rule (five to publish) and says so: the
graph axis of version 0 then has no headline row, which is what the earlier harness landed.
The entry's unscored block names the corpus the cut was chosen on, since format 0's freeze
has no field for a validation step on another corpus.

**The freeze of the graph axis and `timing`. Ruled on 2026-12-09.** Measured on all 24 test
scorings: the graph freeze ran after the method's run on the test corpus (the rank run of
seeds 1 to 4) and before the graph scoring that applied the cut. The dry run's `timing`
asked that an entry's freeze is earlier than the start of its test read, and would have
counted all 24. The owner ruled for the first of three ways put to them: **for a cut that
the score step applies, `timing` asks that the freeze is earlier than that score step,**
not earlier than the method's run on the test corpus. The method chose nothing (its
case-level entry says `freeze: null`); the cut was chosen on seed 0 and frozen before any
test corpus was scored with it. The PRD's acceptance scenario for an imported result with
a freeze still words the order against the test read, and needs a clause for such a cut:
listed for the owner.

## The root-cause baselines

The owner's question of 2026-12-05, before ruling on the rows that are no run of their arm:
why `control/trace-callees`, `control/trace-random` and `floor/trace-topology` exist, whether
the same baseline is repeated in several files, and how the root-cause baselines should be
represented. The owner's recollection: they are baselines that show how hard the benchmark
is by measuring it with a simple heuristic; they need not sit in one table with the
benchmarked methods, and they must appear next to the headline.

What was read, on 2026-12-05: the earlier harness's registry of arms, its two plans with
their dated addenda, its per-trace scoring and report stages, all at the imported commit;
the benchmark's per-trace scorer at the pinned commit; and every landed score file of the
root-cause tree. Nothing was run but counts over the exported tag.

### What they are

The recollection is right, and the earlier harness says so in its registry: a class of its
own, *floor-control*, "declared inputs, no learning", opened before the first root-cause run
for the controls every root-cause table carries beside the methods, and added to with each
axis since. The class has seven members, and they are of two kinds.

**Two rank.** A program of the earlier harness reads what a method may read and writes a
ranking, which is scored as any method's is.

| Row | Axis | What it is |
|---|---|---|
| `control/rule` | case | A three-rule alert counter on the exported series |
| `control/trace-earliest` | case, trace | The service that holds the earliest failed span of a trace |

Both have a folder, a ranking, a rank record and a score file, and both are roster entries
in the targets table already.

**Five are computed by the scorer, with no ranking.** The benchmark's scorer is called
without a prediction and answers from the corpus itself. No program of any method ran, and
none of the five has a folder, a ranking or a score file of its own.

| Row | Axis | What the scorer computes | Why it was registered |
|---|---|---|---|
| `control/random` | case | The expected hit rate of a uniformly random ranking of the corpus's services. Analytic, never sampled | Chance |
| `control/trace-random` | trace | The same expectation over the services of one trace, and over its positions | Chance, per failed request |
| `control/trace-callees`, readings `hop1` and `hop0` | trace | The expected hit rate of a random ranking of only the services below a failed span in the trace's call tree | The plan calls it the predict-all audit of the axis: what naming everything under the failure earns |
| `floor/trace-topology`, readings `hop1` and `hop0` | trace | The sample-graph arms' own reading rule, run on the trace's true call tree in place of a learned graph | What an instrumented call tree gives. The plan reads the distance from an arm to this row as the price of learning the graph |
| `floor/topology` | graph | The deployment's call topology, coarsened to services, scored as a service graph | The data-free reference of the graph axis |

The two readings are the two readings of the rule the sample-graph arms apply (`hop1`:
services below a failed span; `hop0`: the failed span's own service too), so that each
reading of an arm has its reference under the same reading. `control/trace-random` has no
reading: it does not look at the failed spans. The registry's own comment calls the callees
"direct"; the scorer takes the whole subtree below each failed span, as the plan says.

The earlier plan used them as the owner remembers. A hypothesis registered for rung l asks
each arm read there to beat the best of the earliest-error control, the callees expectation
and the random expectation by a stated margin, and calls those three "the heuristics an
operator already has". Others ask that no arm beats the call-tree floor, and that an arm
comes within a stated margin of it.
So `control/trace-random` and `control/trace-callees` bound the axis from below, and
`floor/trace-topology` from the other side: it is not a difficulty baseline but a reference
that knows the structure the arms have to learn. Its name follows the structure benchmark,
where the topology floor is the reference class too.

### Whether they are repeated

They are, and that is how they landed: the earlier scoring step computed them again in every
score file it wrote, and its report read them from the first arm it was given and checked
that the copies agree. Measured on the tag:

| Row | Where it is carried | Copies | Distinct by corpus |
|---|---|---|---|
| `control/random` | the `random` block of every case-level score file | 735 | 25, and one per rung: it depends on the number of services only |
| `floor/topology` | the `floor_topology` block of every graph-axis score file | 30 | 15: two series a corpus |
| `control/trace-random`, `control/trace-callees` (two rows), `floor/trace-topology` (two rows) | rows of the per-trace score file of each of the seven sample-graph arms | 625: five rows in 125 files | 125: five rows on 25 corpora |

A corpus's per-trace rows are carried seven times at rungs xs, s and m and twice at l and
xl. The 25 per-trace score files of `control/trace-earliest` carry none: it was scored for
its own rows only.

**The copies are not all byte for byte equal, and the difference is explained.** A
sample-graph arm reads a trace through a window that starts after `c` context positions, a
value its freeze chose, and the scorer writes five fields that follow the window into every
row it computes beside the arm: `c` itself, the position hits (`p@1`, `p@3`), and two
counts (traces skipped as too short, root-cause positions inside the context). On 16 of the
25 corpora every arm has the same `c` and a row has one content; on 6 it has two and on 3
it has three, one for each `c` among the arms. Outside those five fields every row has one
content on every one of the 25 corpora, which is the check the earlier report made. Every
service-level number, the hit rates the earlier tables print, is the same in every copy. What
moves with `c` is the position-level expectation of `control/trace-random` and the two
counts.

The broadcast rows (a published arm's case ranking applied to every failed trace) are
repeated the same way: 1,110 copies of 180 rows. Each names the SHA-256 of the ranking it
was computed from, and in 1,110 of 1,110 that is the tracked ranking of the arm's own
case-level result on that corpus.

### How they are represented

**Accepted by the owner on 2026-12-06, as proposed.** Point 1 is as the owner ruled it the
same day.

**A baseline is one of two things, by whether a program ranked.**

1. **A control that ranks is a roster entry, and is reported with the baselines.**
   `control/rule` and `control/trace-earliest` are entries already, each with a built-in
   adapter at version 1 as the PRD has it. In a table they stand in the reference block of
   point 5, not among the benchmarked methods: the owner's word of 2026-12-05 (below). A
   control declares benchmarking conditions like any roster entry, at most one set per
   entry and block; what keeps its row out of the methods' block is the kind of entry it
   is (owner's ruling, 2026-12-06).

2. **A number the scorer computes with no prediction is a reference row, and is no roster
   entry, at version 0 or later.** It is a property of a corpus under a scorer, not of a
   method: there is no adapter to version, no conditions, no freeze, no prediction to save
   or publish, and nothing to run behind the barrier. `floor/trace-topology` could not be
   run there at all, since it reads the true call tree, which no method process may see.
   Making the five into entries would give them an address made of nothing.

3. **A reference row is recorded once per corpus, not once per arm.** One reference record
   per corpus, benchmark version and scored object, beside the export manifests:
   `record/_reference/rootcause/<bench>/<rung>/<variant>/seed=<k>/<object>`. It holds each
   reference row of that object: its name, the scoring call that gives it (the scorer's
   mode and the reading), and the scorer's output for it. A field that follows an arm's
   window is held by context length, so nothing landed is dropped and nothing is chosen.

4. **At the import, the record is taken from the landed copies and the copies are checked.**
   A tracked table beside the targets table names the five reference rows and where each
   is carried. The dry run reads every copy, and stops at a row of a score file that is
   neither a reading of the file's arm, a broadcast row, nor a named reference; at two
   copies of one corpus that differ outside the window fields; and at two copies of one
   context length that differ at all. The reference record lists the score files it was read
   from, by path and hash. The score files stay in their entries, so `closure` does
   not change.

5. **In a table, a reference block stands beside the headline block.** Every root-cause
   table of a scored object prints, next to its headline rows and over the same rungs and
   columns, the reference rows of that object, each summarized as an entry's cell is. A
   reference row is not ranked among the methods and enters no paired comparison. The
   reporter refuses to write a table for a corpus whose reference record is missing, so a
   headline cannot appear without them. Per trace, at the target reading: the random
   expectation, the callees expectation `hop0`, the call-tree floor `hop0` and the
   earliest-error control; the `hop1` references stay in the record for the `hop1` rows.
   At the case level: the random expectation, the rule control and the earliest-error
   control. On the graph axis: the topology floor.

6. **At version 1, a reference record is written by a truth-side step of the harness,**
   one scoring call per corpus and scorer version, and no score file repeats it. The calls
   are added to the root-cause scoring program with the root-cause scenarios (M7).

7. **Broadcast rows, as first proposed, with one addition.** They are no entries at version
   0. Since each names by hash the ranking it was computed from, the import can say whose
   it is: the per-trace reference record lists a corpus's broadcast rows under the roster
   entry each belongs to, and the per-trace table may then show the published arms in its
   reference block, which is how the earlier harness reported them. At version 1 a
   case-level entry's per-trace number is a scoring call on its own ranking and belongs to
   that entry.

**What this asks of the PRD and the plan,** for the owner:

- Non-Negotiable 2's *built-in* form names "a floor, a reference row or a control" and
  keeps each "as an ordinary adapter". That fits a control that ranks. A row the scorer
  computes with no prediction has no adapter, and the PRD has no word for it.
- The plan's record layout (D2) has no folder for a reference record, and the reporter (M5)
  no reference block.
- A reference record needs a small written form of its own, fixed like the entry formats
  before anything lands.
- The PRD's comparison tables (Output 2) have no reference block beside the headline block.

Accepted, and not built yet. A reference record's path names its scenario, and the five
names are ruled since 2026-12-07 ([five scenarios](five-scenarios.md)): the record is kept
by scenario. The per-trace score files are carried in the
per-trace entries of the seven arms either way.

## The owner's word for the entry writer (2026-12-05)

Four things were put to the owner in the session of 2026-12-05, when the entry writer met
them. The fourth, how a file from a re-run is recorded, is in [the import](import.md).

**1. A result with no freeze.** The published arms and the rule control chose nothing on
validation, and the earlier harness wrote no freeze for them. The record's reader refused a
test-split entry without one. **Ruled: in format 0 an imported test entry may state `freeze:
null`,** which says that the earlier harness froze nothing for it; the start of its test
read is recorded as for any entry. Format 1 does not change: a result this harness runs
always has a freeze. PRD acceptance scenario 11 says that a landed result carries a freeze,
and needs a sentence for such imports: listed for the owner.

**2. The grain.** Root-cause records state no grain, and the PRD names two (request,
session). **Ruled: a third word, `time-series`.** An arm that reads the exported series
carries `time-series`; an arm that reads traces carries `request`; and the size of the bin
is recorded as a fixed setting. By the inputs each arm declares in the earlier registry:

| Grain | Roster entries | What they declare reading |
|---|---|---|
| `time-series` | `rca/baro`, `rca/baro-bocpd`, `rca/circa`, `rca/circa-topology`, `rca/pc-pagerank`, `rca/rcd`, the two of `rca/causalrca`, `control/rule` | the exported series of each service |
| `request` | the seven sample-graph arms, `control/trace-earliest` | the corpus's request view |
| `request` | `rca/tracerca` | the exported spans of the request view |

The bin is the export's: one width a rung in every export record of the tag (30 s at xs, 15
s at s, 60 s at m, and 180 s at l and xl, where the earlier harness relaxed its bin rule
and says so). It reaches only the arms that read the series. "A fixed setting" is a setting
in the entry's conditions, in the PRD's sense of a setting the plan fixes, written
`bin_width_s`; not the classification's class `fixed`, which holds one value for every
record of a command and could not hold a width that differs by rung. That was the agent's
reading, and the owner confirmed it on 2026-12-06. The PRD's definition of conditions names the grain as "request or
session" and gains the word: listed for the owner.

**3. The controls, and `select` and `cap`.** The question was how a roster entry with a
target on two axes at different values of `select` and `cap` fits the rule of one set of
benchmarking conditions per entry and block. The owner's answer: "The control entries are
simple heuristic baselines and should be reported separately. 'select' and 'cap' are fixed
settings for how these baselines were built. Verify the original harness."

Verified at the imported commit and on the tag:

- `--select` and `--cap` are required arguments of the two programs that read traces: the
  one behind the seven sample-graph arms and the one behind the earliest-error control.
  No published arm takes them, and the rule control does not.
- 930 records carry them, with one pair of values per axis in every one: `window` and 500
  in the 780 case-level records, `post-nonok` and 0 in the 150 per-trace records. 40 of the
  930 are the earliest-error control's (15 and 25); 890 are the sample-graph arms' (765
  and 125).
- The earlier plan fixed each pair before the first read on its axis, and its findings call
  the per-trace selection independent of the arm.

So the two are fixed in the earlier harness, as the owner says, and they stay settings of
an entry, with the one value its axis has: settings in the entry's conditions, as for the
bin (confirmed on 2026-12-06).

**The owner's ruling of 2026-12-06 on the controls.** The agent had read the answer as
saying that a control sets no benchmarking conditions. The owner replaced that reading: a
control that ranks (`control/rule`, `control/trace-earliest`) declares benchmarking
conditions like any roster entry, at most one set per entry and block, and is kept out of
the methods' block by what kind of entry it is, which places its row in a separate
reference block beside the headline block. The dry run declares a control's conditions
with the others, and a check of its own, `controls beside methods`, counts any control
whose declared conditions differ from those of the methods it is shown beside in the
grain, `bin_width_s`, `select` or `cap`.

How the check reads "the methods it is shown beside" was the build's reading; the owner
confirmed it on 2026-12-09, and it is the owner's now. A reference block stands beside the methods' block of the same table (a scenario,
a benchmark version and a rung), variant and grain, so a control is compared with every
method that has declared conditions there. It is counted when no method of its table and
variant is declared at its grain, and when it and a method of its block state different
values of one of the three settings. A setting that one of the two states and the other
does not is no difference of value: `rca/tracerca` reads the exported spans and its
program takes no trace selection, so there is nothing to hold against the `select` and
`cap` of `control/trace-earliest`. Every such pair is printed by the dry run, as a report
and not as a count.

**The question of two axes is replaced.** The seven sample-graph arms are benchmarked
methods, take the same two arguments, and have a target per case and a target per trace.
The owner ruled on 2026-12-06 that the two scenarios and their scored-object axes become
five scenarios, so each of those arms has one set of conditions per block in each
scenario. The names of the five and the form of a read that two scenarios share were ruled
on 2026-12-07 ([five scenarios](five-scenarios.md)); the arms' entries are not written yet.

## The entries: the published methods and the rule control

The first family of root-cause entries: ten roster entries, each with the one case-level
configuration it landed (`rca/baro`, `rca/baro-bocpd`, `rca/circa`, `rca/circa-topology`,
`rca/pc-pagerank`, `rca/rcd`, `rca/tracerca`, the two of `rca/causalrca`, and
`control/rule`). 180 landed configurations: `rca/baro`, `rca/rcd` and `control/rule` on five
rungs, the other seven on three, five seeds each. `importer/rootcause.py` writes them; the
dry run walks every landed configuration the targets table names, and lists the rest as not
imported with the family as the reason.

**The links are hashes.** A score record states the SHA-256 of the rank record it scored, of
the ranking it wrote beside its score, and of the score file; a rank record states the
SHA-256 of the export record it read. Each record also names the folder of the one before
it, but as a path on the machine that ran it, which is absolute in a part of the tree, so
the writer does not follow the folder: it takes the one record of the corpus, of the right
command, whose results have the stated hash. Measured with the writer over all 180: every
one has exactly one such rank record and exactly one such export record, the ranking and the
score file each have the hash the score record states, and the score record's numbers are
the score file's.

**What an entry holds.**

- *Coordinates:* the roster entry, the corpus, the split `test`, and as benchmark version
  the release the export record states for the corpus.
- *Conditions:* the grain of the roster entry, and no setting but the bin: 165 entries read
  the exported series and carry `bin_width_s` (30 at xs, 15 at s, 60 at m, 180 at l and xl),
  15 are `rca/tracerca`, which reads spans and carries none.
- *No freeze.* `freeze: null`, and the start of the rank step as the start of the test read.
- *Steps:* `export`, `test-read` (the rank step) and `score`, each with the hashes its
  record states, under the earlier names. No root-cause record names a replica, so every
  step says `no replica named`.
- *The prediction* is the ranking keyed by case that the earlier score step wrote beside the
  score and that the tag tracks, under the hash the score record states (`hashed: by the
  predecessor`). The ranking keyed by position, which the method wrote and the tag does not
  track, is named by its hash on the `test-read` step.
- *The score* is `score-rca.json`, whole.
- *The unscored block* holds, field by field from fixed lists, what the three records say
  beside the score: the method's code and its counts, the score step's counts, and of the
  export the label fields it read and did not read, its series and its bin rule. A field in
  no list stops the import. The label values the export read, the per-case diagnostics and
  the package listings stay in the tracked records, which the entry names.
- *The dataset revision* is the one every fetch of the corpus in the tag states (`v0.3.0`
  in all 180). No record links a fetch to an export, so no fetch is a step.

An entry is 7 to 10 kB.

**The rule control declares benchmarking conditions like any roster entry** (the owner's
ruling of 2026-12-06, above). The import declares first benchmarking conditions for all ten
entries, one a rung: 36 declarations, 31 of the nine published entries and 5 of
`control/rule`. Its row is kept out of the methods' block by the kind of entry it is. On
every one of the five rungs its declared conditions are those of the methods of its block
(eight at xs, s and m; `rca/baro` and `rca/rcd` at l and xl): the grain `time-series` and
the rung's bin. `controls beside methods` counts 0 of 5.

**Scoring again.** A landed ranking is scored by the root-cause scoring program's
`score_rca`, or by `run_averaged` where the score record states an aggregation over a case's
runs (`rca/rcd` and the two of `rca/causalrca`), with the bootstrap the score file states.
All 180 were scored again on 2026-12-06 in the scoring environment root cause has of its
own, on Python 3.12, which the landed scores were computed under: 125 by `score_rca` and 55
by `run_averaged`, and every one gives the landed score exactly. Under the version's
environment on Python 3.11, the day before, five had differed by one unit in the last place
of one number: [the import](import.md), *The dry run with the root-cause family*.

## The entries: the arms that read traces, at the case level

The second family, written on 2026-12-07: the seven sample-graph arms and
`control/trace-earliest`, with every case-level configuration the targets table names for
them. 555 landed configurations on rungs xs, s and m (185 a rung): 120 are targets (eight
roster entries, three rungs, five seeds) and 435 are the same roster entries at other
conditions (another reading, or the subtraction). All are entries of `rootcause-case`.
Measured with the writer over all 555: none is refused.

**The links are hashes, and for the export a hash and a folder.** The score record states
the hash of the rank record, as before. The rank record states the hash of the export
record, but the export is deterministic, and on these corpora the tag holds several export
runs whose records are the same bytes: for 350 of the 555 the hash is that of more than one
export record of the corpus. The rank record also names the folder its export wrote to, so
the export meant is the one record with the stated hash that recorded writing to that
folder. With the two links together every one of the 555 has exactly one. A hash that two
records share and nothing tells apart is no link, and stops the configuration.

**A sample-graph arm reads a cell of the structure tree.** Its rank record names the cell
(`code.cell`), states the SHA-256 of the freeze file that fixed the cell's values and cut,
and holds what its probe said of itself: the hash of the model, the chosen context,
particles and guidance, and the cut. The freeze's path is a local one in a part of the
records and is no link. The writer takes the one type-level entry of that cell, on the
arm's corpus, whose freeze file has the stated hash, and requires the probe's model, chosen
values and cut to be that entry's. `rca/trace` and `rca/trace-core` read cells of the main
results (`trace/cli-atomic/shipped/frozen`, `trace/core/shipped/frozen`); the five others
read cells of the context family, under the context freeze. Where one probe served several
arms it states a cut for each cell it read, and the arm's own cell is the one compared.

**What such an entry holds, beside what a published one does.**

- *The freeze* of the cell it reads, whole: the path, the commit, the time, the cut, the
  chosen values and the settings the validation read was given another value of. Its values
  and its cut were chosen on the structure validation split, and the unscored block says so
  (`reads.scenario`), with the cell and the conditions digest of the cell's entry.
- *Steps:* the cell's `prepare`, `training`, validation and `freeze` steps, in the words of
  the cell's own entry, then `export`, `test-read` and `score`. The `test-read` step carries
  the hashes of the model and of the freeze file beside those of the export and the
  ranking. The cell's own test read is no step: the arm reads the model, not that read.
- *A subtracted ranking* (225 configurations) names by hash the rank record of the ranking
  before the fault. That run is a step, `pre-read`, and its hash is on the `test-read` step.
  A configuration whose record names such a ranking where the targets table states no
  subtraction, or the reverse, is not walked.
- *Conditions:* the four settings the targets table gives the configuration (`reading`,
  `subtract`, `select`, `cap`) and the grain `request`. 30 rank records of the first two
  arms state none of the four (they landed before the arguments existed) and the table
  states them, as `tbh import targets` reports; a record that states one must state the
  table's value. The settings of the cell the arm reads are not in its conditions: they are
  the cell's, named by the digest.
- *The planned budget* is the cell's (the training steps), and the time spent is that of
  the cell's training and validation with the arm's own export, rank and score.
- *The unscored block* gains, from fixed lists, the rank record's counts of traces and
  cases, the starts of the periods before each fault, the hashes of the probe's work files,
  and the probe's own plain facts. Where the probe ran, its package versions and the local
  paths of its code and model are not carried.

`control/trace-earliest` reads no model: no freeze, no cell, two settings (`select`,
`cap`). An entry is 8 to 23 kB.

**On the tag, 2026-12-07,** on the laptop with root-cause truth held: all 735 case-level
configurations are entries of `rootcause-case` and all 735 land. `re-scoring` is 0 of 735:
every ranking, scored again in the root-cause scoring environment, gives its landed score
exactly, the 555 new ones included. 24 more first benchmarking conditions are declared (the
eight roster entries on three rungs), 60 in the scenario; `benchmarking conditions` is 0 of
198 over the whole import and `one conditions` 0 of 369. `controls beside methods` is 0 of
8: the rule control on five rungs, and `control/trace-earliest` on three, where its `select`
and `cap` are those of the seven sample-graph arms beside it. Beside `rca/tracerca`, whose
program takes no trace selection, it states two settings the other does not: 6 pairs,
reported and not counted. That reading of "the methods a control is shown beside" is the
owner's since 2026-12-09.

**Approved as built on 2026-12-09:** an arm's conditions (the four settings of the targets
table and the grain, with the cell's settings named through the cell and its digest); the
cell's steps as steps of the arm's entry, with their time in its spend; and the export
told apart by the folder the rank record names where two export records are byte-equal.
The list is in [the import](import.md), *Choices approved as built*.

**The `hop1` configurations say that they are `hop1`** (owner's ruling, 2026-12-09: `hop1`
is imported, and wherever it appears it says that it is `hop1` and is never read as `hop0`
or as an entry's headline number). Measured with the writer: 180 of the 735 case-level
entries are at `reading: hop1` (105 with no subtraction, 75 with it), each of the seven
sample-graph arms among them. Every one states `hop1` in its conditions, so it sits under
a conditions digest of its own; none is a target, so none sets benchmarking conditions and
none is in a comparison table. 30 of them, of `rca/trace` and `rca/trace-core`, come from
the arm's unsuffixed folder, whose rank records state no reading: the targets table states
it, and a test holds the table to it. No entry at `reading: hop0` names a source file of a
`hop1` folder.

## The entries: the arms that read traces, per failed trace

The same eight roster entries in the scenario `rootcause-trace`, written on 2026-12-08: one
entry for each of the 150 landed per-trace score files. The seven sample-graph arms and
`control/trace-earliest` landed on rungs xs, s and m; `rca/trace-ig-keep`,
`rca/trace-cmi-keep` and the control also on l and xl. Every one is its roster entry's
target (ruled on 2026-12-05: one per-trace entry per roster entry, at the target's
conditions). Measured with the writer over all 150: none is refused.

**The links are those of the case level.** The score record (`score-trace`) states the hash
of the rank record (`rank-trace`), of the per-trace ranking it scored and of the score file;
the rank record states the hash of the export record, names the cell it reads and states
the hash of that cell's freeze file. All 150 have exactly one rank record with the stated
hash, and one export with the stated hash that recorded writing to the folder the rank
record names. A probe that served two arms states a cut for each cell it read, and the
arm's own is the one compared, as at the case level.

**What such an entry holds.**

- *Conditions:* the settings the targets table gives the configuration. For a sample-graph
  arm `reading = hop0`, `subtract = none`, `select = post-nonok`, `cap = 0`; for the control
  the last two. The grain is `request`. The 30 rank records of `rca/trace` and
  `rca/trace-core` state the selection and no reading (they landed before the argument
  existed), and the table states it.
- *The freeze* of the cell the arm reads, with that cell's training, validation and freeze
  steps, then `export`, `test-read` (the rank run) and `score`. The control has no freeze.
  A per-trace ranking is never subtracted, so no entry has a `pre-read` step.
- *The score* is the per-trace score file, carried as every imported score is (no field of
  it is named as deprecated). It holds the arm's readings as rows (`<arm>/hop0`, `/hop1`,
  and `/source` for the five context arms), and, in the files of the seven arms, the rows
  that are no run of the arm: the five reference rows and the broadcast rows of the
  published arms. The control's file holds its one row.
- *The entry's number* is one row of that file: the row of the target reading
  (`<arm>/hop0`), or the control's one row (`control/trace-earliest/earliest`). The unscored
  block names it (`row`). The writer requires the row to be a reading of the arm (the
  scorer's mode `arm`) at the configuration's `select` and `cap`, the score record's
  metrics to be the file's for every row, and the record's random level and counts to be
  those of the row it summarised (below). The score records of the first two arms name no
  primary reading; the entry's row is `hop0`, as ruled.
- *The unscored block* gains, from fixed lists: the readings the ranking holds, its counts
  of candidate, skipped and folded traces, and from the score record the window's context,
  the trace length, the counts of cases and traces, the primary reading, whether the scorer
  wrote every row or the arm's alone, and the name of its file of rows per trace, which
  the tag does not track (its hash is on the `score` step). Where the rank step ran (the
  score record repeats the device) is not carried.

- *The other rows of the arm, and the row the score record summarised* (owner's ruling,
  2026-12-09, on `hop1`). The carried file holds the arm's rows under its other readings
  too: `<arm>/hop1` in all 125 files of the seven arms, `<arm>/source` in 95. A row has no
  field for its reading; its name carries it, with the scorer's flag `hop0`. So the
  unscored block lists them, by reading (`other_readings`), as rows that are no entry's
  number. It also names the row the landed score record summarised (`score_record_row`:
  the record repeats one row's random level and counts). For the 95 records that name a
  primary reading that row is the entry's own. The 30 records of `rca/trace` and
  `rca/trace-core` name none: the earlier scoring step of that time took the `hop1` row by
  name (read in the earlier source at the commit those 30 steps ran at), so their entries
  say `score_record_row: <arm>/hop1` beside `row: <arm>/hop0`. In all 30 the record's
  random level, its counts and its counts of cases and traces are also those of the `hop0`
  row: nothing that differs between the two readings reaches the entry from the record.
  The writer requires the record's random level and counts to be those of the row it
  summarised. Over the 150 landed entries (dry run of 2026-12-09): 125 list other readings
  (`hop1`, and `source` in 95), the control's 25 list none, and the row the record
  summarised is the entry's own in 120 and `<arm>/hop1` in the 30 of the first two arms.

**The prediction is the per-trace ranking, and it has to be held.** The rank run wrote
`ranking-trace.json` beside its record; the tag tracks the record and not the file. The
rank record and the score record both state the file's SHA-256, so the entry carries a hash
the earlier harness recorded (`hashed: by the predecessor`). Nothing tracked states the
file's size, which an entry's prediction states too. So the writer reads the file among the
held files, in the folder the rank run recorded writing to (`<held>/<its output
folder>/ranking-trace.json`), and takes the size from it; the dry run's staging then checks
the held file against the recorded hash, and an entry whose file is another content does
not land. A configuration whose ranking is not held is not walked, with that as the reason:
the import cannot pass around a missing file. A folder that a record states as a path of
the machine it ran on is no held folder. The owner approved this as built on 2026-12-09, in
place of a tracked table of sizes: a host that runs the whole import holds the 150 rankings
among its held files.

All 150 files were found, each by the hash its records state: 120 in work folders on the
laptop and 30 (the first two arms, on xs, s and m) in the output folder of the replica
their rank record's folder names. They are 1.81 GB. All 150 are in the private staging
store since 2026-12-08: each was copied inside the object store from its replica's output
folder to its content address, and the store's own SHA-256 of the copy is the recorded hash
in 150 of 150.

**Scoring again.** The root-cause scoring program has a call for a per-trace ranking since
2026-12-08, `score_rca_trace`: the benchmark's per-trace scorer on every reading the ranking
holds, given the selection the ranking states, with the bootstrap the entry's row states.
It gives one row a reading. The rows of a landed score file that are no run of the arm
cannot come from the arm's ranking (the scorer computed them with no prediction, or from
another entry's ranking), so `re-scoring` compares the rows the call gives with the rows of
the landed file that are readings of the arm, and requires them to be the same rows
(approved as built on 2026-12-09; the file's other rows stay carried as landed and are
verified when the reference records are built). To
score a per-trace ranking again a host must hold the corpus's trace labels and its request
view beside the labelled cases.

`control/trace-earliest` declares benchmarking conditions in this scenario too, and
`controls beside methods` holds them against the arms of its block.

**On the tag, 2026-12-08,** on the laptop, with the 150 rankings among the held files, the
root-cause truth of all 25 corpora held for the case level and that of rung xs for the
per-trace scorer: all 150 are written and all 150 land, so 1,995 entries land in all.
`not walked` is 0 of 2,805. `re-scoring` is 0 of 775: the 735 case-level rankings and the 40
per-trace rankings of rung xs each give their landed score exactly, the per-trace ones as
the rows of their arm's readings. The per-trace rankings of rungs s, m, l and xl (110
files) are not scored again here: on the laptop a medium-rung file takes over a minute,
which is work for a host in the cloud. 30 more first benchmarking conditions are declared
(eight roster entries on three rungs and three on two more), 228 in all, and
`benchmarking conditions` is 0 of 228; `one conditions` is 0 of 399 and `digest` 0 of 1,995.
`controls beside methods` is 0 of 13: the earliest-error control on five rungs of this
scenario, beside the seven arms at xs, s and m and the two that landed at l and xl, with
the eight of before. 2,905 of the 6,395 landed score files are in an entry and 1,870 are
listed as not imported (1,840 under the first per-sequence rule and the 30 of the graph
axis). The counts that are not zero are the ones of before, for the same reasons
(`inventory` 1,620 of 4,525, `landing` 810, `closure` 1,620: the TRACE family's files of
rungs m, l and xl are not staged on the laptop; `re-runs` 40 of 40: no structure truth
held). An entry of this scenario is 10 to 108 kB: it carries a score file of up to 18 rows.

## The entries: the service graph of CausalRCA

The scenario `rootcause-servicegraph`, written on 2026-12-09: the two roster entries of
CausalRCA (`rca/causalrca/latency-50`, `rca/causalrca/latency-95`) on rungs xs, s and m. 30
landed score files: 24 test scorings, on seeds 1 to 4, are entries, and the 6 on seed 0 are
validation scorings, steps of a freeze and no results, listed as not imported with that
reason (ruled on 2026-12-05). Measured with the writer over all 30: none is refused.

**What is scored.** The method learns a graph over services for every case. The earlier
case-level score step collected the graphs of a corpus in a file beside its ranking
(`graph.json`) and recorded the file's hash; a later step scored each case's graph with the
benchmark's service-graph scorer at a cut, and wrote the mean over the cases. So the
prediction is tracked, under a hash the earlier harness recorded.

**The links are hashes.** The score record states the hash of the case-level score record
of its series, and that record states the hash of the graph file. The score file names its
freeze file by path and hash. The freeze file states the hash of the record of the
validation scoring it was chosen on; the freeze run's record states the hash of the freeze
file. All 30 score records name the one case-level score record of their series, and all
24 test scorings have one freeze file, one freeze run and one validation scoring.

**It shares its test read.** The method ran once on a corpus, and that rank run is the
test read of the series' case-level entry. A service-graph entry is built on that entry:
the same coordinates but for the scenario, the same conditions (the grain `time-series`
and the bin), the same export and test read in the same words, and the two tied by the
read as it was recorded. `shared reads` holds it, as for a per-sequence result and its
cell. The case-level score step wrote the prediction, so it is a step of this entry too,
`case-level-score`.

**The freeze, and the order it is held to.** The cut was chosen once a rung and series, on
the corpus of seed 0, over a grid of 15 values, by a rule the freeze file states (the
largest mean directed F1 over that corpus's cases, ties to the larger cut). The writer
checks the choice: the validation numbers the freeze file states are those of the
validation score file, and the stated cut is the one the rule picks from them. The freeze
file states no time, so the freeze's time is the end of the run that wrote it, and its
commit that run's.

In all 24 the freeze run came after the method's run on the test corpus and before the
scoring that applied the cut. The method's run was given no cut: its case-level entry says
`freeze: null`. So the entry's cut says who applied it (`applied_by: score`), and the
freeze is held to be earlier than the start of that score step, by the format-0 reader at
landing and by the dry run's `timing` (owner's ruling, 2026-12-09). An entry whose cut
says so has exactly one step named `score`.

**What such an entry holds.**

- *Steps,* in the order they ran: the validation corpus's export, rank run and case-level
  score (`validation-export`, `validation-read`, `validation-case-level-score`), in the
  words of that corpus's own case-level entry; the corpus's own `export`, `test-read` and
  `case-level-score`; then `validation-scoring`, `freeze` and `score`. The time spent is
  that of all nine.
- *The prediction* is the graph file, `hashed: by the predecessor`.
- *The score* is the score file, carried whole: each case's numbers at the cut, their mean
  over the cases, and the deployment topology's row (`floor_topology`), which the scorer
  computed with no prediction and which is a reference row.
- *The unscored block* holds what the freeze file says beside the cut (the grid, the
  validation numbers at each value, whether the choice was at an end of the grid), the
  corpus the cut was chosen on (`cut_chosen_on`: format 0's freeze has no field for a
  validation step on another corpus), the rank and export blocks of the case-level entry,
  and the word that the cell is exploratory.
- *Every field* of a score record, a freeze run's record and a freeze file is in a list,
  as for the other families.

**A cell has four seeds, and is exploratory.** The corpus the cut was chosen on has no test
scoring, so a roster entry has four seeds a rung, fewer than the five the PRD asks of a
published number: the label follows from the count. The entry says so, and the dry run
reports every cell of the main results with fewer than five seeds; on the tag those are
the six of this scenario and no other. The import still declares the entries' first
benchmarking conditions (six, one a roster entry and rung), which are those of their
case-level entries.

**Scoring again.** The root-cause scoring program has a call for it since 2026-12-09,
`score_service_graphs`: the benchmark's service-graph scorer on each case's graph, at the
cut the score file states. It gives each case's numbers and their mean, and `re-scoring`
compares those with the same fields of the landed file; the topology's row is no run of
the method and waits for the reference records, like the rows of a per-trace file that are
no run of the arm. A host scores a graph again where it holds the labelled cases, the
deployed services, and the service view with its alphabet.

**On the tag, 2026-12-09,** on the laptop, with the root-cause truth of all 25 corpora held
for the case level, the per-trace truth of rung xs, and the service view of rungs xs, s and
m (linked from the structure corpora of the same dataset instances, each file checked
against the hash the corpus manifest states): all 24 are written and all 24 land, so 2,019
entries land in all. `not walked` is 0 of 2,829 and `timing` 0 of 2,829: every one of the 24
freezes is later than the start of its entry's test read and earlier than its score step.
`shared reads` is 0 of 224 (the 200 per-sequence entries and these 24). `re-scoring` is 0 of
799: the 775 of before, and the 24 graph files, each scored again in the root-cause scoring
environment and giving its landed numbers exactly. Six more first benchmarking conditions
are declared, 234 in all; `benchmarking conditions` is 0 of 234, `one conditions` 0 of 405
and `digest` 0 of 2,019. 1,846 landed score files are listed as not imported: 1,840 under
the first per-sequence rule and the 6 validation scorings. The counts that are not zero are
the ones of before, for the same reasons (`inventory` 1,620 of 4,549, `landing` 810,
`closure` 1,620: the TRACE family's files of rungs m, l and xl are not staged on the
laptop; `re-runs` 40 of 40: no structure truth held).

An entry is 18 kB and names 48 source files.

## Not written yet

Reference rows and broadcast rows: their representation is accepted, and their record is
not built.

One check is not built for the root-cause families: the earlier root-cause tables are not
read, so `table parity` covers the structure entries only, and the dry run says so and does
not pass.

**What the earlier root-cause tables are, and what was measured for the check
(2026-12-09).** Seven table folders, written by two commands. A row is no per-seed number:
it is one pooled table over the cases of a rung's five corpora, made from their score files
by the benchmark's own pooling (the cases concatenated, one bootstrap), or by the lab's
counterpart of it for the two methods that rank each case several times. Each folder holds
a summary of its rows, one pooled file a row and rung, and one a row across its rungs; the
case-level summaries also hold a row for each service graph, the mean over the cases of the
four test seeds. An entry carries its score file, so a row can be made again from five
entries, with no truth and no prediction.

The root-cause scoring program has the calls for it since 2026-12-09 (`pool_rca`,
`pool_run_averaged`, `pool_rca_trace`, `pool_service_graphs`): they must run in the
scenario's scoring environment, since the landed numbers were made under its interpreter.
Measured with the writer's entries and those calls, over all seven folders:

- every file a table's record names has the hash the record states (646 files);
- every case-level row comes back bit for bit: 236 rows, the 21 of the two lab-pooled
  methods among them, each matched to its five entries by what the row states (the arm,
  the rung, and the series or the reading and subtraction). A row of the first two
  sample-graph arms' unsuffixed series states the reading `hop1`, and is matched to the
  `hop1` entries;
- every pooled file of the three case-level folders is given back by content, the files
  across rungs included (299 files), so a file is tied to entries by what it holds and not
  by its name;
- the 14 service-graph rows come back (the cut, the count of cases and the four means);
- every per-trace row that is a run of an arm comes back: 95 rows, and 34 files across
  rungs. The other 204 pooled files of the four per-trace folders are rows that are no run
  of an arm (the broadcast rows and the reference rows), and wait for the reference
  records;
- six groups of case-level entries are in no table: `control/rule`, `rca/baro` and
  `rca/rcd` at rungs l and xl, which no earlier case-level table reads.

A table's registered hypotheses and their verdicts are in its summary too. They are no
number of an entry and are not read.

The check itself (the rows and files above, counted by the dry run) is not built.
