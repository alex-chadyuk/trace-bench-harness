# The import of the earlier harness's results

The lab's earlier harness lives in another repository. The results it had landed when the
benchmark paper was submitted are imported into this record as entries at adapter version 0,
in entry format 0 ([the results record](record.md)). Version 0 is never run by this harness:
it is defined by the import, and its settings are exactly the ones the imported results
carry, under the earlier names.

`imports/predecessor-2026-11-14/` holds what defines the import:

- `source.toml`: the repository, the one commit that is read, where its two result trees sit,
  and which folders of each are read: the main results, the freezes, the four study families
  and the earlier harness's own tables. The import reads tracked files of that commit and
  nothing else.
- `not-imported.json`: every landed score file of the tag that is in no entry, by reason.
  It is written with the entries, by the command that proposes the import (*Proposing the
  entries*).
- `classification.toml`: what each argument of the earlier harness is to this one. The owner
  ruled on it twice on 2026-12-04 and on every row left open since on 2026-12-05. No
  question is open.

## The classification

The earlier harness recorded every run as a command with its arguments. The classification
gives each argument of each command one class:

| Class | What becomes of it |
|---|---|
| `setting` | Kept, under its earlier name, in an entry's conditions |
| `chosen` | Kept, under its earlier name, among the freeze's chosen values |
| `cut`, `freeze` | Kept in the entry's freeze |
| `coordinate`, `grain`, `entry` | Say where the entry sits: its corpus, its grain, its roster entry |
| `fixed` | A fact of version 0: it changes the result and has one value in every record of its command. The table states the value. It is in no entry's conditions; an entry that depends on it names it in its unscored block |
| `place` | Where a step ran |
| `provenance` | Names an earlier record; carried as a source record where that file is tracked |
| `sweep`, `scoring` | Not carried by an entry |
| `mechanics` | Dropped: folders, interpreters, devices, workers, profiles |

The table decides what version 0 calls a setting. With the written form of conditions and
the schema of format 0, it fixes the address of every imported entry for good, so the import
fails closed. It stops, naming the fault, at:

- an argument found in the tag's records that the table does not classify;
- a row of the table that no record matches;
- a value that would be kept in an entry and reads as a path or holds a private identifier;
- a record whose value of a `fixed` argument is not the one the table states, or that does
  not carry the argument.

The table's review items (`[[review]]`) say what a reading of the earlier source found, then
either what the owner ruled or the question still open with what is proposed for it.
`tbh import classify` prints how many are ruled and how many open.

## Checking it against the tag

The tools need a local clone of the earlier harness's repository that holds the commit.

```
tbh import export   --root . --name predecessor-2026-11-14 --tree <new folder> --clone <clone>
tbh import index    --root . --name predecessor-2026-11-14 --tree <folder> --out <index.json>
tbh import classify --root . --name predecessor-2026-11-14 --tree <folder>
tbh import targets  --root . --name predecessor-2026-11-14 --tree <folder>
```

`export` writes the commit's tracked result files to a folder, with `git archive`: the
clone's working tree, with its untracked run folders, is not read. `index` lists every run
record by command and argument; the index holds local paths among the earlier arguments'
values, so it is written outside the repository and never tracked. `classify` checks the
table against the tag and prints how many arguments fall in each class. `targets` checks
the root-cause roster and its target configurations against the tag (below, *Root cause*).

At the tag there are 8,256 run records of 32 commands, with 386 pairs of command and
argument under 145 distinct names. The draft classifies all of them.

## Version 0, as the import defines it

Version 0 of an adapter is never run. Its settings are the ones the imported results carry,
and the rules below go with them. Each was read from the earlier harness's source and plans
at the imported commit, and each is the owner's ruling, of 2026-12-04 or of 2026-12-05.

- **The seed is a coordinate, not a setting.** `seed` is one name with three meanings there.
  In the freeze and fetch commands it is the corpus's seed. In the floors and the external
  methods it is the seed of a uniform sample that no landed run used. In the training, sweep
  and probe commands of TRACE it is the run's random seed: the model's
  initial weights, the order of batches and the particle sampling all follow it, and the
  earlier plans fix it to the corpus's seed (it equals it in every record). So the five
  seeds of a cell share their conditions, and the rule of version 0 is *the run's random
  seed is its corpus's seed*. Two external methods carry a fixed seed of their own among
  their arguments instead. This harness tells every method program its corpus's seed, as it
  tells it the grain and the split ([the barrier](barrier.md), *An adapter*); a version 1
  adapter therefore declares no `seed` setting, and its list of settings is version 0's.
- **The grain is the grain of the test read.** In every command of the earlier harness
  `grain` names, with `ordering`, the view of the corpus the command opens. An entry's
  conditions hold the grain its test read was made at, and the validation read must have
  been made at the same one: the grain is never a setting that differs on validation.
- **The sequence model is trained on the session view.** The earlier harness trains one
  sequence model per corpus and every roster entry that reads it does so at both grains: all
  35 `prepare` and all 35 `pretrain` records say `grain = session`, in the main results and
  in the start-view family. The training view's ordering is the entry's own `ordering`. So
  for those two commands the argument is no entry's grain. It is classified `fixed`: the
  table states `session`, `tbh import classify` stops at a record that holds anything else,
  and an entry that reads the model names its training view in its unscored block. It is in
  no entry's conditions and moves no address. At version 1, `--grain` is the grain of the
  view a step is given: the entry's grain for a read, and for the training of a shared model
  the grain of the view its adapter declares, which changes only with the adapter's version.
- **`num_sequences` is the test read's value.** From rung s up the earlier harness chose a
  cut on half the sample its test read then used: 10,000 against 20,000 sequences at the
  request grain, 5,000 against 10,000 at the session grain. An entry's conditions hold the
  test read's value. Its freeze holds the validation read's value, as `validation_settings`:
  every setting whose value at the validation read was another one, and nothing where the
  two reads agree. The table lists the settings that may differ so (`[validation]`); a
  difference in any other setting keeps the import from passing.
- **`noise` names the entry.** It is not chosen on validation: the earlier harness derives it
  from the entry's path.
- **`guidance` follows from `context`.** A sweep took a cap, 3 in every record, and each cell
  used the smaller of the cap and its context. The freeze's chosen values keep `guidance` as
  the earlier freeze recorded it; the cap is stated here and is carried by no entry.
- **`context`, `particles` and an external method's `settings` are the chosen values.** An
  external method searched one value, and what that number means differs by method: the
  earlier read records it as `setting_name`, which the entry carries in its unscored block.
- **An external method's arguments are one list, as given.** `method_args` is kept as the
  list of `name=value` strings the earlier plan passed, `device=auto` included. The list is
  not the whole configuration: each method's runner filled what it leaves out from defaults
  in its own code. The description of each method's version 0 names those items with their
  values when its family is written, and each entry carries its fits' own filled lists in
  its unscored block. A version 1 adapter of such a method declares every item, with no
  default, and no device item.
- **The 20 training arguments are settings** of every roster entry that reads TRACE's
  sequence model. A floor or an external method reads no model and carries none.
- **`shapley_sequences` is a setting and never a condition.** The Shapley probe has a sample
  of its own, the same at validation and at test; the earlier sweep records it under this
  name and the probe's test read as `num_sequences`.
- **`cells_sequences` is a setting.** A cell with TRACE's own cut is cut from
  the stored per-sequence matrices, so the number of sequences stored changes its result.
- **Score-side arguments are not carried.** What a landed score depends on is stated by the
  score's own output, which an entry holds: whole, but for a field the import names as
  deprecated (below, *Structure per sequence*).

`entropy_order` (the order of a diagnostic that no result reads), `prior_rung_record` (the
earlier staging gate) and `per_lag_files` (how many per-lag diagnostic files a step wrote)
are not settings and are dropped.

## Root cause

