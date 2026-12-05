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
- `classification.toml`: what each argument of the earlier harness is to this one. The owner
  ruled on it twice on 2026-12-04 and on its last two open rows on 2026-12-05. No row is
  open.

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
```

`export` writes the commit's tracked result files to a folder, with `git archive`: the
clone's working tree, with its untracked run folders, is not read. `index` lists every run
record by command and argument; the index holds local paths among the earlier arguments'
values, so it is written outside the repository and never tracked. `classify` checks the
table against the tag and prints how many arguments fall in each class.

At the tag there are 8,256 run records of 32 commands, with 386 pairs of command and
argument under 145 distinct names. The draft classifies all of them.

## Version 0, as the import defines it

Version 0 of an adapter is never run. Its settings are the ones the imported results carry,
and the rules below go with them. Each was read from the earlier harness's source and plans
at the imported commit, and each is the owner's ruling, of 2026-12-04 or of 2026-12-05.

- **The seed is a coordinate, not a setting.** `seed` is one name with three meanings there.
  In the freeze and fetch commands it is the corpus's seed. In the floors and the external
  methods it is the seed of a uniform sample that no landed run used. In the training, sweep
  and probe commands of the reference method it is the run's random seed: the model's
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
- **The 20 training arguments are settings** of every roster entry that reads the reference
  method's sequence model. A floor or an external method reads no model and carries none.
- **`shapley_sequences` is a setting and never a condition.** The Shapley probe has a sample
  of its own, the same at validation and at test; the earlier sweep records it under this
  name and the probe's test read as `num_sequences`.
- **`cells_sequences` is a setting.** A cell with the reference method's own cut is cut from
  the stored per-sequence matrices, so the number of sequences stored changes its result.
- **Score-side arguments are not carried.** What a landed score depends on is stated by the
  score's own output, which an entry holds whole.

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
**Nothing of the root-cause scenario is imported yet:** its roster and its entry writer come
first.

## From a landed cell to an entry

A landed cell is a folder with an `annotate.json`: one roster entry, at one grain, on one
corpus, scored. The entry writer (`importer/entries.py`) walks from it along links the
earlier harness recorded, and no others:

1. the score step names the folder it read; the one run record of the corpus that wrote to
   that folder is the **test read**;
2. the test read names its **freeze** file and the cut it applied to the cell; the freeze
   file, the score record and the test read must state the same cut;
3. the freeze run names its validation tables; the run that wrote each is the **validation
   scoring**, and the run that wrote what it read is the **validation read**.

A freeze names a validation table twice: its run record gives the table's folder, and the
freeze file gives the SHA-256 of the table's bytes. Where the folder is one a run of the
corpus recorded writing to, the folder is the link (the floors). Where the freeze ran on
another machine over a copy of the table, the folder is one that no run wrote to, and the
hash is the link: the one validation scoring of the corpus whose table, among the held
files, has exactly the bytes the freeze states. The validation-scoring step of such an entry
carries that hash (`val_table`). No table that matches, or two, and the cell is not walked.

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
it pushed to its object store it did track a manifest (`artifacts.json`): every file with its
size and the SHA-256 of its bytes, and never a location. Where such a manifest names a
prediction file, the entry carries that hash (`hashed: by the predecessor`), whether or not
the import holds the file, and names the manifest among its source records. A file that no
manifest names is hashed at the import, if it is held, and the entry says so; a file that is
neither is `held: false` with the reason.

Two families are written so far: **the floors** and **the external methods**. A cell of
another family is listed in `not-imported.json` with that as its reason, and so is a
per-sequence score, until it is settled how version 1 produces per-sequence predictions.

## The external methods

The earlier harness ran three published methods from outside the reference method's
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

## Study families

The earlier harness kept its main results in one folder of its tree and each study family in
a folder beside it: the start view, the context family, the view order and the sensitivity
reads. The import walks every one of them. A study's result is written like any other: it
sits at the coordinates of its roster entry's main result and at other conditions (the
start-view floors differ by `ordering = start`), so both are current and neither supersedes
the other. A study's entries set no benchmarking conditions, and they are checked against
the study's own tables.

Of the four, the start view holds floors, and they are written. The context family holds
the reference method's arms only. The view-order and sensitivity folders hold no landed cell
and no score file: the first is a statistic of the data with no method behind it, the second
is validation reads from which nothing was frozen. Nothing of those two becomes an entry.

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
| `not walked` | a cell of a written family whose records could not be followed |
| `landing` | an entry the record's landing refused |
| `closure` | a landed score file of the tag in no entry and no list, or in two places |
| `timing` | an entry whose freeze is not earlier than the start of its test read |
| `digest` | an entry not under the digest of its own conditions, or not reproduced byte for byte by a second writing |
| `one conditions` | a roster entry under more than one conditions digest at one rung and grain |
| `benchmarking conditions` | a roster entry in a block of a table whose imported entries are not at one set of conditions, or whose first declaration the record refused |
| `two reads` | an entry whose validation and test reads were given different values of a setting the table does not list as one that may differ |
| `places` | an entry that holds a local path, a device or a host name |
| `cut parity` | an entry whose saved ranking, cut at the imported cut by this harness, is not its saved prediction |
| `table parity` | a number of the earlier harness's tables that the entries do not give back, bit for bit: a seed's value, or the five-seed mean, spread or a quantile this harness computes. Also an entry that no table holds a row of |
| `re-scoring` | a held prediction file that, scored again by the benchmark's scorer in the scoring environment, does not give its landed score exactly |
| `inventory` | a prediction file that a tracked manifest of the earlier harness names and that is not in the staging store under the hash the manifest states, or a held file that is not the content its manifest names |

The earlier harness wrote more than one table from the same results (the external
methods' rows are in none of the main tables). `table parity` finds a table by its own run
record, which names the result folder it was written from, the rung and the variant, and
compares an entry with every table that holds its row.

`re-scoring` is asked only where `--truth` holds the corpus (`<rung>/<variant>/seed=<k>` with
its `graphs` folder), so the dry run is run on a host that holds truth and has the scoring
environment built. A score is compared as it is written, so an integer is not a float.

The import sets each roster entry's first benchmarking conditions: the conditions of its
imported main results, one declaration per entry and block of a table (a rung, a variant and
a grain), written through the record's own door under `--out`, with the import named as what
declared them. A later benchmarking plan that names other conditions for the entry and block
must say that it replaces them. Results of a study family declare none.

Two things are printed that are not checks: how many entries hold a setting whose value at
the validation read was another one, by setting; and the saved predictions, by where their
hash comes from, with their size by rung as they are and compressed.

A file that a manifest names and the staging store does not hold is listed in
`to-fetch.json`, with the hash and size the manifest states and the place its test read ran.
Where those files are kept is not in this repository. Whoever holds them fetches each,
checks it against the listed hash, and puts it in the staging store; the dry run is then run
again. An entry whose file is not staged does not land, so the dry run cannot pass around a
missing file.

On the tag (2026-12-05), with the floors' prediction files of the three smallest rungs held
on the laptop, those of the two largest fetched into the staging store, and the external
methods' files fetched from their replicas' output folders: 1,720 landed cells (1,110 of
the main results, 210 of the start view, 400 of the context family), 180 entries, 6,365
landed score files of which 360 are in an entry and 6,005 are listed. Every count is zero,
and the command exits with status 0.

- 120 entries are floors (100 of the main results, 20 of the start view) and 60 are the
  external methods' (20 each, the two smallest rungs, both grains).
- `inventory` covered the 360 prediction files of the 180 entries. 80 carry a hash the earlier
  harness recorded (the floors at rungs l and xl) and 240 were hashed at the import: 120 of
  the floors at xs, s and m, which ran on the laptop and were never pushed, and the external
  methods' 120. **40 are not held:** the start-view floors ran on the laptop too, from a
  scratch folder that is gone, and they are in no folder of the earlier object store
  (checked against a full listing on 2026-12-05). Those 20 entries say so and cannot be
  re-scored.
- `cut parity` compared the 160 entries whose files are held, and `table parity` 896 numbers
  over every table written from an entry's result folder.
- `re-scoring` compared 200 files with truth held for rungs xs and s: both scored objects of
  the 40 floor entries and the 60 external entries there. The floors' 40 files at rung m were
  compared on 2026-12-04; rungs l and xl wait for a host that holds their truth.
- 32 first benchmarking conditions were declared: the two floors at both grains on the five
  rungs, and the three external methods at both grains on the two rungs they landed on.
  `tbh record check` on the scratch record then finds 180 entries and no problem.
- 120 entries hold a validation value of `num_sequences` in their freeze: 90 floors (every
  rung above the smallest) and the 30 external entries of rung s.
- The 320 held files are 891 MB as they are and 67 MB compressed. At the largest rung the 40
  files are 437 MB and 25 MB, 17 times smaller.
- An entry is 17 to 87 kB, 29 kB on average.

## Not built yet

The other families, in the main results and in the study families that hold them: the
reference method with its baselines, and root cause. No entry is proposed, and nothing is
written under `record/`, before every family is written, every check passes and the owner
has reviewed the schema of entry format 0.
