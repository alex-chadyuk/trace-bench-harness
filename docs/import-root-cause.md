# Root cause: the target configuration of version 0

**Ruled by the owner on 2026-12-05, as proposed.** The owner asked for the root-cause
methods' code and the earlier harness to be analysed, and for the target configuration of
version 0 to be identified and proposed. This is that account, and its proposal is now the
ruling, with the proposed answer to each of the three choices that were the owner's. The
short form is the last ruled `[[review]]` item of
`imports/predecessor-2026-11-14/classification.toml`. The roster and the targets are now a
tracked table, checked against the tag (below, *The targets table*). Nothing of the
root-cause scenario is imported yet: its entry writer comes next, and three things it needs
are proposed at the end of this document for the owner to rule on.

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
| `reading` | `hop1`, `hop0`, `source` | The rule that turns a trace's sample graph into a ranking of services. `hop1`: services upstream of a failed position. `hop0`: the same, with the failed position's own service. `source`: only failed positions with no failed parent | The seven arms that read the reference method's sample graph |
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
2. **A reading is not a property of the reference method.** It is a rule applied to the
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
| The seven sample-graph arms | The reference method's probe on each selected trace, then a reading | `reading`, `subtract`, `phase`, `select`, `cap`, `axis`: all written for the earlier harness |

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
For each entry it gives the arm's folder and, on each axis the arm landed on, every landed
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

## Proposed for what the ruling left open

The ruling left three things to the roster and the writer. The table above does not decide
them. Each is proposed here, with what was measured on the tag on 2026-12-05; none is built.

**1. A per-trace entry and the readings one score file holds.** On the case axis each reading
has a ranking and a score file of its own, so each is an entry. Per trace it is otherwise:
one run of an arm ranks every failed trace under every reading, and one score file holds the
readings as rows (`rca/<arm>/hop0`, `/hop1`, and `/source` for the five context arms).
Proposed: **one per-trace entry per roster entry, at the target's conditions.** Its score is
the score file, carried whole, as every imported score is. Its number in a table is the row
of the target reading, `hop0`, which 95 of the 125 score records of the seven arms name as
primary (the other 30, of the first two arms, name none). The rows of the other readings are
in the carried file and are no entries: nothing was scored separately for them, and a score
file in two entries is what `closure` counts as a fault.

**2. Rows that are no run of their arm.** 125 of the 150 per-trace score files (every one of
the seven sample-graph arms) hold, beside the arm's own rows, rows the scoring step computed
there. The ruling's account named the first kind; the second was found when the table was
written.

- *Broadcast rows* (1,110): a published arm's case ranking applied to every failed trace of
  the case, `broadcast/<arm>`: ten rows a file where all are there, for seven published
  arms, the two CausalRCA series and the rule control.
- *Rows with no arm folder at all* (625): `control/trace-callees` (two readings),
  `control/trace-random` and `floor/trace-topology` (two readings). Each row says what it
  was computed from (`callees`, `random`, `topology`); none has a ranking, a rank record or a
  score file of its own.

Proposed: **neither kind is an entry at version 0.** They are carried inside the per-trace
entries of the seven arms, whose score files hold them, and each such entry's unscored block
lists the row names it carries. The roster gains no entry for them now. At version 1 a
case-level entry's per-trace number is a scoring call on its own ranking, and the two
controls and the floor are entries only if the owner wants them on the roster: that is a
question of the root-cause adapters (M7 and M12), not of the import.

**3. The graph axis of CausalRCA.** For each series and rung the cut was chosen once, on the
validation split of seed 0 over 15 candidate values, written to a freeze file of its own,
and read on the test split of seeds 1 to 4. Proposed: **a graph-axis entry for each of the
four test seeds,** with that freeze; seed 0's score file is a validation scoring, a step of
the freeze, and is listed as not imported with that reason. A cell of four seeds is
exploratory by the PRD's own rule (five to publish) and says so: the graph axis of version
0 then has no headline row, which is what the earlier harness landed. The entry's unscored
block names the corpus the cut was chosen on, since format 0's freeze has no field for a
validation step on another corpus.