Under one arm the earlier harness landed several separately scored configurations. The
owner's ruling of 2026-12-05: each roster entry has one target configuration per axis, which
is its benchmarking conditions at version 0, and the arm's other landed configurations are
the same roster entry at other conditions, in the record and in no comparison table. The
targets, arm by arm, with what was read to find them:
[root cause: the target configuration of version 0](import-root-cause.md). Of the eight
root-cause arguments, `reading`, `subtract`, `select` and `cap` are settings; `series` names
the entry (CausalRCA is two roster entries); `phase` names a step; `extras` is mechanics.
The roster and the targets are a tracked table, `rootcause-targets.toml`, beside the
classification: 25 roster entries, 64 configurations in 59 landed folders, checked against
the tag by `tbh import targets`. The table also gives each roster entry its grain:
`time-series` for one that reads the exported series, `request` for one that reads traces
(the owner's ruling of 2026-12-05).

**The owner's ruling of 2026-12-17 on the readings.** The readings of TRACE's sample graph
are named by what they read: the earlier `hop0` is `upstream-closure`, `hop1` is
`upstream-only`, and `source` keeps its name. Each of the seven arms that read the sample
graph is two roster entries, `rca/<arm>` at `upstream-closure` and `rca/<arm>/source` at
`source`, each with its own target. `upstream-only` is not migrated: its 180 case-level
score files are listed as not imported, and its rows are taken out of the carried
per-trace scores by name. Per failed trace the two roster entries of an arm share one
score file, and say so. The targets table states the renames; a carried file keeps the
earlier harness's names. The account is in [root cause](import-root-cause.md), *The ruling
of 2026-12-17 on the readings*.

**Four root-cause families are written,** and each has a section of that document. The
published methods and the rule control at the case level: 10 roster entries and 180 landed
configurations. Such a result chose nothing on validation, and its
entry states `freeze: null`, which format 0 allows an imported test entry since the owner's
ruling of 2026-12-05. Its links are the hashes the earlier records state of one another,
its prediction is the tracked ranking under the hash the earlier score step recorded, and
its bin width is a setting. The arms that read traces (the seven sample-graph arms and the
earliest-error control) at the case level: 555 landed configurations, since 2026-12-07,
of which 375 are entries since the ruling of 2026-12-17. The same arms per failed trace,
in the scenario `rootcause-trace`: 150 landed score files, since 2026-12-08, and 245
entries, since 95 of the files are two roster entries'; their prediction is a ranking the
tag does not track, read among the held files. The service graph of CausalRCA, in the
scenario `rootcause-servicegraph`, since 2026-12-09: 24 test scorings are entries, and the
6 validation scorings are listed as not imported with their reason. The rows a score file
holds that are no run of its arm, and what is accepted for the root-cause baselines, are
in that document too.

## From a landed cell to an entry

A landed cell is a folder with an `annotate.json`: one roster entry, at one grain, on one
corpus, scored. The entry writer (`importer/entries.py`) walks from it along links the
earlier harness recorded, and no others:

1. the score step names the folder it read; the one run record of the corpus that wrote to
   that folder is the **test read**;
2. the test read names its **freeze** file and the cut it applied to the cell; the freeze
   file, the score record and the test read must state the same cut;
3. the freeze run names its validation tables; the run that wrote each is the **validation
   scoring**, and the run that wrote what it read is the **validation read**;
4. an entry that reads a trained model names it by the hash of its weights; the one training
   record that states that hash is its **training**, and the run that wrote what the training
   read is its **preparation**.

A folder links two records only where one of them recorded writing to it. The earlier
harness often ran a step on another machine over a copy of an earlier step's folder, and the
copy's name is then one no run wrote to. Two things link records there, and both are
recorded, never inferred from a name:

- **a hash a tracked file states.** A freeze file states the SHA-256 of each validation
  table it read (next paragraph). A cell states the hash of its model.
- **what a read itself names.** A test read's cut arguments name every cell it wrote
  (`<cell>=<cut>`), and a validation read names the probes, or the arms, it read and its
  grain. Where a score step names a folder no run wrote to, its test read is the one read
  of the corpus on the test split that names the cell. Where a validation scoring does, its
  validation read is the one read of the corpus on the validation split, at the cell's
  grain, that names the roster entry. None, or two, and the cell is not walked. A read found
  so must agree with the score record on everything both state: the freeze with its commit,
  the cut, the chosen values, the model, and the name of the read's own folder, which the
  score record keeps.

A record may name a tracked file, or a result folder, by an absolute path of the machine it
ran on. Only the path's tail is compared, with the path the earlier repository tracks, and
none of it reaches an entry.

A freeze names a validation table twice: its run record gives the table's folder, and the
freeze file gives the SHA-256 of the table's bytes. Where the folder is one a run of the
corpus recorded writing to, the folder is the link (the floors). Where the freeze ran on
another machine over a copy of the table, the folder is one that no run wrote to, and the
hash is the link: the one validation scoring of the corpus whose table has exactly the bytes
the freeze states. A tracked manifest says so where one names the table with that hash and
names the scoring's own record too, by the hash of its `run_meta.json`: that file holds the
run's times, so two machines that wrote to a folder of one name are told apart. Where no
manifest names the scoring, the table is looked for among the held files. The
validation-scoring step of such an entry carries the hash (`val_table`). The owner approved
the link by hash on 2026-12-05. No table that
matches, or two, and the cell is not walked.

Every argument of every record on the way is looked up in the classification. Settings of
the test read become the entry's conditions; the cut and the freeze's time and commit become
its freeze, with any setting the validation read was given another value of; a replica's
name becomes a step's place; coordinates, grain and entry name must agree with where the
cell sits, and the validation read must have been made at the test read's grain. Everything
else is dropped, and an argument the table does not name stops the import. The lab's
diagnostics in `annotate.json` go to the entry's unscored block, field by field from a fixed
list: an unknown field stops the import too.

A step's place is `replica:<name>` where its record names a replica's file, `off cloud`
where it names something else (the earlier harness's word for a run on the laptop), and
`no replica named` where it names nothing.

The earlier harness recorded no hash of a prediction file in a run record. For a run folder
it pushed to its object store it did track a manifest (`artifacts.json`,
`<name>-artifacts.json` or `artifacts-<name>.json`; 182 at the tag): every file with its
size and the SHA-256 of its bytes, and never a location. Where such a manifest names a
prediction file, the entry carries that hash (`hashed: by the predecessor`), whether or not
the import holds the file, and names the manifest among its source records. A file that no
manifest names is hashed at the import, if it is held, and the entry says so. A file that is
neither, of a read that was made again, is the re-run's and the entry says that (below, *A
read that was made again*). Any other file is `held: false` with the reason.

Three families are written, and they are every landed cell of the structure tree, each an
entry of the scenario `structure-population`: **the floors**, **the external methods**, and
**TRACE with its baselines**. A cell of any other family would be listed in
`not-imported.json` with that as its reason. A per-sequence score is listed there by the
truth rule its own file states (owner's ruling, 2026-12-07; [five
scenarios](five-scenarios.md)): the 1,840 scored under the first rule are not imported, and
the 200 scored under the counterfactual replay are entries of the scenario
`structure-sequence` (below, *Structure per sequence*).

## The external methods

The earlier harness ran three published methods from outside TRACE's
repository, each as a subprocess under the method's own interpreter: LMT (`lmt/topology`),
THP (`thp/topology`, the TTPM implementation of gCastle) and CausalNET
(`causalnet/topology`). Each landed on the two smallest rungs, at both grains, on five
seeds: 60 cells. An entry of this family is written like a floor's, with these things of
its own.

**The searched value.** A method searched one number on validation. The argument `settings`
is a grid of three at the validation read and the one frozen value at the test read. The
entry's freeze holds it as `chosen.settings`, a list of one, as given. The writer requires
the freeze file and the score record to state the same value, and the validation read to
have searched it. What the number means is the method's own: the test read records it as
`setting_name`, which the entry carries in its unscored block.

| Method | `setting_name` | The grid on validation |
|---|---|---|
| LMT | `prior_weight_milli`: the weight of the prior, in thousandths | 1000, 10000, 100000 |
| THP | `decay_ms`: the decay time of the kernel, in milliseconds | 100, 1000, 10000 |
| CausalNET | `window_ms`: the time window of the causal attention, in milliseconds | 1000, 10000, 60000 |

**The arguments, and what each runner filled.** `method_args` is a setting: one list of
`name=value` strings, as the earlier plan passed it. The list is not the whole
configuration of two of the methods, because each runner fills what the list leaves out
from defaults in its own code. The items below were computed from the fits' own records,
80 fits a method (three at each of its 20 validation reads, one at each of its 20 test
reads); every fit of a method states the same filled items.

| Method | The recorded list | Filled by the runner |
|---|---|---|
| LMT | 13 items: `epochs=200`, `lr=0.05`, `beta_dag=0.1`, `lambda_e=0.1`, `init_std=0.35`, `a_init=-2`, `seed=0`, `device=cpu`, `q_in=0.5`, `q_out=0.01`, `dtype=float64`, `param_dtype=float64`, `chunk_events=0` | `q_default=0.5`, `fit=torch` |
| THP | 4 items: `max_hop=1`, `penalty=BIC`, `max_iter=5000`, `epsilon=1` | nothing |
| CausalNET | 5 items: `epochs=200` at xs and `epochs=50` at s, `device=auto`, `seed=42`, `max_hop=1`, `readout=shipped` | `time_scale=auto`, `graph_init=mask`, `batch_size=512` |

CausalNET's `time_scale=auto` is half the searched window, and each fit records the number
it came to. Its `epochs` differs by rung, so the method's conditions at xs and at s are two
sets; a block of a table is one rung, so each block still has one. LMT and CausalNET carry a
seed of their own in the list, the same on all five corpus seeds; THP draws no random
number. An entry carries its test read's fit, with the filled list, in its unscored block.

**No device in an entry.** A fit records the device it resolved to: `cuda` in all 80 fits
of CausalNET, whose list says `device=auto`, and `cpu` in LMT's; THP records none. Where a
step ran is its place, so the fit's record is carried without that field. The list's own
item stays, as given.

**The method's code.** The earlier harness hashed the method's registered source files with
its pinned commit, its patches and the runner (`method_sha256`). Both read steps of an
entry carry that hash, under that name, and the unscored block carries the pinned commit
(`method_commit`), whether the method's scores are only 0 or 1 (`hard_output`: THP's are,
the other two's are not) and how an edge outside the topology mask is treated
(`mask_mode`).

For LMT and CausalNET the two reads of a cell state the same hash, in all 40 cells. **For
THP they do not, in all 20:** its validation reads state one hash and its test reads
another. The cause is in how the pin was read. gCastle was an installed package, not a
clone, and the earlier harness asked git for the commit from inside the package's folder;
git answers there with the commit of the repository around it, which was the earlier
harness's own. THP's recorded `method_commit` equals the harness commit of its read in all
40 records, and the hash, which covers it, moved when the harness's commit moved between the
validation reads and the test reads. The library itself did not move: every one of THP's 80
fits records gCastle 1.0.4 at one commit. An entry carries what was recorded, and this
paragraph is where the difference is explained.

**Where their files are.** No tracked manifest names an external method's file. Each
replica's output folder in the earlier object store holds a manifest of its own, which the
tag never tracked, so an entry's two prediction files are hashed at the import
(`hashed: at import`). The 120 prediction files and the 60 validation tables were fetched
(179 MB in all); each is the content its replica's manifest states.

**The freeze and its tables.** Each method's freeze ran on the laptop over a copy of the two
validation tables, in a folder named otherwise than the one the validation scoring wrote
to, so the folder links nothing in any of the 60 cells. The hash does in all 60: each table
the freeze file names is, byte for byte, the table of that corpus's and that method's own
validation scoring.

## TRACE and its baselines

TRACE's arms, and the three baselines that read its trained model, are one
family: an entry of each comes from the same two commands of the earlier harness, a
validation sweep and a test read of one probe. 1,540 cells: 950 in the main results (150 of
TRACE and 40 of the baselines at each of the five rungs), 190 in the start
view (the two smallest rungs, request grain) and 400 in the context family (80 at each rung,
TRACE only).

**The roster entries.** An entry's name is its arm, its path and its cut, as in every family.

| Where | Roster entries | Number |
|---|---|---|
| Main results, start view | `trace/cli` and `trace/cli-atomic` on the paths `shipped`, `fixed` and `fixed-kl`, each at the cuts `frozen` and `shipped`; `trace/core` on the three paths at the cut `frozen` | 15 |
| Main results, start view | `baseline/granger/shipped/frozen`, `baseline/granger/fixed/frozen`, `baseline/saliency/none/frozen`, `baseline/shapley/none/frozen` | 4 |
| Context family | `trace/core-ig-overwrite`, `trace/core-cmi-overwrite`, `trace/core-ig-keep` and `trace/core-cmi-keep` at `fixed-kl/frozen`; `trace/cli-atomic-cmi-keep` on the paths `fixed` and `fixed-kl`, each at the cuts `frozen` and `shipped` | 8 |

**The probe.** A read of this family names no arm. It names a probe and a noise (`probe`:
`core`, `cli-full`, `cli-atomic`, `saliency`, `shapley`, and in the context family
`core-keep` and `cli-atomic-cmi`; `noise`: `all` or `real`), and each arm reads one probe:
the Granger baseline reads `core`. The score record and the freeze both state a cell's probe and noise, so the writer
knows an entry in its reads by its probe, and requires the test read, the score record and
the freeze cell to state the same two.

**The chosen values.** `context`, `particles` and `guidance` were chosen on validation. The
test read carries them as arguments, the freeze cell and the score record as `c`, `N` and
`g`; all three must agree, and the validation read must have searched them: the context
among its `contexts`, the particles among its `particles_grid` (a probe that draws no
particles records 0), the guidance equal to the smaller of the sweep's cap and the context.

**The cut.** A `frozen` entry's cut is a number, as in the other families. A `shipped` entry
is cut by TRACE's own rule: its test read's cut argument says `shipped`, its
freeze cell holds no value, and the entry's `freeze.cut` is `null`. The rule's eight
arguments (`shipped_*`) are settings, and what the rule came to on the test read is in the
unscored block. `cut parity` has no value to apply to such an entry and passes it over: 460
of the 1,540.

