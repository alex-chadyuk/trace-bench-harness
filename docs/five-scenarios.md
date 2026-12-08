# Five scenarios: the proposal

**Proposed, not ruled, and not built.** On 2026-12-06 the owner ruled that the two scenarios
and their scored-object axes become five scenarios, so that the scenario coordinate alone
says which truth and which scorer a result is for. Before anything is built the owner asked
for two things: the five names, and how one test read lands in two scenarios. This is that
proposal, with what was measured for it on the imported tag on 2026-12-06 and the choices
that are left to the owner.

The ruling replaces a question that was open: a sample-graph arm of root cause has a target
per fault case and a target per failed trace at different trace selections, and one entry
could not hold both under the rule of one set of benchmarking conditions per entry and
block. With five scenarios each of those arms has one set per block in each scenario.

## The five names

| Scenario | In words | The truth a result is scored against | The scoring call | Score command of the earlier harness | Landed score files |
|---|---|---|---|---|---|
| `structure-type` | structure discovery at the type level | the corpus's scoring target for the grain: one graph over event types | the benchmark's corpus scorer, on the cut file and on the ranking file | `annotate` | 3,440 |
| `structure-sequence` | structure discovery per sequence | for each sampled test sequence, the edges among its own positions | per-sequence scoring: lab code on the benchmark's primitives | `seqscore`, `floorseq` | 2,040 |
| `rootcause-case` | root-cause ranking per fault case | the labelled root cause of each case | the benchmark's ranking scorer; the run-averaged call for a method that ranks a case several times | `score-rca` | 735 |
| `rootcause-trace` | root-cause ranking per failed trace | the labelled root cause, for every failed trace of a case | the benchmark's per-trace scorer | `score-trace` | 150 |
| `rootcause-graph` | the service graph a root-cause method learns | the deployment's call topology, coarsened to services | the graph-axis scorer | `graph-axis` | 30 |

The five counts add up to the 6,395 landed score files of the tag.

**The rule of the names** is `<task>-<what one truth is stated for>`: a graph over types, a
sequence, a case, a trace, a graph of services. The second words are the ones this harness
and its PRD already use for scored objects (`type-level`, `per-sequence`, `case-level`,
`per-trace`, `graph`), shortened to a noun.

**The other candidate** for the first two is `structure-population` and `structure-sample`,
after the benchmark's own name for its published per-sequence truth ("sample-level truth").
The first pair is proposed because "type-level" and "per-sequence" are the words of the PRD
and the glossary throughout, and a second vocabulary for one thing would have to be
explained in every table.

**Where a scenario's name is written:** the first coordinate of an entry; the first folder
of an entry's path and of a declaration's path in the record; a key of `programs` and of
`scenario_environments` in `benchmarks/pins.toml`; the name of a module of `scenarios/`.
Nothing has landed, so no address moves.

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

- **`structure-type` keeps two scored files,** the cut prediction and the uncut ranking.
  They are one read's output, scored by one function against one target, and the axes read
  from the ranking are columns of the same table.
- **`rootcause-trace` keeps the readings of one score file.** One run of an arm ranks every
  failed trace under every reading and one score file holds them as rows: carried whole, as
  ruled, with the target reading's row as the entry's number.

A reference record (the rows the scorer computes with no prediction, accepted on 2026-12-06)
is then kept by scenario: its scored object and its scenario are one thing.

## One read, two entries

### What the tag holds

Measured over every per-sequence score record of the tag.

| | Records | What they name |
|---|---|---|
| Reference method and its baselines (`seqscore`) | 1,590 | In 1,560 the folder of the test read is the one their cell's type-level score names. In 30 only the last folder name is the same: those read a copy of the read |
| Floors (`floorseq`) | 450 | No read of their own: the floor's type-level prediction, from its own test read, is laid over the position pairs of the read of a reference arm, which the record names |

Three further facts decide the form.

1. **Every one of the 1,540 cells of the reference family has exactly one per-sequence score
   under the first truth rule,** beside its type-level score, from the same test read.
