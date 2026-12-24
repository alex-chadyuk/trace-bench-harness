# Five scenarios

**Ruled.** On 2026-12-06 the owner ruled that the two scenarios and their scored-object axes
become five scenarios, so that the scenario coordinate alone says which truth and which
scorer a result is for, and asked for the names and for how one test read lands in two
scenarios before anything was built. The proposal was made that day, with what was measured
for it on the imported tag. On 2026-12-07 the owner ruled on its four choices: the names
below; the scope of the per-sequence scenario, which is the opposite of what was proposed;
the floors' per-sequence target; and the form of a shared read, as proposed. On 2026-12-08
the owner deprecated the first per-sequence truth rule, confirmed when the second rule's
code is ported, and accepted the check `shared reads` as it is built. This document is the
proposal as ruled. What is built of it is said at the end.

The ruling of 2026-12-06 replaced a question that was open: a sample-graph arm of root cause
has a target per fault case and a target per failed trace at different trace selections, and
one entry could not hold both under the rule of one set of benchmarking conditions per entry
and block. With five scenarios each of those arms has one set per block in each scenario.

## The five names

| Scenario | In words | The truth a result is scored against | The scoring call | Score command of the earlier harness | Landed score files |
|---|---|---|---|---|---|
| `structure-population` | structure discovery at the type level | the corpus's scoring target for the grain: one graph over event types | the benchmark's corpus scorer, on the cut file and on the ranking file | `annotate` | 3,440 |
| `structure-sequence` | structure discovery per sequence | for each sampled test sequence, the edges among its own positions, by the counterfactual replay (below) | per-sequence scoring: lab code on the benchmark's primitives | `seqscore`, `floorseq` | 2,040, of which 200 are the scenario's |
| `rootcause-case` | root-cause ranking per fault case | the labelled root cause of each case | the benchmark's ranking scorer; the run-averaged call for a method that ranks a case several times | `score-rca` | 735 |
| `rootcause-trace` | root-cause ranking per failed trace | the labelled root cause, for every failed trace of a case | the benchmark's per-trace scorer | `score-trace` | 150 |
| `rootcause-servicegraph` | the service graph a root-cause method learns | the deployment's call topology, coarsened to services | the graph-axis scorer | `graph-axis` | 30 |

The five counts of landed files add up to the 6,395 landed score files of the tag.