**The model and its training.** The earlier harness trained one sequence model a corpus (35
training records: the 25 corpora of the main results and the 10 of the start view). A cell
states the hash of the model's weights; the one training record that states that hash is the
entry's `training` step, and the record of what it read its `prepare` step. The context
family trained none: its 400 entries name the training of the main results of their corpus,
by that hash. The 20 training arguments are settings of the entry, with the 15 its test read
was given: 35 in all. `max_len` and `ordering` are given to the read, the training and the
preparation, and must agree. The training view is named in the unscored block
(`training_view`: its ordering, and the grain `session`, which the classification fixes).
The `training`, `validation-read` and `test-read` steps each carry the model's hash
(`model_sha256`).

**The budget.** The earlier harness registered its training budget before any run: 12,000
training steps at every rung. A score record of this family states the training record's
own budget (`total_steps`, with the one configuration tried on validation and the training's
seconds). The entry's planned budget is those steps, `{amount: 12000, unit: "training
steps"}`; the three numbers stay in the unscored block. The actual spend is the seconds of
every step the entry depends on, the training and the validation sweep among them, each
counted whole in every entry that shares it. The floors and the external methods state no
budget and say `no budget stated`.

**The validation sample.** A sweep records `num_sequences` as a list, one value a grain, and
the writer compares the test read with the value at the entry's grain: 1,130 entries hold
another validation value in their freeze. The Shapley probe has a sample of its own
(`shapley_sequences`), the same at validation and at test: its 45 cells above the smallest
rung record no difference. `cells_sequences` is an argument of the test read only. The sweep
has none: on validation it keeps every per-sequence matrix, which is what the test read's
value (0, in every record) asks for. The writer counts a setting that only one read was
given as a difference. The owner ruled on 2026-12-05 that this one may differ so: the table
lists `cells_sequences` beside `num_sequences`, and each of the 1,540 entries says in its
freeze that the validation read was not given it.

**How the links came out,** over the 1,540 cells:

| Link | By a folder a run wrote to | Otherwise |
|---|---|---|
| Score step to test read | 1,080 | 460 by the cell the read names: the main results at l and xl (380) and the context family at xl (80), scored on another machine over a copy |
| Freeze file to freeze run | 1,140 by the file's path | 400 by an absolute path that ends with it (the context family) |
| Freeze to validation scoring | 0 | 1,540 by the hash a tracked manifest states. At xl two machines scored each validation read of the main results into one folder name; the freeze's table is the second machine's in all 190 cells, and the first machine's fetch of the corpus is no step of theirs |
| Validation scoring to validation read | 1,270 | 270 by the probe and the grain the read names: the main results (190) and the context family (80) at xl |
| Cell to training | 1,140 in the cell's own result folder | 400 in the main results of the same corpus, by the model's hash |

The context family's freeze names four tables, two at each grain, one for each of two
sweeps. Which of the two is a cell's follows from the sweep that names its probe, at four
rungs. At xl both scorings read copies, so nothing recorded says which sweep each scored,
and the cell's table is the one that holds its rows: the table itself, among the held files
and only if its bytes have the hash the freeze states, lists the arm, the path and the grain
of every row. 80 cells, 20 tables.

**Ruled.** The owner approved on 2026-12-05, as proposed, the three things this family's
writer does that no earlier family needed: the link by what a read itself names (the 460
test reads by their cell, the 270 validation reads by their probe and grain); a validation
table's own rows as what tells two tables of one grain apart (the 80 cells above); and the
planned budget as 12,000 training steps.

**The unscored block** of an entry holds the lab's diagnostics from its score record (the
oracle's regime, recall by lag, the memory estimate, the budget, the fitted cut of a
`shipped` entry), its freeze cell, the counts its test read states of itself, and the
training view.

**Where their files are.** Every one of the 3,080 prediction files is named by a tracked
manifest, under the folder its test read wrote to, so every entry carries hashes the earlier
harness recorded (`hashed: by the predecessor`). They are 2,620 distinct files, 10.94 GiB;
the ranking of an arm and path is one file for its `frozen` and its `shipped` entry. None is
held on the laptop in the layout the import reads. The 1,240 files of the two smallest
rungs (494 MB) were fetched from their replicas' output folders into the laptop's staging
folder on 2026-12-05; each has the hash its manifest states.

**All 2,620 are in the private staging store** since 2026-12-05, at the owner's word of that
day. Each was copied inside the object store, from the output folder of the replica its test
read names to its content address, and the store was asked for the SHA-256 of what it had
written: in 2,620 of 2,620 it is the hash the tracked manifest states. Read back: the store
lists 2,940 objects where it listed 320, every one of the 2,620 at its manifest's size, and
40 of them, the five largest and 35 drawn over all five rungs, were downloaded and hashed
on the laptop: 40 of 40 equal.

## Study families

The earlier harness kept its main results in one folder of its tree and each study family in
a folder beside it: the start view, the context family, the view order and the sensitivity
reads. The import walks every one of them. A study's result is written like any other: it
sits at the coordinates of its roster entry's main result and at other conditions (the
start-view floors differ by `ordering = start`), so both are current and neither supersedes
the other. A study's entries set no benchmarking conditions, and they are checked against
the study's own tables.

Of the four, the start view holds the floors, TRACE's arms and its
baselines, and the context family holds five more arms of TRACE: all are
written. The view-order and sensitivity folders hold no landed cell and no score file: the
first is a statistic of the data with no method behind it, the second is validation reads
from which nothing was frozen. Nothing of those two becomes an entry.

## Structure per sequence

The scenario `structure-sequence` is one truth, the counterfactual replay (owner's ruling,
2026-12-07; [five scenarios](five-scenarios.md)). A per-sequence score file states its
truth rule in a field of its own, `rule`, and the import writes an entry for a file only if
it states `forced-ok-counterfactual`: 200 of the tag's 2,040. The 1,840 that state no rule
were scored under the earlier harness's first rule, which is deprecated (owner's ruling,
2026-12-08), and are listed as not imported.

**A per-sequence score has no read of its own.** It scores what a test read of its cell
stored. Its entry therefore states the test read of the cell's type-level entry, in the
same words: the same training, validation and freeze steps and the same test read, and in
place of the type-level score step the run that built the truth and the per-sequence score
run. An entry is in exactly one scenario, and the two entries of a read are tied by the
read as it was recorded: the path of its run record and the hash of that file, among each
entry's sources. The check `shared reads` holds it.

| | Entries | How the score run names its read |
|---|---|---|
| TRACE's main cell (`trace/core/shipped/frozen`) | 50 | by a folder, which in all 50 is a copy that no run of the corpus recorded writing to. The read is then the one test read of the corpus whose cut arguments name the cell, as for a type-level score that read a copy, and it must be the test read of the cell's own entry. The score file states the hash of the model, which must be the one that read states |
| The floors, on every candidate pair (`broadcast`) | 100 | the floor's own test read by the tracked path of its record; the reference arm by its per-sequence score file, in the folder the reference's score run recorded writing to |
| The bigram floor, on neighbouring positions (`adjacent`) | 50 | as above |