2. **A floor cell has several per-sequence scores.** 100 floor cells hold 3 or 6 of them:
   one for each reference arm it was laid over (two arms), each row (every candidate pair,
   or neighbouring positions only for the bigram floor), and each truth rule.
3. **Two truths were scored per sequence.** 1,840 score files are scored against the first
   rule (a position pair is truth when the cause's recorded parent is the effect). 200 are
   scored against a second one, which the earlier harness built with a command of its own by
   replaying requests: 50 of the reference family (two cells a corpus) and 150 of the floors.
   The 30 records above that match by folder name only are among those 50.

In root cause the two rankings of a sample-graph arm are two reads already: the case-level
rank step and the per-trace rank step are different commands at different trace selections.
Whether the graph axis shares its read with the case-level ranking is not measured yet.

### Proposed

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
   manifest, which both entries embed. The 30 records that match by folder name only have no
   such link as measured; they need one by hash, or are listed as not imported.

4. **One read, one conditions.** A method process is given one settings file, so the two
   entries of a read are at one set of conditions and sit under one digest. Benchmarking
   conditions are still declared per scenario and block, one chain each.

5. **A new check, `shared reads`.** Entries that state the same test read must be in
   different scenarios, name one roster entry, one benchmark version, one corpus and one
   split, and sit under one conditions digest, but for a setting their scenario adds (6).
   The dry run counts every pair that does not.

6. **A floor per sequence has two reads, and settings of its own.** Its entry states the
   floor's test read and, as a second read step, the read of the arm it was laid over, as a
   root-cause entry states the export it read. Which arm and which row it was laid over
   change the number, so they are settings of the entry in this scenario. A floor then has
   several landed configurations per block, and needs a target as the root-cause arms did.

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

## Choices that are the owner's

1. **The names:** `structure-type` and `structure-sequence`, or `structure-population` and
   `structure-sample`; and the three of root cause.
2. **The second per-sequence truth (200 score files).** One scenario has one truth. Either
   `structure-sequence` is the first rule and the 200 are listed as not imported, with the
   reason that they are scored against a truth the earlier harness built with a command this
   harness does not carry; or the second truth is a sixth scenario. Proposed: the first. No
   result of this harness could be scored against that truth again, so a scenario for it
   could never gain an entry.
3. **A floor's target per sequence:** which reference arm and which row are its
   benchmarking conditions, of the 2 (topology) or 4 (bigram) configurations a floor landed
   per block under the first rule. To be proposed from the earlier plan, as the root-cause
   targets were, once the form above is ruled.
4. **The form itself:** one read stated by two entries, tied by the recorded read and held
   by the `shared reads` check.

## What it asks of the PRD

The PRD's frozen sections are the owner's, and none is edited here. The sentences this
touches, by section: the coordinates line and the scoring-program paragraph (Interface);
the adapter contract's sentences on the prediction format and on per-sequence predictions
(Interface); the comparison tables (Output 2: one table per scenario, and the columns of
"structure discovery" and "root-cause ranking"); the goal that names two scenarios (Goals);
the rule that numbers of different objects never share a column, and its acceptance
scenario (Non-Negotiable 6, scenario 20); the per-sequence exception to the harness's cut
(Behavior); and acceptance scenarios 3 and 4, which put per-sequence numbers outside exact
re-scoring and name one roster entry per scenario for the fresh run.

## What it changes in the harness, when built

- `scenarios/`: five modules for two; `structure`'s two scored objects stay in
  `structure-type`.
- `benchmarks/pins.toml`: five keys in `programs`; the three root-cause scenarios in
  `scenario_environments`.
- The import: the scenario of an entry comes from its score command, not from its tree; the
  per-sequence scores become entries (1,540 of the reference family, and the floors' at
  their settings) where they are listed as not imported today; the targets table is keyed
  by scenario where it is keyed by axis.
- The record: reference records and benchmarking-condition chains under the scenario's
  name. The export manifests stay under one name for the three root-cause scenarios.
- Fixtures and tests that name `structure` or `rootcause` as a scenario.