**Lab code in the scoring programs (owner's ruling, 2026-12-23).** Two kinds of score
have no scoring function of their own in the benchmark: a per-sequence score, and the
run-averaged score of a root-cause method that ranks a case several times (RCD and
CausalRCA). The owner accepted them as built: they stay lab code in the scoring programs,
run in the scoring environment on the benchmark's primitives, and each score names the
call that produced it. The alternative, moving both into the benchmark at its next
release, is not taken. The PRD's sentence on reimplemented metrics had no words for the
two; they were proposed, and the owner approved them as proposed and applied them the
same day.

**The names are the owner's** (2026-12-07). The proposal's were `structure-type` and
`rootcause-graph` for the first and the last; `structure-population` says that the truth is
one graph for the whole corpus, and `rootcause-servicegraph` says which graph. The scored
objects inside a scenario keep the words this harness and its PRD already use (`type-level`,
`type-level-ranking`, `per-sequence`, `case-level`, `per-trace`, `graph`).

**Where a scenario's name is written:** the first coordinate of an entry; the first folder
of an entry's path and of a declaration's path in the record; a key of `programs` and of
`scenario_environments` in `benchmarks/pins.toml`; the name of a module of `scenarios/`.
Nothing had landed when the names were given, so no address moved.

**A scenario's module.** A module of `scenarios/` says what a method process writes for a
scenario and how each file is scored, so it is written with the first adapter of that
scenario. `structure-population` has one. The other four have landed results of the earlier
harness and no adapter yet: the pin table names their scoring programs and environments, the
import writes their entries, and `tbh score --scenario` reaches their calls.

**What does not multiply.**

- *Scoring programs:* two files, as today. A program holds the calls of every scenario of
  its family, and the pin table names it once per scenario.
- *Scoring environments:* two. The three root-cause scenarios are scored in the one on
  Python 3.12 and the two structure scenarios in the version's own, on 3.11: every landed
  score of each was computed under that interpreter (1,720 `annotate`, 1,590 `seqscore` and
  450 `floorseq` records under 3.11; 735, 150 and 30 root-cause score records under 3.12).
- *The export:* one per corpus. It is a step of a corpus, and the three root-cause scenarios
  read the same case folders.
- *The import's trees:* two. `structure` and `rootcause` stay the names of the earlier
  harness's two result trees in the import's source and in the keys of its classification.
  A tree says where a record was found, a scenario what a result is scored against, so the
  classification keeps its bytes.

## What stays inside one scenario

A scenario is one truth and one scorer. Two things that are several files or several rows
stay one entry, because both hold:

- **`structure-population` keeps two scored files,** the cut prediction and the uncut ranking.
  They are one read's output, scored by one function against one target, and the axes read
  from the ranking are columns of the same table.
- **`rootcause-trace` keeps the readings of one score file.** One run of an arm ranks every
  failed trace under every reading and one score file holds them as rows: carried in one
  entry, as ruled, with the target reading's row as the entry's number.

A reference record (the rows the scorer computes with no prediction, accepted on 2026-12-06)
is then kept by scenario: its scored object and its scenario are one thing.

## The per-sequence scenario is the counterfactual replay alone

Two truths were scored per sequence at the tag, and a score file says which by a field of
its own, `rule`.

| | Score files | `rule` in the score file | What a position pair's truth is |
|---|---|---|---|
| First rule | 1,840 | not stated | the cause's recorded parent is the effect |
| Second rule | 200 | `forced-ok-counterfactual` | forcing the cause's outcome to OK, in a replay of the request by the benchmark's own engine, changes the effect's outcome |

**Owner's ruling, 2026-12-07.** No result scored under the first rule is imported, and this
harness carries no code that implements that rule. `structure-sequence` is the second rule:
only its results are imported, and only it is ported when this harness gains per-sequence
truth and scoring of its own. The proposal had it the other way round (the first rule as the
scenario, the 200 listed as not imported).

**Owner's ruling, 2026-12-08: the first rule is deprecated, and no trace of it is
imported.** Until then a score file was carried whole, and the score file of TRACE's main
cell under the second rule holds ten counts its score run copied from the truth-building
run (`truth_counts`), three of them counted under the first rule: `candidates_landed`,
`sequences_with_candidates_landed` and `truth_directed_landed`. The ruling replaces "a
score file is carried whole" with selective named deprecation: an entry carries its score
file except for the fields the import names as deprecated; each field taken out is listed
by name, with the reason, in the entry's unscored block; and the entry still states the
hash of the file as it landed. The three counts are the fields named. The truth-building
record's own counts, and its block that compares the two truths, stay out of an entry as
before ([the import](import.md), *Structure per sequence*).

What that leaves, measured on the tag on 2026-12-07:

- **The harness held no code of the first rule.** A per-sequence score was never an entry;
  it was listed as not imported under one reason. The dry run now lists the 1,840 under the
  ruling, by the score file's own field, and a score file that states a rule the import
  does not know is counted by `closure`.
- **The 200 are of three roster entries, on all 25 corpora, at both grains.** 50 of
  TRACE's main cell (`trace/core/shipped/frozen`); 100 of the two floors, each
  laid over that cell's read on every candidate pair (the row `broadcast`); 50 of the bigram
  floor on neighbouring positions only (the row `adjacent`).
- **The truth is built from a read.** A truth-building run of the earlier harness (50
  records: one a corpus and grain) replayed the requests of the sequences that the main
  cell's test read sampled, and wrote a truth file that the score runs name. It reads the
  corpus's oracle tables and its instantiation, so it runs on a truth-holding host only.

**The floors' target (owner's ruling, 2026-12-07).** A floor has no per-sequence read of its
own: its type-level prediction, from its own test read, is laid over the position pairs of a
reference arm's read. Under the second rule both floors were laid over
`trace/core/shipped/frozen` alone, so no choice of reference arm is left: "reference" names the role of the arm a
floor is laid over, and that arm is TRACE's. The bigram floor's
target row is `broadcast`; the topology floor has that row only. The bigram floor's
`adjacent` row is the same roster entry at other conditions: in the record, in no
comparison table.