**A floor has no per-sequence prediction.** Its type-level prediction is laid over the
position pairs of the reference cell's read ("reference" names the role of the cell a
floor is laid over; the cell is TRACE's, `trace/core/shipped/frozen`), so its entry states
that read as a step of its own, `reference-read`, with the hash of the model the read
states (the step's name, and "reference" as the word for that role, are kept: owner's
ruling, 2026-12-09). `row` says which pairs
the floor was laid over and changes the number: it is a setting of the entry in this
scenario, and the one setting such an entry adds to its type-level entry's conditions.
`broadcast` is the floors' target and sets their benchmarking conditions; the bigram
floor's `adjacent` is the same roster entry at other conditions, in the record and in no
comparison table (owner's ruling, 2026-12-07). With one reference cell left under this
rule, the cell a floor was laid over is named in the entry's unscored block and is no
setting.

**The truth is a step.** The truth file a score run names was written by a truth-building
run, found by the folder it recorded writing to (50 records: one a corpus and grain). Its
counts of the replay's dropped candidates, of the replays and of how positions were mapped
are carried unscored. Two blocks of its record are not carried: its counts of sequences,
candidates and truth pairs, which hold counts under the first rule beside the replay's,
and the block that compares the first rule's truth with this one.

**Nothing is held, and nothing is scored again.** The earlier harness saved no per-sequence
prediction, so each entry says `held: false` with that reason. The cut is the one the
cell's freeze chose on the type-level validation scoring; the entry states that freeze and
says, in its unscored block, which scenario the value was chosen in.

**A score file is carried but for the fields the import names as deprecated** (owner's
ruling, 2026-12-08, in place of "a score file is carried whole"). Each field taken out is
listed by name, with the reason, in the entry's unscored block (`deprecated`, by scored
object), and the entry states the hash of the file as it landed (`scores.<object>.source`),
so the landed file can always be told from what is carried. Four fields are named. Three
are in `truth_counts`, the ten counts that the score run of TRACE's main cell copied from
its truth-building run: `candidates_landed`, `sequences_with_candidates_landed` and
`truth_directed_landed`. They are counts under the earlier harness's first per-sequence
truth rule, which is deprecated. The fourth is `n_links_lost`, a counter at the top of
every per-sequence score file, TRACE's and the floors' (owner's ruling, 2026-12-09).

What they are was read from the earlier harness's source at the imported commit before
anything was dropped. Its truth builder first induces each sampled sequence's truth by the
first rule (a pair is truth where the view's parent column says the cause's parent is the
effect), then decides the replay's truth, and counts both: the three `_landed` counts are
the first rule's candidate pairs, its sequences with a candidate, and its truth pairs. The
score run copies the builder's counts into its file unchanged. Measured over the tag: the
block is in the 50 score files of TRACE's main cell and in none of the floors' 150; it is
the truth-building record's counts, key for key, in 50 of 50; and every score of those
files is on the replay's sets, whose sizes are the other counts, in 50 of 50. The other
seven keys of the block are carried, from a list, so a count under a name the import does
not know stops it.

Two things of the same origin were not named by the ruling of 2026-12-08, and the owner
ruled on both on 2026-12-09.

- **`n_links_lost` is deprecated.** In the earlier source the first rule's induction counts
  with it the positions of a sequence whose parent, by the view's parent column, lies
  beyond what the read kept; the replay's own truth function writes the number 0 in its
  place. Under the replay it is a constant of the code and no measurement: 0 in all 200
  files. It is taken out of the carried score of every per-sequence entry and listed by
  name with that reason.
- **`dropped_candidates` stays in the carried score.** It is the replay's own account of
  what its rule leaves unscored, by reason, and the count of candidates it lets one
  rebuild (with the replay's candidates it adds up to the first rule's count in 50 of 50)
  does not depend on the truth rule.

The check `deprecated fields` was the build's addition; the owner approved it as built on
2026-12-09. It counts an entry that holds, at any depth, one of the four names or the
block that compares the first rule's truth with the replay's.

On the tag, 2026-12-09, measured with the writer: each of the 50 entries of TRACE's main
cell lists four fields and carries the other seven counts; each of the floors' 150 lists
`n_links_lost` alone; in all 200 the hash an entry states is that of the landed file, and
the carried score with the listed fields put back is the landed file. The dry run of the
whole import (on the laptop, root-cause truth held) lands all 200 and counts `deprecated
fields` 0 of 2,805. No per-sequence table of the rule reads a deprecated field: `table
parity per sequence` is still 0 of 690. Every other count of that run is the one of
2026-12-08 ([root cause](import-root-cause.md), the per-trace section).

The earlier harness wrote one per-sequence table a rung under this rule, each row a floor,
a grain and a row, with the floor's numbers and the reference cell's. `table parity per
sequence` compares every number of those tables with the entries, as `table parity` does
for the type-level tables. A row's paired test is a number of no entry and is not read.

**On the tag, 2026-12-07,** on the laptop with root-cause truth held: all 200 are written
and all 200 land, on every corpus, since none carries a prediction file. `not walked` is 0
of 2,100 (1,720 cells, 200 per-sequence scores, 180 root-cause configurations of the
written family); `shared reads` 0 of 200; `table parity per sequence` 0 of 690 (five
tables of six rows: eleven numbers of the floor, eleven of the reference cell and the
floor's cut); 30 more first benchmarking conditions are declared, 174 in all (TRACE's
main cell and the two floors, at two grains on five rungs); `one conditions` is 0 of
258, now by scenario. 2,200 of the 6,395 landed score files are in an entry and 2,575 are
listed as not imported. The counts that are not zero are the ones of before, for the same
reasons: the TRACE family's files of rungs m, l and xl are not staged on the laptop
(`inventory` 1,620, `landing` 810, `closure` 1,620) and no structure truth is held
(`re-runs` 40 of 40).

## A read that was made again

A landed result whose prediction files are held nowhere cannot be re-scored or published.
Where the owner allows it, the earlier harness's own command is run again, at the commit the
landed read recorded and with every argument it recorded. The owner ruled on 2026-12-05 how
such a file is recorded.

- **A tracked table states the re-run,** `reruns.toml` beside the classification, because
  the import reads tracked files of one commit of the earlier repository and a re-run is not
  among them: the replica it ran on, its command, the commit it ran at, the hash of the
  manifest it wrote, why it was made, and for each landed read it repeats the folder that
  read recorded writing to, the folder the re-run wrote to, its times, and each prediction
  file with the hash and size its manifest states.
- **The writer takes a re-run's file last:** only where no tracked manifest names the landed
  file and the landed file is not held. The entry then carries the hash the re-run's manifest
  states and `hashed: from a re-run`, the third value of that field. It gains a step,
  `re-run`, with the replica as its place, the re-run's times and commit, and the hash of
  its manifest; its unscored block names the re-run and the folder it wrote to. The landed
  read stays the entry's test read, and nothing else of the entry changes.
- **A re-run is not the landed run, and its file is taken only if it is shown to be the
  landed result's.** The check `re-runs` counts every file of a re-run that the dry run did
  not, on the host it ran on, score again to the landed score exactly and find to be, with
  its entry's ranking cut at the imported cut, the saved prediction. A host that holds no
  truth shows neither and counts the file; the import passes with none. If one differs,
  none is taken: no entry is proposed before every count is zero.

One re-run is listed: the start view's floors, 10 reads and 40 files (xs and s, five seeds).
Its read of each corpus was given the arguments the landed read recorded, the same value for
each, but for those that say where a run was made: checked for all ten against the tag's
records when the table was written.

## The dry run

```
tbh import dry-run --root . --name predecessor-2026-11-14 --tree <folder> \
    --held <work folders> --truth <corpora> --staging <store> \
    --out <new folder> --now <time>
```

`--staging` is the store the entries' prediction files are staged in, by content hash: a
folder, or an object-store location. A held file is put there; a file that a manifest names
and the import does not hold is looked for there.

The whole import is written under `--out`, never into the repository: every entry through
the record's own landing, which reads it with the format-0 reader, checks its prediction
files in the staging store and refuses a private identifier; `not-imported.json`; and
`report.json`. One count is printed per check, and every one must be zero:

| Check | What it counts |
|---|---|
| `not walked` | a cell of a written family whose records could not be followed. A validation scoring of the service graph is a step of a freeze and no result: it is listed with that reason and is not counted |
| `landing` | an entry the record's landing refused |
| `closure` | a landed score file of the tag in no entry and no list, or in two places. A per-trace score file that is the score of two roster entries of one arm is in both, where `shared scores` bears the two out |
| `shared scores` | an entry whose score file is another roster entry's too (per failed trace, the `source` entry of a sample-graph arm and the arm's first entry) and that does not have exactly one such entry: of the roster entry the targets table names, at its coordinates, carrying the same score and the same prediction, stating every step in the same words, at conditions that differ in the reading alone, and naming another row of the file (owner's ruling, 2026-12-17) |
| `timing` | an entry whose freeze is not earlier than the start of its test read; or, for a cut that the score step applied and the method's run was not given, not earlier than the start of that score step (owner's ruling, 2026-12-09: the service graph) |
| `digest` | an entry not under the digest of its own conditions, or not reproduced byte for byte by a second writing |
| `one conditions` | a roster entry under more than one conditions digest at one rung and grain |
| `benchmarking conditions` | a roster entry in a block of a table whose imported entries are not at one set of conditions, or whose first declaration the record refused. A control declares conditions like any roster entry. A cell with fewer than five seeds is exploratory and declares none (owner's ruling, 2026-12-17) |
| `deprecated fields` | an entry that holds, at any depth, a field of a name the import never carries: a count under the earlier harness's first per-sequence truth rule, which is deprecated, that rule's counter `n_links_lost`, or the block that compares that rule's truth with the counterfactual replay's. Also a root-cause entry at the reading that is not migrated (`upstream-only`), or one whose carried per-trace score holds a row of it (owner's ruling, 2026-12-17) |
| `shared reads` | an entry that shares its test read with an entry of another scenario (a per-sequence result and its cell's type-level result; a service graph and its series' case-level result) and does not have exactly one such entry: of that scenario, of its roster entry, benchmark version, corpus and split, stating the same read as it was recorded, at the same conditions but for the settings its own scenario adds, and with every step but the score in the same words |
| `table parity per sequence` | a number of the earlier per-sequence tables of the counterfactual truth rule that the per-sequence entries do not give back (a seed's value, its cut, the five-seed summary), or a per-sequence entry whose row no such table holds |
| `controls beside methods` | a control whose declared benchmarking conditions are not those of the methods it is shown beside: no method of its table and variant is declared at its grain, or it and a method of its block state different values of `bin_width_s`, `select` or `cap` |
| `two reads` | an entry whose validation and test reads were given different values of a setting the table does not list as one that may differ |
| `places` | an entry that holds a local path, a device or a host name |
| `cut parity` | an entry whose saved ranking, cut at the imported cut by this harness, is not its saved prediction. An entry the algorithm cut by its own rule has no cut value and is passed over |
| `table parity` | a number of the earlier harness's tables that the entries do not give back, bit for bit: a seed's value, or the five-seed mean, spread or a quantile this harness computes. Also an entry that no table holds a row of |
| `table parity of root cause` | a number or a file of the earlier root-cause tables that the entries and the reference records do not give back. A row there is one pooled table over the cases of a rung's corpora: it is made again from the scores the entries of its seeds carry, or, for a row that is no run of an arm, from the reference records of its seeds' corpora at the context length of the arm the earlier report read it beside, by the scoring program's pooling calls in the scoring environment, and compared bit for bit; a per-trace row's whole-number counts are the sums over its seeds' rows; its pooled table must be a file of the table's folder, by content, and every pooled file of a folder must be given back so; and every file the table's record names must have the hash it states. A row is matched to entries by what it states. A group of entries that no table reads is reported, not counted ([root cause](import-root-cause.md), *The check of the earlier root-cause tables*) |
| `reference rows` | a row of a carried per-trace score that is no reading of its arm, no broadcast row and no reference row the import's table names; a reference row a score file of its scenario does not hold; a row of another mode or reading than the table gives it; two copies of a row on one corpus that differ at one context length, or at two in a field that does not follow the window; a broadcast row whose ranking is not the case-level prediction of the roster entry it names; a reference record its reader refuses or a second writing does not reproduce ([reference records](reference-records.md)) |
| `reference re-scoring` | a row of a per-trace or a service-graph reference record that, computed again by the scoring program from the corpus's truth, does not come back as recorded, byte for byte in canonical form. A per-trace row is computed on the selection of a held ranking at its context length, and a broadcast row from the case-level ranking it names ([reference records](reference-records.md), *Computed again from truth*) |
| `reference rows not computed again` | a row of such a record **at rung xs** that nothing computed on this host: the corpus's truth is not held, no per-trace ranking is held to take the selection from, or a broadcast row's case-level ranking is not held. Computing the rows of rung xs again is the test, so the dry run passes only on a host that computes every one of them. A row of rung s, m, l or xl that nothing computed is trusted by extrapolation: it is reported, by rung, and not counted (owner's ruling, 2026-12-23) |
| `re-scoring` | a held prediction file that, scored again by the benchmark's scorer in the scoring environment, does not give its landed score exactly. A per-trace ranking gives back the rows of its arm's readings, and those are compared with the same rows of its landed score file, but for the rows the entry lists as taken out; a service graph gives back each case's numbers and their mean at the cut |
| `held files not scored again` | a held prediction file **of rung xs or s** that was not scored again on this host, for want of its corpus's truth. `re-scoring` counts among the files it scored, so without this count a host that holds no truth of those rungs would compare nothing of them and pass. A held file of rung m, l or xl that was not scored again is reported, by rung, and not counted (owner's ruling, 2026-12-23) |
| `inventory` | a prediction file that a tracked manifest of the earlier harness names and that is not in the staging store under the hash the manifest states, or a held file that is not the content its manifest names |
| `re-runs` | a prediction file of a read that was made again which this dry run did not show to be the landed result's: scored again here it gives the landed score exactly, and its entry's ranking, cut at the imported cut, is its prediction |

The earlier harness wrote more than one table from the same results (the external
methods' rows are in none of the main tables). `table parity` finds a table by its own run
record, which names the result folder it was written from, the rung and the variant, and
compares an entry with every table that holds its row. It compares every written entry,
landed or not: the numbers are in the tracked score files.

`re-scoring` is asked only where `--truth` holds the corpus (`<rung>/<variant>/seed=<k>`)
with the file its scenario's scorer reads: the scoring target for structure
(`graphs/scoring-target.json`), the labelled cases for root cause (`labels/cases.json`),
per trace also the trace labels (`labels/sequence-labels.parquet`) and the request view
(`views`), and for a service graph the deployed services (`instantiation.json`) and the
service view with its alphabet (`graphs/views/service.json`, `graphs/alphabet.json`). So
the dry run is run on a host that holds truth and has built the scoring environment each
scenario is scored in. A score is compared as it is written, so an integer is not a float.

`re-scoring` counts among the files it scored, and `reference re-scoring` among the rows it
computed, so neither says anything of a rung whose truth the host does not hold. Two
checks count what was left out where it has to be done: `held files not scored again` at
rungs xs and s, and `reference rows not computed again` at rung xs. The dry run reports
the rest, by rung and beside the checks: the held prediction files that were not scored
again here, at every rung, and the reference rows of rungs other than xs that nothing
computed here. **A dry run that passes on a host holding the truth of rungs xs and s is
enough to propose entries** (owner's ruling, 2026-12-23): scoring the prediction files of
rungs m, l and xl again is trusted by extrapolation and is not required first, and where
a host does score them, `re-scoring` says what it found. The dry run does not know which
rungs' truth its host holds, and does not have to: it passes only where every held file
of rungs xs and s was scored again and gave its landed score, every file of a read that
was made again was shown to be the landed result's (`re-runs`, whose 40 files are the
start-view floors' at those two rungs), and every reference row of rung xs was computed.
Until the owner ruled so, later the same day, an unscored file of rungs xs and s was
reported like any other, and a run meant as the rehearsal had to be read for the `of` of
`re-scoring`, which says how many files it scored again.

The import sets each roster entry's first benchmarking conditions: the conditions of its
imported main results, one declaration per entry and block of a table (a rung, a variant and
a grain), written through the record's own door under `--out`, with the import named as what
declared them. A later benchmarking plan that names other conditions for the entry and block
must say that it replaces them. Results of a study family declare none.

Four things are printed that are not checks: how many entries hold a setting whose value at
the validation read was another one, by setting; the saved predictions, by where their hash
comes from, with their size by rung as they are and compressed; every pair of a control
and a method of its block in which one states `bin_width_s`, `select` or `cap` and the other
does not, which is no difference of value and is shown; and every cell of the main results
with fewer than five seeds, which is exploratory by the PRD's rule and has no number in a
comparison table.

The report also names everything the dry run wrote by one hash (`written`), and the
command prints it in its last line: every entry without its staging receipts, each by its
cell of the tag; every reference record; every first declaration of benchmarking
conditions; and the list of what is not imported. The hash does not depend on the host,
on the folder written to or on the time the receipts carry, so two hosts that state one
hash wrote the same import. It is what ties the entries that are proposed to the dry run
that passed (*Proposing the entries*).

A file that a manifest names and the staging store does not hold is listed in
`to-fetch.json`, with the hash and size the manifest states and the place its test read ran.
Where those files are kept is not in this repository. Whoever holds them fetches each,
checks it against the listed hash, and puts it in the staging store; the dry run is then run
again. An entry whose file is not staged does not land, so the dry run cannot pass around a
missing file.

On the tag (2026-12-05), on the laptop, with a staging folder that holds the floors' and
the external methods' files and, of the TRACE family, the files of the two smallest
rungs. 1,720 landed cells (1,110 of the main results, 210 of the start view, 400 of the
context family), and **every one is walked**: `not walked` is 0 of 1,720. The command exits
with status 1, on two things that are not faults of the writer.

- **The TRACE family's files of rungs m, l and xl are not in the laptop's staging
  folder:** 1,620 names of 810 entries, 1,380 distinct files, 10.48 GiB. `inventory` counts
  the 1,620, `landing` the 810 entries, which do not land without their files, and
  `closure` their 1,620 score files. They are in the private staging store (above), and the
  laptop has no room to fetch them: the whole dry run is for a host with disk and truth.
- **`re-runs` counts 40 of 40 on a run that scores nothing again.** With the truth of rungs
  xs and s held, the dry run's own functions, over the 20 entries of the start view's
  floors, count 0 of 40 (below).

Every other count is zero, `two reads` among them since the ruling on `cells_sequences`: 0
of 1,720.

- 910 entries land: the 120 floors, the 60 of the external methods, and the 730 of the
  TRACE family at xs and s (380 of the main results, 190 of the start view, 160 of the
  context family).
- `timing` and `places` cover all 1,720 written entries, `digest` the 910 landed, and
  `one conditions` 182 groups of five seeds.
- `table parity` compared 7,336 numbers of the earlier harness's own tables with all 1,720
  written entries, rung xl included: none differs.
- `cut parity` compared 690 entries whose two files are in reach and that have a cut value:
  the 20 of the start view's floors among them, since the re-run.
- `re-scoring` compared 1,660 files with truth held for rungs xs and s, in a second run of
  about three hours: both scored objects of the 100 floor and external entries there and of
  the 730 entries of the TRACE family. Every one gives its landed score back exactly.
  On two replicas that each hold the truth of one rung (the owner's, 2026-12-05, at `main`
  of that morning): the 40 floor files of rung l, none differing, and the 40 floor files of
  rung xl, none differing. Rungs m, l and xl of the TRACE family wait for a host that
  holds their truth.
- 108 first benchmarking conditions were declared, one for each roster entry and block
  among the landed entries. With every entry landed there are 222: the 32 of the floors and
  the external methods, and 19 roster entries of the TRACE family at both grains on five
  rungs.
- Of the 3,440 prediction files, 3,160 carry a hash the earlier harness recorded, 240 were
  hashed at the import and 40 are a re-run's (the start view's floors). None is `held:
  false`.
- **The start view's floors were run again** on a replica (the owner's, 2026-12-05). The 40
  files it wrote are each the content its manifest states. Read through the re-runs table
  by the writer, with the truth of xs and s held: 20 entries, 40 files `from a re-run`, each
  entry with a step that names the replica; `cut parity` 0 differing of 20; `re-scoring` 0
  differing of 40; `re-runs` 0 of 40. Every file gives the landed score exactly. Those three
  counts are from the dry run's own functions run over the 20 entries alone, not from a
  whole dry run with truth, which takes about three hours on the laptop. The 40 files are
  in the private staging store since 2026-12-06 (the owner's word): 20 were copied there
  inside the store, each with the store's own SHA-256 of the copy equal to its manifest's
  hash, and 20 were there already, downloaded and hashed to the same end. Those 20 are the
  topology floor's: it reads no data, so its files of the start view are byte for byte its
  files of the main results.
- 1,660 entries hold a validation value of a setting in their freeze: `num_sequences` in
  1,250, and `cells_sequences` (not given to the validation read) in the 1,540 of the
  TRACE family.
- An entry of the TRACE family is 22 to 95 kB, 39 kB on average: it carries 35 settings
  and 33 to 42 source records. A floor's or an external method's is 17 to 87 kB.

## The dry run with the root-cause family

On the tag, on the laptop (2026-12-05, and again on 2026-12-06 after the owner's rulings of
that day), with the same staging folder and the files of the run made again among the held
ones, and with the root-cause truth of all 25 corpora held (the labelled cases) and no
structure truth:

- 1,720 landed cells and 915 landed root-cause configurations. 1,090 entries land: the 910
  above and the 180 of the root-cause family. `not walked` is 0 of 1,900: every cell and
  every configuration of a written family is followed.
- 6,395 landed score files in the tag, the 30 of the graph axis now among them: 2,000 are in
  an entry, 2,775 are listed as not imported (2,040 per-sequence scores, since 2026-12-07
  as 1,840 under the first truth rule and 200 under the second; 705 of the arms
  that read traces and 30 of the graph axis, each with its family as the reason), and 1,620
  are the unstaged files' above.
- `landing` 810, `inventory` 1,620 of 3,620 and `closure` 1,620 are the TRACE family's
  unstaged files, as above; `re-runs` is 40 of 40, since no structure truth was held.
- `timing`, `two reads` and `places` are 0 of 1,900; `digest` 0 of 1,090; `one conditions` 0
  of 218 groups; `cut parity` 0 of 690; `table parity` 0 of 7,336 numbers, of the structure
  tables alone. 144 first benchmarking conditions are declared, and `benchmarking
  conditions` is 0 of 144: the 108 above, 31 of the nine published root-cause entries and 5
  of the rule control, one a rung. `controls beside methods` is 0 of 5: on each rung the
  rule control is at the grain and the bin of the methods of its block, and no pair states
  a setting the other does not.
- Of the 3,620 prediction files, 3,340 carry a hash the earlier harness recorded, 240 were
  hashed at the import and 40 are a re-run's.
- The dry run names one check as not run yet, the comparison with the earlier root-cause
  tables, and does not pass.

**`re-scoring` counts 0 of 180, in a scoring environment of the scenario's own.** The
benchmark's ranking scorer adds five ratios with the language's built-in sum. Every landed
root-cause score step ran under Python 3.12, which made that sum a compensated one: the 735
at the case level, the 150 per trace and the 30 of the graph axis. Every one of the 1,720
landed structure score steps ran under Python 3.11. Scored again under 3.11, in the
version's own environment, 175 of the 180 rankings gave their landed score exactly and
five, all at rung s, differed in one number by one unit in the last place: `avg@5` was 0.6
as landed and 0.5999999999999999 scored again. Recomputed over the 680 landed case-level
score files that hold one ranking a case, the number is the landed one in 680 of 680 under a
3.12 interpreter and in 644 under 3.11.

The owner ruled on 2026-12-06: root cause is scored in an environment of its own for
benchmark 0.3.0, on Python 3.12, and structure stays in the version's, on 3.11, so that each
scenario is scored again under the interpreter its landed scores were computed with
(`benchmarks/pins.toml`, `scenario_environments`). The two environments hold the same
benchmark at the same commit and the same packages at the same versions, and the
environment check refuses one whose interpreter is of another minor version than the table
states. All 180 rankings were scored again there on 2026-12-06 (Python 3.12.16), with the
whole scoring program: 125 by the benchmark's ranking scorer and 55 by the run-averaged
call. Every one gives its landed score exactly. The check that found the scoring programs
exact, at M1, read rung xs alone, where a corpus has two cases and every such sum is exact
under either interpreter.

**The whole import on the laptop, 2026-12-17.** After the owner's rulings of that day,
and for the first time with every prediction file in reach: the private staging store was
copied whole into the staging folder (3,110 objects), the held folder holds the external
methods' files, the re-run's and the 150 per-trace rankings, and the truth folder holds
the root-cause truth of all 25 corpora for the case level, the per-trace truth of rung xs
and the service view of rungs xs, s and m, and no structure truth.

- 1,720 landed cells, 200 per-sequence scores and 1,010 configurations of root-cause
  roster entries. **2,744 entries are written and all 2,744 land.** `not walked`, `landing`
  and `timing` are 0 of 2,744, `inventory` 0 of 4,464 and `closure` 0 of 6,395: the three
  counts that were 810, 1,620 and 1,620 on the laptop until then were the unstaged files
  of the TRACE family alone.
- 4,369 of the 6,395 landed score files are in an entry and 2,026 are listed as not
  imported: 1,840 under the first per-sequence rule, the 180 of the reading that is not
  migrated and the 6 validation scorings of the service graph.
- `digest` 0 of 2,744; `one conditions` 0 of 550; `two reads`, `places` and `deprecated
  fields` 0 of 2,744; `shared reads` 0 of 224; `shared scores` 0 of 95.
- `cut parity` 0 of 1,260: every entry that has both files and a cut value, the TRACE
  family's of rungs m, l and xl now among them.
- `table parity` 0 of 7,336, `table parity per sequence` 0 of 690, and `table parity of
  root cause` 0 of 1,334.
- `re-scoring` 0 of 644: the 555 case-level rankings, the 65 per-trace rankings of rung xs
  (40 files, 25 of them the prediction of two roster entries) and the 24 service graphs.
- 382 first benchmarking conditions are declared, and `benchmarking conditions` is 0 of
  382: 222 of `structure-population`, 30 of `structure-sequence`, 81 of `rootcause-case`
  and 49 of `rootcause-trace`. The six exploratory cells of `rootcause-servicegraph`
  declare none and are reported. `controls beside methods` is 0 of 13.
- `re-runs` is 40 of 40, since no structure truth was held: the one count that is not
  zero.
- The dry run names one thing as not run yet, the rows of the earlier root-cause tables
  that are no run of an arm, which wait for the reference records, and does not pass.

It took under 14 minutes. Not scored again anywhere on that day: the structure entries
(no structure truth on the laptop), and the per-trace rankings of rungs s, m, l and xl.

**The whole import on the laptop, 2026-12-18, with the reference records.** The same
folders, on the branch that builds the reference records. Every count above is unchanged,
and:

- `reference rows` 0 of 2,135: 2,070 landed copies of a reference row or a broadcast row
  examined, and 65 records written, read back by their reader and reproduced by a second
  writing. 25 records of `rootcause-case`, 25 of `rootcause-trace` and 15 of
  `rootcause-servicegraph`, under `record/_reference/` of the dry run's output folder.
- `table parity of root cause` 0 of 1,674 (it was 0 of 1,334): the 144 rows that waited
  are made again, 122 per-trace rows and the 14 topology rows from the reference records
  and 22 per-trace rows of the reading that is not migrated from what was taken out of the
  carried scores; 492 pooled files are given back by content, and 140 of that reading.
- The dry run names one thing as not run yet, and does not pass: no scoring call computes
  a reference row again from truth. `re-runs` is still 40 of 40, for want of structure
  truth.

It took 14 minutes.

**The whole import on the laptop, 2026-12-22, with the reference rows computed again.**
The same folders, on the branch that builds the two scoring calls for them. Every count
above is unchanged (with `computed` of a per-trace row now stating `max_len`, as the owner
ruled that day), and:

- `reference re-scoring` 0 of 184: every per-trace row and broadcast row of rung xs (169)
  and the 15 topology rows of the service graph come back from truth as recorded.
- `reference rows not computed again` 242 of 426: the per-trace rows of rungs s, m, l and
  xl, whose truth the laptop does not hold.
- The dry run names nothing as not run yet. It does not pass: those 242 rows, and
  `re-runs` 40 of 40 for want of structure truth.

**The whole import on the laptop, 2026-12-23, under the ruling on the rungs.** The same
folders, on the branch that builds the owner's ruling of that day: the reference rows of
rung xs are the test, and a row of another rung that nothing computed is reported. Every
other count is unchanged, and:

- `reference re-scoring` 0 of 184, as before.
- `reference rows not computed again` 0 of 174 (it was 242 of 426): the 174 are the rows
  of rung xs, 169 per trace and 5 of the service graph, and every one was computed.
- Reported, not counted: 242 reference rows of the other rungs that nothing computed
  here, s 117, m 65, l 30 and xl 30.
- Reported, not counted: 3,620 held prediction files that were not scored again here, xs
  850, s 915, m 645, l 605 and xl 605. With the 644 that were, that is 4,264 files:
  2,196 of rungs xs and s, 828 of m, 620 of l and 620 of xl.
- It does not pass, for one count: `re-runs` 40 of 40, the start-view floors' files of
  rungs xs and s, for want of structure truth.

**The whole import on the laptop, 2026-12-23, with the unscored files of rungs xs and s
counted.** The same folders, on the commit that builds the owner's second ruling of that
day. Every line the dry run prints is the line it printed before, and it prints one more:

- `held files not scored again` 1,765 of 2,196: the held files of rungs xs (850) and s
  (915) that the laptop did not score again, which the reported line already listed. The
  other 431 of those two rungs were scored again and are among the 644 of `re-scoring`.
- The 2,744 entries, the 65 reference records and the 382 declarations it wrote are byte
  for byte the files of the run before.
- It does not pass, for two counts now, both for want of structure truth: that one, and
  `re-runs` 40 of 40.

**The whole import on a host that holds the truth of rungs xs and s, 2026-12-23: the
rehearsal.** The owner's host, at the commit that recorded the first rulings of that day,
with the whole truth of the ten corpora of the two rungs fetched from the public dataset
and a held folder built from the staging store alone. **The dry run passed, for the first
time anywhere:** it exited with status 0, and its report says so.

- 2,744 entries written, and all land. Every check counts nothing. Each has the `of` it
  has on the laptop, but for the two that score again, which cover more here:
- `re-scoring` 0 of 2,196: every held prediction file of rungs xs and s, scored again by
  the benchmark's scorer, gives its landed score exactly. The reported line of files not
  scored again lists rungs m (828), l (620) and xl (620) and no file of rung xs or s, so
  the check built later that day, `held files not scored again`, would have counted 0 of
  2,196 there.
- `re-runs` 0 of 40: the start-view floors' files of the run made again are the landed
  results'.
- `reference re-scoring` 0 of 296, and `reference rows not computed again` 0 of 174; the
  130 rows of rungs m, l and xl are reported.
- Its list of what is not imported is, byte for byte, the list the laptop writes.

It also timed what nobody had timed outside the floors. From the two listings of when
each output was written, on a cloud host of eight virtual processors, one scoring process
at a time, in seconds a file (the median, and the largest where it differs much):

| | rung xs | rung s |
|---|---|---|
| a structure file | 0.58 | 0.91 (4.2) |
| a case-level ranking; a run-averaged score | 0.56 | 0.56 |
| a service graph | 0.53 | 0.54 |
| a per-trace ranking | 0.73 | 27 (29) |
| a call for a corpus's per-trace reference rows at one context length | 0.90 | 30 (33) |
| the topology row of a service graph | 0.53 | 0.53 |

Scoring the 2,196 files again took 42 minutes, the reference rows 5, the dry run 59 and
the whole job 67. Only the work per failed trace grows much with the rung. A per-trace
score is written under one name a rung and seed, so the listing shows the last one of
each: five of rung s are in it, and two gaps of 133 s and 938 s, which at the same rate
are 5 and 35 more.

**The same host again, late on 2026-12-23, at the commit that builds the count and the
hash: the run the entries are proposed from.** The owner's host for rungs xs and s once
more, started a few minutes after the two pull requests of that evening were merged, at
the head of the second, with the whole truth of the ten corpora and a held folder built
from the staging store alone. The dry run passed again, and this time it says everything
itself:

- All 24 checks count nothing, each with the `of` it had at the rehearsal: `re-scoring` 0
  of 2,196, `re-runs` 0 of 40, `reference re-scoring` 0 of 296, `reference rows not
  computed again` 0 of 174.
- `held files not scored again` 0 of 2,196, the count the rehearsal had to be read for.
- `written`: 2,744 entries, 65 reference records, 382 first benchmarking conditions and
  2,026 score files listed as not imported, together `sha256:5e722d7bcf8a2544…`, **the
  hash the laptop states.** Two hosts had not been compared by it before: they wrote the
  same import.
- Its list of what is not imported is byte for byte the laptop's and the rehearsal's.
- The host's own last command read the report, required each of these counts with its
  `of` and the hash, and ended with status 0.

It took 67 minutes, as the rehearsal did: set-up 7, the dry run 60, of which scoring the
2,196 files again 42 and the reference rows 5. A file took what it took at the rehearsal
to within a few hundredths of a second: a structure file 0.59 s at rung xs and 0.91 s at
s, a per-trace ranking 0.75 s and 27 s, a call for per-trace reference rows 0.89 s and
31 s.

**Rung m scored again, 2026-12-23.** The owner's host for rung m, at the commit of the
rehearsal, holding the truth of the five corpora of rung m and of no other rung. Its dry
run exits with status 1 by design, and its file expected that: `re-runs` (40 of 40) and
`reference rows not computed again` (174 of 174) need the truth of rungs xs and s. What
it adds is rung m:

- `re-scoring` 0 of 828: every held prediction file of rung m gives its landed score
  exactly.
- `reference re-scoring` 0 of 70: every reference row of rung m, computed again from
  truth, comes back as recorded.
- Every other check counts nothing, each with the `of` it has on the laptop.

So with the runs for rungs xs and s, 3,024 of the 4,264 held prediction files are scored
again, and none differs. In seconds a file on the same kind of host (the median, and the
largest where it differs much):

| | rung m |
|---|---|
| a structure file | 14 (35) |
| a case-level ranking; a run-averaged score | 0.62; 0.63 |
| a service graph | 0.79 |
| a per-trace ranking | 72 (74) |
| a call for a corpus's per-trace reference rows at one context length | 75 (80) |
| the topology row of a service graph | 0.61 |

Scoring the 828 files again took 3 h 9 min, of which the 500 structure files 2 h 19 min,
and the whole job 3 h 40 min. From rung xs to s to m a structure file goes 0.58, 0.91
and 14 seconds, and a per-trace ranking 0.73, 27 and 72.

**Rungs l and xl scored again, 2026-12-24.** Six more hosts of the owner's, one for rung
l and one for each seed of rung xl, started the evening of 2026-12-23 at the commit of
the rehearsal, each holding the truth of its own corpora and of no other. They were still
running when the entries were proposed and when they landed: by the owner's ruling (28)
they were not required first. All six ended that day. Each dry run exits with status 1 by
design, as rung m's did (`re-runs` 40 of 40 and `reference rows not computed again` 174
of 174), and each host's own last command required every count with its `of` and ended
with status 0.

- Rung l: `re-scoring` 0 of 620 and `reference re-scoring` 0 of 30.
- Rung xl, on each of the five hosts: `re-scoring` 0 of 124 and `reference re-scoring` 0
  of 6. Together 0 of 620 and 0 of 30.
- Every other check counts nothing, with the same `of` on all six hosts, and each host's
  list of what is not imported is, in canonical form, the list in this repository.

**So every held prediction file of the import has been scored again, and none differs:**
2,196 at rungs xs and s, 828 at m, 620 at l and 620 at xl, the 4,264 files the entries
name with a receipt. Every reference row that is computed from truth has been computed
again and comes back as recorded: 296, 70, 30 and 30. Nothing of the landed results is
trusted by extrapolation any more.

The five reports of rung xl are byte for byte one report: a report holds counts and names
no seed. What tells the hosts apart is what they wrote. Each host's reference rows are
under its own seed, and the structure files its listing names by hash are exactly the
distinct structure files the record's entries hold at that rung and seed: 500 of 500 at
rung l, 100 of 100 on each host of rung xl, and none that the record does not hold. (The
entries of rung l name 580 structure files, 500 of them distinct, and a file is scored
once.)

In seconds a file, from the listings as before (the median, and the largest where it
differs much). The host for rung l has sixteen virtual processors and each host for rung
xl thirty-two, one scoring process at a time on all of them:

| | rung l | rung xl, across the five hosts |
|---|---|---|
| a structure file | 116 (182) | 677 to 944 (1,081) |
| a case-level ranking; a run-averaged score | 0.6; 0.6 | 0.7; 0.7 |
| a per-trace ranking | 80 | about 140 |
| a call for a corpus's per-trace reference rows at one context length | 81 | not timed |

Rung l took 17 h 6 min in all, of which the 500 structure files 16 h 10 min. A host of
rung xl took from 19 h 29 min to 26 h 39 min (seeds 0 to 4: 19 h 29 min, 26 h 39 min, 24
h 32 min, 26 h 37 min, 21 h 29 min), of which its 100 structure files 18 h 50 min to 25 h
51 min: the median structure file takes 677 s on the fastest host and 944 s on the
slowest, on machines of one kind. The estimates the hosts were sized from were 22 h and
26 h, from the floors' 111 s and 728 s a file. A per-trace score is written under one
name a rung and seed, so at rung xl the listing times two rankings together (277 to 299
s) and one more with the file after it (137 to 146 s); a host of rung xl makes one
reference call, which the listing cannot time. From rung xs to s to m to l to xl a
structure file goes 0.58, 0.91, 14, 116 and 677 to 944 seconds, and a per-trace ranking
0.73, 27, 72, 80 and about 140.

## Proposing the entries

```
tbh import propose --root . --name predecessor-2026-11-14 --tree <folder> \
    --held <work folders> --staging <store> --passed <report.json> \
    --work <new folder> --now <time>
```

The dry run passes on a host that holds truth, and the entries are committed from a
checkout, which need not be that host. `tbh import propose` writes the import into the
checkout's `record/`, and **refuses unless it is given the report of a dry run that
passed and that wrote what this host is about to write.** It builds the import with the
writer, as the dry run does, and writes nothing unless the report

- is of this import, at the commit the import's table of sources names;
- made exactly the checks this checkout's dry run makes (`dryrun.CHECKS`), so that the
  report of a dry run of an earlier commit, which made fewer, is refused by the name of
  the check it did not make;
- counts zero under each of them, names nothing as not run yet, and says that it passed:
  every count is read, and the report's own word is not taken alone;
- states, as what its dry run wrote, the hash of what this host would write.

Then every prediction file an entry names has to be in the staging store, or nothing is
written. Then each entry lands through the record's own landing, which hashes its files
again and writes their receipts with the time given; the reference records and the first
benchmarking conditions are written through their own doors; the list of what is not
imported is written to `imports/<import>/not-imported.json`, in canonical JSON; and the
whole record is checked, as `tbh record check` checks it. Nothing is scored, and none of
the dry run's checks is made again: the hash says that they were made of these files. A
second run changes nothing. `--work` is a new folder for what an object-store staging
store hands over; a folder store leaves it empty.

What it wrote is proposed in a pull request, and has landed when the owner merges it.
The report is a file, and the command cannot tell who wrote it: where it came from is
said in that pull request.

**On the tag, 2026-12-23, on the laptop.** The dry run prints `written: 2744 entries, 65
reference records, 382 first benchmarking conditions and 2026 score files listed as not
imported`, together `sha256:5e722d7bcf8a2544…`. The writer alone, with nothing landed,
gives the same hash, and gives it again for a held folder built from the staging store
as a truth-holding host builds it. Given the rehearsal's report, the command refuses it
by name: that dry run did not make `held files not scored again`. Given the laptop's own
report, it refuses on the count, 1,765 of 2,196. So nothing can be proposed from either,
and no entry is proposed: a dry run of this commit has to pass on a host that holds the
truth of rungs xs and s, and state that hash.

The writing itself was tried once into a scratch checkout, with a stand-in for that
report (the laptop's, its two counts set to zero by hand, and used for nothing else): in
76 seconds it wrote the 3,741 files, byte for byte those the dry run wrote under its own
folder; `tbh record check` found 2,744 entries and no problem, and `tbh hygiene` nothing.

**The entries, proposed on 2026-12-24.** The command was given the report of the second
passing run of the host for rungs xs and s (*The dry run with the root-cause family*, the
run of late 2026-12-23): the file that host copied out, fetched from where it copied it
to and checked to be that object byte for byte, and no other file. It wrote the import
into this repository's checkout in 86 seconds, stating the same hash: 2,744 entries, 65
reference records and 382 first benchmarking conditions under `record/`, and the list at
`imports/predecessor-2026-11-14/not-imported.json`. Checked before they were committed:

- `tbh record check` finds 2,744 entries and no problem, and `tbh hygiene` nothing.
- Each of the 2,744 entries is, with its receipts taken out, the entry the laptop's dry
  run wrote. The other 997 files (the 550 `conditions.json`, the 65 reference records and
  the 382 declarations) are byte for byte that run's, and the list is the canonical form
  of the list the passing host wrote.
- 4,264 prediction files carry a receipt of the time the command was given: 3,545
  distinct files, 13.46 GiB, each hashed again from the staging folder at landing. The
  200 that the import does not hold carry none.
- Nothing else of the checkout changed: 3,742 new files.

They have landed when the owner merges that pull request. From then on the schema of
format 0 and that of a reference record cannot change, and the tests hold both.

**Landed on 2026-12-24.** The owner merged the pull request that day, and the 2,744
entries, the 65 reference records and the 382 declarations are in the record. On
2026-12-30 the owner confirmed both schemas as they stood on that pull request (43), so
the freeze the tests had held since the merge is the owner's too. Nothing under `record/`
is edited, renamed or deleted from here on, and neither schema file changes.

**Sizes.** The import is 3,741 files under `record/`, 90.9 MiB: 2,744 entries and the 550
`conditions.json` of their folders (88.9 MiB; an entry is 7 to 96 kB, 23 kB at the
median and 34 kB on average, and none reaches 100 kB), 65 reference records (1.7 MiB) and
382 declarations (0.3 MiB), in 6,958 folders; and the list of what is not imported, 235
kB in one line.
Compressed together they are 22 MB. By scenario: `structure-population` 62.5 MiB,
`rootcause-trace` 14.2, `rootcause-case` 8.5, `structure-sequence` 3.3,
`rootcause-servicegraph` 0.4.

## Choices approved as built

Two pull requests of the import each ended with a list of choices the build had made and
the owner had not ruled on. The owner approved both lists on 2026-12-08, as built.

**The inventory and the staging copy** (four choices, and a fifth of the same kind):

1. A prediction file that a tracked manifest names is entered under the earlier harness's
   hash even when the import does not hold the file; its entry does not land until the file
   is staged.
2. The path a run recorded for a file is `<run_name>/<key>` of the manifest that names it.
3. A file's compressed size is that of gzip at its usual level, and is reported only.
4. The fetch from the earlier object store is not a command of this harness: it lists what
   to fetch and checks what arrives.
5. A held file that no manifest names is hashed at the import (`hashed: at import`).

**The entry writer and the dry run** (eight choices):

1. The three wordings of a step's place: `replica:<name>` where its record names a
   replica's file, `off cloud` where it names something else, `no replica named` where it
   names nothing.
2. A freeze's time is the freeze file's own `frozen_at`, and its commit the one the score
   record names.
3. An entry's conditions are its test read's settings, with the values the validation read
   was given instead in the entry's freeze (as ruled on 2026-12-04).
4. The time spent is the wall clock of the entry's steps, and a step that two entries share
   is counted whole in each.
5. The dataset revision is the one the validation step's fetch records, or none where there
   is no one such record.
6. `not-imported.json` groups the files that are not imported by reason.
7. `table parity` compares the scorer's own axes only: a table's other columns are the
   lab's diagnostics, which an entry carries unscored.
8. The size of an entry, as measured.

The owner approved these on 2026-12-09, each as built. The account of each is where its
subject is: the per-sequence ones above, the root-cause ones in [root
cause](import-root-cause.md).

**The per-sequence entries:**

1. The check `deprecated fields` of the dry run, which was the build's addition.
2. The step name `reference-read` in the 150 floor entries of `structure-sequence`, and
   "reference" as the role word for the cell and the arm a per-sequence floor is laid over.

**The arms that read traces, at the case level:**

3. A sample-graph arm's conditions are the four settings the targets table gives its
   configuration (`reading`, `subtract`, `select`, `cap`) and the grain. The settings of
   the structure cell it reads are not in its conditions: they are named through the cell
   and its conditions digest, in the unscored block.
4. The steps of the cell a sample-graph arm reads (`prepare`, `training`, the validation
   steps and `freeze`) are steps of the arm's entry, and their time is in its spend with
   the arm's own export, rank and score, as for the cell's own entry. The cell's own test
   read is no step of the arm's entry.
5. Where two export records of a corpus are byte-equal, the export meant is the one record
   with the stated hash that recorded writing to the folder the rank record names, and the
   entry states that run as its export step. A hash that two records share with nothing to
   tell them apart still stops the configuration.
6. A control is compared with every method declared in its table, variant and grain. A
   setting that only one of the two states (as `select` and `cap` for
   `control/trace-earliest` beside `rca/tracerca`) is no difference of value: the pair is
   reported by the dry run and not counted under `controls beside methods`. This was the
   build's reading of "the methods a control is shown beside", and is now the owner's.

**The per-trace entries:**

7. A per-trace entry is written only where the import holds the ranking file, and the
   writer takes the file's size from it there. There is no tracked table of sizes, so a
   host that runs the whole import holds the 150 per-trace rankings among its held files,
   as it holds the external methods' 120.
8. `re-scoring` of a per-trace entry compares only the rows that are readings of the arm
   with the rows its ranking gives when scored again. The other rows of the score file
   (the five reference rows and the broadcast rows) stay carried as landed, and are
   verified when the reference records are built.

The owner ruled on these on 2026-12-17.

**The service graph of CausalRCA** (the list of its pull request):

9. Format 0's cut may say that the score step applied it (`applied_by: score`), and the
   format-0 reader holds the same order as the dry run's `timing`: such a freeze is
   earlier than the start of that score step. The PRD's acceptance scenario 11 has the
   clause for it since that day.
10. The freeze's time is the end of the `graph-freeze` run that wrote the freeze file, and
    its commit that run's, since the file states neither. The uncommitted changes of the
    earlier harness's tree are stated by `versions.harness`, as in the case-level entries.
11. The validation corpus's steps (the seed-0 export, the method's run and the case-level
    score, with the validation scoring and the freeze) are steps of each service-graph
    test entry, and their time is in that entry's spend. The method's run on seed 0 is
    counted whole in each of the four test entries of a rung and series.
12. `re-scoring` of a service-graph file compares the method's numbers only: each case's
    numbers at the cut, their mean and the two counts of cases. The deployment topology's
    row is carried as landed and is verified when the reference records are built.
13. A targets table with no entry is valid and is read as an import with no root-cause
    result. `tbh import targets` still refuses the first landed score file such a table
    does not name.

**Not as built:** an exploratory cell declared benchmarking conditions. The owner ruled
that it declares none: the six service-graph cells of CausalRCA, with four seeds each, are
imported as entries and get no row in a comparison table, and the dry run still reports
them among the cells with fewer than five seeds. Built so since that day.

**The earlier root-cause tables** (accepted as proposed, and built that day):

14. A table row is matched to entries by what the row states (the arm, the rung, and the
    series or the reading and subtraction), and a pooled file is tied to entries by its
    content, not by its name.
15. The six case-level groups that no earlier table reads (`control/rule`, `rca/baro` and
    `rca/rcd` at rungs l and xl) are reported and not counted as faults.
16. The pooled per-trace files of rows that are no run of an arm (the broadcast rows and
    the reference rows) are left for the reference records. Until those are built, the
    dry run keeps a line for them under `not run yet` and does not pass.

The owner approved these on 2026-12-18, each as built.

**The readings, the shared score and the table check** (the list of the pull request that
built the rulings of 2026-12-17):

17. Where the rename stops. This harness says `upstream-closure` and `upstream-only`
    wherever it names a reading itself. What the earlier harness wrote keeps its words: a
    folder of the tag, a row of a carried score file (`<arm>/hop0`), the scorer's own
    field `hop0`, a carried record's `readings` and `primary_reading`, the rows the
    scoring call gives when it scores a version-0 ranking again, and the registry's
    one-line note on an arm.
18. The 30 per-trace entries of `rca/trace` and `rca/trace-core` keep `score_record_row:
    <arm>/hop1` beside `row: <arm>/hop0`. It is a true statement of which row the landed
    score record summarised, although that row is taken out of the carried score and
    listed as deprecated.
19. The form of a shared score, in all three parts: `shares` declared in the targets
    table; a sharing entry stating every step of its arm's first entry, with their time
    counted whole in each; and the check `shared scores` as the only ground on which
    `closure` passes a score file in two entries.
20. What "not migrated" means. No entry carries a result of `upstream-only`. The check
    `table parity of root cause` may read the landed score files of that reading, and the
    rows taken out of a carried per-trace score, only to account for the earlier tables'
    rows and pooled files by content; they are reported under their own heading and never
    as an entry's numbers.
21. A row of an earlier root-cause table is given exactly one pooled file of its content
    that no other row has been given, since the earlier report wrote one file a row. A row
    left with no unclaimed file, and a case-level pooled file that no row gives back, are
    faults.
22. In the import a cell is exploratory where its written entries give fewer than five
    seeds, counted whether or not they land, so that a file missing from a staging store
    never makes a cell exploratory. The rule holds in every scenario, not the service
    graph alone.
23. The dry run's count of root-cause configurations is of roster entries'
    configurations, one for each pair of a roster entry and a landed score file: 1,010
    over the tag's 915 score files, since 95 per-trace files are two roster entries'.

The owner approved this on 2026-12-22, as built (the list of the pull request that built
the reference records):

24. Choice 20 extends to the two rows the scorer computed under `upstream-only` with no
    run of an arm, `control/trace-callees/hop1` and `floor/trace-topology/hop1`. The
    check `table parity of root cause` reads them from what the import took out of the
    carried score of the one arm the earlier report read, only to account for the earlier
    tables. They stay reported under that reading's own heading, and are in no entry and
    no reference record.

The owner ruled on 2026-12-23 on the list of the pull request that computed the
reference rows again from truth, and on when entries may be proposed:

25. Two checks stand in place of the line the dry run named as not run yet, `reference
    re-scoring` and `reference rows not computed again`, under those names, with the two
    scoring calls `reference_rows_trace` and `score_topology`. Accepted as written.
26. What the second check counts was changed. Computing the reference rows of rung xs
    again is test enough, and the rows of the other rungs are trusted by extrapolation: a
    row of rung s, m, l or xl that a host cannot compute is reported and not counted
    against the dry run's pass. A row of rung xs that is not computed, and any computed
    row that differs at any rung, still keeps the dry run from passing. Built that day.
27. The selection a per-trace reference row is computed on is taken from the first, in
    order of path, of the score files a record's rows were read from at that context
    length for which the import holds a ranking. Accepted as written.
28. A dry run that passes on a host holding the truth of rungs xs and s is enough to
    propose entries. Scoring the prediction files of rungs m, l and xl again is trusted
    by extrapolation and is not required first; where a host does score them, what it
    finds is reported. (That the dry run reports, by rung, the held files it did not
    score again was the build's own addition, so that a pass says what it trusted:
    accepted, 29.)

The owner ruled later on 2026-12-23 on the two things the list of the pull request that
recorded those rulings had left open:

29. The line that reports, by rung, the held prediction files that were not scored again
    here is kept as built: a reported thing and not a check.
30. The dry run itself counts a held prediction file of rung xs or s that it did not
    score again, so that it does not pass while any such file is unscored. A held file of
    rung m, l or xl that is not scored again stays reported and not counted, as 28 says.
    Built that day as the check `held files not scored again`, with the two rungs named
    once, in `dryrun.SCORED_AGAIN`.

The build of 30 made three choices the ruling did not state: the check's name, what its
`of` is, and that the reported line of 29 is left as it was. The owner accepted each on
2026-12-24, as built (34 to 36).

The owner decided the same evening, after the rehearsal had passed, how the entries are
written:

31. By a command of its own, `tbh import propose`, which lands everything through the
    record's own landing into the checkout. A dry run's report names what it wrote by one
    hash that does not depend on the time of the receipts, and the command refuses
    without a passing report that states the same hash and the same list of checks. The
    rehearsal ran the commit before, so a dry run of the commit that builds this has to
    pass on a host that holds the truth of rungs xs and s before entries are proposed.
32. The list of what is not imported is tracked at
    `imports/predecessor-2026-11-14/not-imported.json`, written by the same command,
    with a test that it lists exactly the tag's score files that are in no entry.
33. Naming a study, which the plan asks of the import ("one named study per family"), is
    left to the milestone that builds study plans. A study family's results land as
    entries at their own conditions and declare no benchmarking conditions; nothing
    names a study yet, and that stays open for the owner.

The build of 31 and 32 made six choices those decisions did not state. The owner accepted
each on 2026-12-24, as built (37 to 42).

The owner ruled on 2026-12-24 on the two lists of the pull requests that built 30, and 31
with 32, each choice accepted as built.

**The count of held files not scored again:**

34. The check's name, `held files not scored again`.
35. Its `of` is the held prediction files of rungs xs and s. A file the import does not
    hold is in neither number: there is nothing of it to score.
36. The reported line of 29 is left as it was, listing every rung. An unscored file of
    rung xs or s therefore shows both in the check's count and in that line.

**The hash of what a dry run wrote, and the command that writes the entries:**

37. What the hash covers, and how a thing is named in it. It covers every entry without
    its staging receipts, every reference record, every first declaration of benchmarking
    conditions and the list of what is not imported, and the import's name, repository
    and commit are among its items. An entry is named by its cell of the tag and not by
    its file, since the file's name carries the hash of its content, receipts and all.
38. The list of what is not imported is written in canonical JSON, one line, as the plan
    has every generated file.
39. The test of the list asks the whole of 32 of the fixture's tag. Of the repository's
    own list it asks what can be asked without the tag: canonical JSON, the import and
    commit it names, no file twice, and none that a landed entry carries. That it lists
    every other score file of the tag is the dry run's `closure`, on a host that holds
    the tag.
40. The report of the dry run that passed is not kept in the repository. The command
    cannot tell who wrote a report, and where it came from is said in the pull request
    that proposes the entries.
41. The command makes none of the dry run's checks again, and checks the whole record
    after writing. Entries written before a landing was refused are left for whoever ran
    it to remove.
42. `--work`, a new folder that only an object-store staging store uses, is required like
    every argument.

The second of those lists also said that format 0 and the format of a reference record
cannot change once the first entry lands. The owner noted it, and that is no
confirmation: the owner confirms both schemas on the pull request that proposes the
entries.

The owner merged that pull request on 2026-12-24 and ruled on 2026-12-30:

43. **Both schemas are confirmed as they stood on the pull request that proposed the
    entries:** entry format 0 (`src/tbharness/record/formats/schema-0.json`, last changed
    on 2026-12-09) and the reference record's (`src/tbharness/record/reference-0.json`,
    last changed on 2026-12-22). This is the confirmation withheld on 2026-12-24, and
    both are frozen.

## Not built yet

The five scenarios the owner ruled on 2026-12-06 in place of two are named since
2026-12-07 ([five scenarios](five-scenarios.md)), and every entry the import writes sits
under one of the five names, and every family of entries is written: the service graph of
CausalRCA (`rootcause-servicegraph`) since 2026-12-09, the arms that read traces at the
case level since 2026-12-07 and per failed trace since 2026-12-08 ([root
cause](import-root-cause.md)). The comparison with the earlier root-cause tables is built
since 2026-12-17, and the reference records since 2026-12-18 ([reference
records](reference-records.md)): the dry run writes them and makes the earlier tables'
rows that are no run of an arm again from them. Since 2026-12-22 a recorded reference row
is computed again from truth where it is held, and the dry run names nothing as not run
yet. What was left was not a thing to build but a host to run on: the laptop holds no
structure truth, so `re-runs` and `held files not scored again` count there. No entry and
no reference record was to be proposed, and nothing written under `record/`, before the
dry run passed on a host that holds every file and the truth of rungs xs and s (owner's
ruling, 2026-12-23; until then the bar was the truth of every rung). It passed on such a
host twice that day: at the commit before the command that writes the entries was built,
and again at the commit that holds it, with a report that states the hash of what it
wrote. The entries were proposed from that report on 2026-12-24 (*Proposing the
entries*).

The entries landed that day, and the owner confirmed both schemas on 2026-12-30 (43).
Rungs l and xl, which were trusted by extrapolation and not required first (28), have
been scored again since, with rung m: every held prediction file of every rung gives its
landed score (*The dry run with the root-cause family*, its last part).

Nothing of the import is left to build or to run. Two things stay open beside it:

- **Naming a study,** which the plan asks of the import, is left to the milestone that
  builds study plans and is the owner's until then (33).
- **Where the prediction files are published.** The entries name 3,545 distinct files by
  hash, and each was checked in a staging store at landing. Copying them to where anyone
  can fetch them is the publishing command's work, not the import's.