**Not ported yet.** The import needs no scorer for
these entries: the earlier harness saved no per-sequence prediction, so each entry says
`held: false` and is not scored again, as the PRD already has it. The rule itself is about
two thousand lines of the earlier harness in five modules (the forced replay, the truth
builder, the truth's reader, the per-sequence scorer, the floors' broadcast), and the first
rule sits in two of them beside the second. The benchmark publishes sample-level truth
decided by a replay, so the truth builder may not have to come at all; whether the published
files are the truth files these 200 scores name is not checked. What is ported is ported
with the first adapter that writes per-sequence predictions, as calls of the structure
scoring program, and then nothing of the first rule comes with it. That timing was the
agent's reading of the ruling; the owner confirmed it on 2026-12-08: only the second rule
is ported, and the port is not wanted sooner.

## One read, two entries

**Accepted as proposed (owner's ruling, 2026-12-07).**

### What the tag holds

Measured over every per-sequence score record of the tag on 2026-12-06.

| | Records | What they name |
|---|---|---|
| TRACE and its baselines (`seqscore`) | 1,590 | In 1,560 the folder of the test read is the one their cell's type-level score names. In 30 only the last folder name is the same: those read a copy of the read |
| Floors (`floorseq`) | 450 | No read of their own: the record names the floor's own test read, and the read and the cell of the reference arm it was laid over |

Measured again with the writer on 2026-12-07: none of the 50 second-rule score runs of
TRACE names a folder that a run of the corpus recorded writing to. All 50 read a
copy (the 30 above under one folder name, the other 20 under the name their cell's
type-level score also names). A folder's name is no link, so all 50 are tied by what a read
itself names: the one test read of the corpus whose cut arguments name the cell, the form
already ruled for a type-level score that read a copy; and the score file states the hash
of the model, which must be the one that read states. The floors' 150 are tied by a tracked
path (their own test read's record) and by folders that runs recorded writing to (the
reference's score, the truth).

In root cause the two rankings of a sample-graph arm are two reads already: the case-level
rank step and the per-trace rank step are different commands at different trace selections.
The service-graph scoring shares its rank run with the case-level ranking (measured on
2026-12-08): its score record states the hash of the case-level score record of its series,
which wrote the learned graph it scores.

### The form

1. **An entry is in exactly one scenario.** A roster entry keeps its name in every scenario
   it has results in, and its entries there differ in the scenario coordinate alone.

2. **A read is a step, and two entries may state the same step.** A test read that feeds two
   scenarios is the test read of two entries. Each states it in full and in the same words:
   its times, its place, its hashes, and the training and validation steps behind it. An
   entry therefore still reads alone, which the record requires, and neither entry is the
   owner of the read.

3. **What ties the two is the read as it was recorded, never a folder's name.** In format 0:
   the read's own run record, by path and hash among each entry's sources, reached from each
   score by a link the earlier harness recorded. In format 1: the hash of the read's step
   manifest, which both entries embed.

4. **One read, one conditions.** A method process is given one settings file, so the two
   entries of a read are at one set of conditions and sit under one digest. Benchmarking
   conditions are still declared per scenario and block, one chain each.

5. **A new check, `shared reads`.** Entries that state the same test read must be in
   different scenarios, name one roster entry, one benchmark version, one corpus and one
   split, and sit under one conditions digest, but for a setting their scenario adds (6).
   The dry run counts every pair that does not.

6. **A floor per sequence has two reads, and settings of its own.** Its entry states the
   floor's test read and, as a second read step, the read of the arm it was laid over, as a
   root-cause entry states the export it read. The row it was laid over changes the number,
   so it is a setting of the entry in this scenario, and the target is the ruled one above.

7. **The freeze is the entry's own, and may be the same file.** At the tag a per-sequence
   score of a frozen cell was cut at the value its cell's freeze chose on the type-level
   validation scoring. Its entry states that freeze, and its unscored block says which
   scenario the value was chosen in. A cell cut by the algorithm's own rule has no cut
   value, as today.

8. **Per-sequence predictions are not held.** The earlier harness saved none, so each such
   entry says `held: false` with that reason, and is not scored again: the PRD already puts
   per-sequence numbers outside exact re-scoring.

9. **A shared read's spend is stated in both entries and summed in neither.** A table is of
   one scenario; nothing adds spend across scenarios.

10. **At version 1** an adapter's entry declares the scenarios it writes predictions for,
    one run of its program writes them all, and the truth host runs one score step per
    scenario and lands one entry per scenario. A plan then covers the scenarios of a read,
    and its selection rule names the scenario whose validation metric chooses. That is a
    change to the plan and the chain, to be designed when the first adapter that needs it
    is built; nothing of it is needed for the import.

Broadcast rows of root cause do not change: a published arm's case ranking applied to every
failed trace has no score file of its own, so it is no entry at version 0 and is listed in
the per-trace reference record under the entry it belongs to, as accepted.

## What it asks of the PRD

The PRD's frozen sections are the owner's, and none is edited here. The sentences this
touches, by section: the coordinates line and the scoring-program paragraph (Interface);
the adapter contract's sentences on the prediction format and on per-sequence predictions
(Interface); the definition of per-sequence truth, which is the counterfactual replay alone
since 2026-12-07; the comparison tables (Output 2: one table per scenario, and the columns of
"structure discovery" and "root-cause ranking"); the goal that names two scenarios (Goals);
the rule that numbers of different objects never share a column, and its acceptance
scenario (Non-Negotiable 6, scenario 20); the per-sequence exception to the harness's cut
(Behavior); and acceptance scenarios 3 and 4, which put per-sequence numbers outside exact
re-scoring and name one roster entry per scenario for the fresh run.

## What is built

- **The names** (2026-12-07): `scenarios/structure_population.py`; five keys in `programs`
  of `benchmarks/pins.toml`, and the three root-cause scenarios in `scenario_environments`,
  naming one environment; `tbh bench env build --scenario` and `tbh score --scenario` take
  the five names.
- **The import** takes an entry's scenario from its score command. Its two trees keep the
  names `structure` and `rootcause` in the import's source and in the keys of its
  classification, which keeps its bytes: a tree says where a record was found. A landed
  cell is an entry of `structure-population`; a root-cause configuration is one of
  `rootcause-case`, `-trace` or `-servicegraph` by the axis of the targets table.
- **The first rule's 1,840 score files** are listed as not imported under the ruling, and
  since 2026-12-08 the three counts under that rule are taken out of the 50 score files of
  TRACE's main cell that held them. Since 2026-12-09 that rule's counter `n_links_lost` is
  taken out of all 200 carried per-sequence scores too. The check `deprecated fields` holds
  that no entry carries one.
- **The 200 entries of `structure-sequence`,** each built on the walk of its cell's
  type-level entry, with the checks `shared reads` and `table parity per sequence`
  ([the import](import.md), *Structure per sequence*). `row` is classified a setting.

**How `shared reads` reads the accepted form.** The proposal said that entries which state
the same test read must be in different scenarios and name one roster entry. At the tag one
read writes several cells (two cuts of an arm; both floors), so several roster entries of
one scenario state one read, and a floor has two per-sequence entries on one read, one a
row. The check is therefore asked of each entry that shares a read: it must have exactly
one entry of the other scenario, of its roster entry, benchmark version, corpus and split,
that states the same read as recorded, at its conditions but for the settings its scenario
adds, and with every step but the score in the same words. That wording was the agent's;
the owner accepted the check as built on 2026-12-08.

- **The 150 entries of `rootcause-trace`** (2026-12-08): the seven sample-graph arms and the
  earliest-error control, each carrying its per-trace score file and naming the row of its
  target reading; and a call of the root-cause scoring program that scores a per-trace
  ranking again ([root cause](import-root-cause.md), *The entries: the arms that read
  traces, per failed trace*).

- **The 24 entries of `rootcause-servicegraph`** (2026-12-09): the test scorings of
  CausalRCA's service graph, each built on the case-level entry of its series, with which
  it shares its test read; a freeze held to be earlier than the score step that applied
  its cut; and a call of the root-cause scoring program that scores the graphs again
  ([root cause](import-root-cause.md), *The entries: the service graph of CausalRCA*).

Not built: reference records and benchmarking-condition chains under the new names beyond
what the dry run declares; the port of the second rule.
