# The chain: from a plan to a result

A result is planned before it is run, run on at least two hosts, and landed as one entry.
This page follows it through. [The barrier](barrier.md) says why two hosts, and
[the results record](record.md) says what an entry is.

## A plan

A plan is a dated file in the repository, `plans/<YYYY-MM-DD>-<slug>.toml`. It states what
will be run and, before any run, the rule by which every choice is made on validation.
Every field is required; nothing has a value written in code.

```toml
scenario = "structure-population"
benchmark = "0.3.0"
rungs = ["xs"]
variants = ["latent"]
require_committed_freeze = false
method_hosts = "one"            # one | split
longest_wait_minutes = 60       # how long a host waits for another
poll_seconds = 30

[environment_build]             # the caps of an adapter environment's build
memory_gib = 6
processes = 4096
minutes = 30

[[entries]]
entry = "floor/bigram/none/frozen"
adapter_version = 1
mode = "benchmark"              # benchmark | study
grains = ["request", "session"]
seeds = [0, 1, 2, 3, 4]
data = "whole"
budget = "no budget stated"     # or { amount = 2.0, unit = "hours" }
cut = { rule = "strictly-above", values = [0.0, 0.01, 0.05, 0.1] }
replaces_benchmarking_conditions = false

[entries.fixed]                 # with the grain and the data, the entry's conditions
ordering = "end"
num_sequences = 0
sequence_sample = "head"
max_len = 64

[entries.sweep]                 # settings chosen on validation, each with its values

[entries.select]                # how the winner is picked
rule = "arg-max"
object = "type-level"
metric = "directed.f1"
ties = [{ by = "cut", prefer = "larger" }]

[entries.rerun]                 # the re-runs this plan declares
versions = []                   # of results from these adapter versions
entries = []                    # of these entries, by content hash

[entries.caps]                  # the limits of each method process
memory_gib = 4
processes = 512
seconds = 900
threads = 2

[entries.estimates]             # what it is expected to use
memory_gib = 1
seconds = 60
```

An entry that emits scores has a cut, and the plan lists its candidate values. An entry
that emits a graph has `cut = "none"`. Where nothing is swept and there is no cut,
`select = "none"`. The tie-breaks name every swept setting and the cut, so that no choice is
left to the order in which candidates were scored.

```
tbh plan resolve --root . --plan plans/<plan>.toml
```

labels every point of the plan, one per rung, variant, grain and seed of each entry:

| Label | Meaning |
|---|---|
| `run` | Nothing has landed at its coordinates |
| `reuse` | A result of the plan's adapter version has landed, or a record that the point was not run under that version. It is not run again; a later plan declares the re-run by the entry's hash |
| `rerun` | A result has landed and the plan declares the re-run. Each entry the re-run writes supersedes the current entry of its own split folder |
| `needs-declared-rerun` | A result of another adapter version has landed and the plan declares nothing. The point is not run; the plan's other points are |
| `refuse` | A result of a later adapter version has landed |

What has landed at a point is its *state*: its current `test` entry where there is one,
and its current `val` entry otherwise. Split `val` holds only a point that stopped before a
freeze could be written, so an entry there is always a record of a point not run. A
re-run's entry supersedes the current entry of the split folder it lands in, at `val` as at
`test`, and no link is made from one split folder to the other. So a declared re-run of a
point not run at `val`:

- that ends well lands a `test` entry that supersedes nothing, and the not-run entry stays
  the current entry of the `val` folder; the point's state is the `test` entry from then on;
- that fails at validation again lands a `val` entry that supersedes the earlier one.

A declared re-run of a scored point that fails at validation adds a `val` entry beside it,
and the point's state stays its scored `test` entry. That entry is the one the plan names,
so the same plan, resolved again, labels the point `rerun` again: such a re-run is tried
again each time its plan is run, with no new plan, until one ends well (*Choices approved
as built*, 12). The plan then says so: the reason `tbh plan resolve` gives for the label
goes on `; the re-run was tried once before and failed at validation (1 under this plan),
last recorded in <file>: <reason>. The scored entry is still the point's state, so the
re-run is tried again`. An attempt is a record at `val` whose own plan declares the re-run
of the point's state, whichever plan that was; a record of a point not run that was there
before the scored entry is not counted.

A plan is refused as a whole, naming the fault, if it leaves a declared setting of the
adapter neither fixed nor swept; if it states no rule for the cut of an entry that emits
scores; or if it is a benchmarking plan that names other conditions than an entry's block of
a table has declared, without saying that it replaces them. A study plan is never refused on
that last ground.

## A description

```
tbh describe --root . --plan plans/<plan>.toml --out <file>
```

writes one description of the run the plan asks for. For each host the run needs, numbered
and never named, it lists the environments to build, the inputs to fetch, and the host's
steps in order: which of them read truth, the exact command of every method process with
every setting explicit, both caps with their estimates, and the waits. It names no host,
account or storage location. A description that would put a method step and a truth-reading
step of one corpus on one host, in either order, is refused, naming the step.

A method host never holds truth and a truth host never runs a method, so every run has at
least one of each. Which steps a host has follows from the plan:

| | The method host | The truth host |
|---|---|---|
| **A setting is chosen on validation** (a swept setting, with or without the cut) | reads validation once per candidate and sends the scores on; waits; reads test with the chosen settings; sends on | waits; fetches truth; cuts and scores every candidate; applies the plan's rule; writes the freeze; publishes the chosen settings; waits; cuts at the frozen value and scores |
| **Only the cut is chosen** | reads validation and sends the scores on; writes the chosen settings, which are empty; reads test; sends on. It waits for nothing | waits; fetches truth; cuts and scores at every value; applies the plan's rule; writes the freeze; waits; cuts at the frozen value and scores |
| **Nothing is chosen** | writes the freeze, which needs no truth; reads test; sends on | waits; fetches truth; scores |

With `method_hosts = "split"`, the first method host stops after its validation reads and a
third host, also a method host, waits for the chosen settings and reads test; where only
the cut is chosen it waits for nothing. A plan that requires committed freezes is always
split, and every point of it waits for its chosen settings (*An entry that chooses only its
cut*, below).

## The transfer store

The hosts of a run pass files to each other through a transfer store. Its location, a folder
or an object-store prefix, is given to each host when it starts and is recorded nowhere.
Files are kept by content hash. A set of files that one host hands to another is announced by
a pointer written last, and a waiting host polls for it, fetches what it names, and checks
every hash.

| Area | Holds | A method host | A truth host |
|---|---|---|---|
| `to-method` | The chosen settings | reads | writes |
| `from-method` | Prediction files, step manifests, environment locks | writes | reads |
| `results` | Freezes, sweep tables, validation score documents, proposed entries | no access | writes |

Two things from truth reach a method host: the chosen settings, which are values the plan
itself listed, and nothing else in this scenario. Where only the cut is chosen, nothing
does. The cut, the scores and what the choice was
made on stay in an area a method host is never given. With an object store, the three areas
are three prefixes, and giving each host's credentials only its own areas is the store
owner's set-up.

## Running a host

```
tbh job exec --root . --description <file> --host <n> --store <location> \
    --place replica:<name> --work <folder> --cache <folder>
```

carries out one host's steps in order. `--place` is `replica:<name>`, or `off-cloud` for a
machine that is not a cloud replica; every step's manifest carries it. The host's marks are
checked before every method process and before any truth is fetched, as always.

A run resumes from the store. A crossing that has been announced is done, whoever announced
it, so the same line run again skips what was sent and goes on, on that machine or on a new
one given the same number. A wait that passes `longest_wait_minutes` ends the host cleanly,
with exit status 0 and the words `waiting for another host`; nothing is lost.

A method process that is stopped at a cap, or fails, leaves no result. Its point is recorded
as **not run**, with the reason, and the run's other points go on. The host does not end
as if nothing had happened: its report lists every point of its part that is not run
(`not_run`), `tbh job exec` names each of them in its last lines, and its exit status is
then 3, where a clean end and a wait are 0 and a refusal is 1.

```
not run: <point>, at split val: val-predict ended with exit status 3
    not run: val-predict ended with exit status 3 (<roster entry>):
    <the last the process wrote to its standard error>
    this was a declared re-run of <hash>, which stays the point's state; the same plan, run again, tries the re-run again
host 1 of <run>: complete, with 1 point not run
```

What the process last said is printed on the host that ran it and stays there: the reason,
in fixed words, is all that is sent on and all an entry holds. The truth host, which
records the point, ends the same way without those lines. The list is read from what the
run has kept, so a host that is started again says it again. The third line is printed
where the record lands at `val` beside a scored entry that a declared re-run was to
supersede.

Where the process ended by a kill (exit status 137), the second line also says what the
runtime's memory flag did, after the roster entry: `; the runtime's memory flag was set at
the first look`, `was set after asking again 3 times, 0.2 s apart`, or `was not set after
asking again 15 times, 0.2 s apart`. The runtime reports that a process was killed at its
memory cap and that it exited as two events, in no fixed order, so the harness asks again
for a moment (15 times, 0.2 s apart) before it calls the end a plain failure with exit
status 137. The count is a diagnostic and decides nothing: it shows whether the flag comes
late or not at all. It stays on the host that ran the process; the reason sent on is in the
same fixed words as before (`was stopped at its memory cap`, or `ended with exit status
137`). A failed environment build says the same after its `stopped for memory` or `exit
status 137`.

A refusal stops a host: a file that is not the content its manifest names, a host that
holds what it must not, a scoring program that fails. One refusal is no stop: where only
the cut is chosen and validation cannot be scored after the test read was made, the point
is recorded as not run (*An entry that chooses only its cut*).

## The freeze

The freeze is written before test is read, or, for an entry that chooses only its cut,
before test is scored. It has two parts.

- **The chosen settings** are the values picked from the plan's lists, with the coordinates,
  the plan's hash and the adapter they were picked for. They have a content hash of their
  own. They are the only part given to the method process that reads test.
- **The freeze** names the chosen settings by that hash and adds the cut, what the choice was
  made on (the sweep table, the validation predictions and their scores, each by content
  hash), the code versions and the time. No method process is ever given it.

The test read fetches the chosen settings by the hash the truth host published, and its
manifest names that hash. That link is what orders the freeze before the test read; the two
recorded times come from two clocks and are kept as information. Before the process starts,
the chosen settings are checked again: they are for this point, and every value in them is
one the plan listed.

Where only the cut is chosen, the chosen settings are empty and the method host writes them
itself. The freeze, written later on the truth host, names the same settings by their hash,
and a second link orders it: the step that scores test reads the cut from the freeze and
names the freeze by its content hash.

Where a plan sets `require_committed_freeze`, the test read also refuses unless its checkout
holds the freeze under `record/_freezes/`, in a commit that has been pushed. `tbh job collect`
(below) writes each such freeze at the path it is committed at.

## Landing

```
tbh job collect --description <file> --store <location> --out <folder>
tbh land --root . --entry <folder>/entries/<entry>.json --staging <folder>/staging
```

`tbh job collect` fetches every proposed entry the truth host has kept, with its prediction
files, the lock of every environment its steps ran in, and what its freeze names of its
choice, the sweep table and the validation score documents, each checked against its
content hash. It prints the `tbh land` line of each and lands nothing itself. Landing is
then as [the record](record.md) describes: the entry is checked, its files are hashed
again, the plan it names is read for the re-run declaration and for the rule of the choice,
which is applied again to the sweep table, and the entry is written into `record/` for a
pull request, with the table and the score documents under `record/_chosen_on/`.

The truth host writes each validation score document in canonical JSON, so that the file's
hash is the hash the sweep table and the freeze name it by. The table and the documents
cross with the freeze, so a truth host that is started again after the freeze has them,
and they are items of the point's result with the entry. The validation predictions stay
in the transfer store and reach neither the staging folder nor the record.

## Choices approved as built

The pull request that built the chain ended with a list of choices the build had made. The
owner approved the first two on 2026-12-09, as built, those of the cut-only order and of a
validation read on 2026-12-18, and those of the split-folder rule on 2026-12-22, ruled on
2026-12-23 on two things that rule had left open, and accepted the same day the three
choices the build of one of them made.

1. **A step is a method process or the harness's own.** A step of a format-1 result is
   either a method process, named `<adapter>:<roster entry>` and stating its isolation, or
   a step of the harness's own, named `tbharness:<step>` and stating none. A step on the
   truth side is always the harness's own. That includes the method host writing the
   freeze itself where nothing is chosen on validation.
2. **"Not run" is an entry.** A point whose method process was stopped at a cap or failed
   is an entry at its own coordinates, with every score `{"not_run": <reason>}`, no
   prediction held and the truth host's note as its last step. A validation failure lands
   at split `val` and a test failure at `test` with its freeze. One failed candidate makes
   the whole point not run, and only a later plan that declares the re-run supersedes it.

Approved on 2026-12-18, as built (the list of the pull request that built the cut-only
order, and the wording of the PRD's sentences for it: Non-Negotiable 8, Behavior steps 3,
5 and 7, acceptance scenario 11):

3. **Landing asks the second link of every entry that chose only its cut** (a freeze with
   a cut and no chosen value), whatever plan ran it, and of no other kind.
4. **"Validation cannot be scored"** means, for an entry that chooses only its cut, a
   prediction the scenario refuses as no input of the scorer, or a scoring call that
   raises `ScoringFailed`. Every other fault still stops the host.
5. **The reason a not-run entry holds is one of the fixed sentences.** What the scorer or
   the scenario said stays in the truth host's note file and reaches no entry.
6. **A not-run entry whose validation could not be scored after the test read is at split
   `val`,** and the test read shows in its steps. It was approved as stating no
   `test_read_started`; the owner ruled the same day that `test_read_started` follows the
   test read, so such an entry now states when that read started ([the
   record](record.md), *Choices approved as built*).
7. **There are no validation entries.** A validation read is a step of its point's test
   entry, in both formats. Split `val` holds only a point that stopped before a freeze
   could be written. The plan's "validation and test entries" is read that way.

Approved on 2026-12-22, as built (the list of the pull request that built the split-folder
rule), with the wording it proposed:

8. **A failed re-run of a scored point does not show in its place.** When a declared
   re-run of a scored point fails at validation, the earlier scored `test` entry stays
   the point's state and the tables go on showing it; the new not-run entry lands at
   `val` beside it.
9. **Landing checks only the entry's own split folder** and does not look into the other
   one. A first `test` entry lands at a point whose `val` folder holds a not-run record
   whether or not the re-run is declared. "Occupied coordinates" in acceptance scenario
   24 means the split's own folder.
10. **A point's `supersedes` in a description is a mapping by split.** A description
    written before that change is refused by `describe.check`, naming the point. The
    description's format number stays at 1.
11. **The label of an undeclared point over a not-run record stays `reuse`,** and says
    what the landed entry is: the reason `tbh plan resolve` prints is `<file> (adapter
    version N) records that the point was not run; it is not run again unless a plan
    declares the re-run by the entry's hash (rerun.entries)`, and the table of labels
    above says the same of `reuse`. Built on 2026-12-22. The four sentences proposed with
    it (the PRD's Edge Cases on concurrent access and on idempotency, acceptance scenario
    12, and the plan's record layout) were approved as proposed and applied by the owner.

Ruled on 2026-12-23, on two things the split-folder rule had left open:

12. **A declared re-run of a scored point that fails at validation is tried again each
    time its plan is run,** with no new plan. Kept as built: the scored `test` entry is
    still the point's state (8) and is the entry the plan names, so the plan labels the
    point `rerun` again. A re-run that fails at test is not: its not-run entry supersedes
    the scored one at `test` and becomes the point's state, which the plan does not name.
    The PRD's sentence on running a plan a second time said that a declared re-run "is
    not run again"; the exception for this one case was proposed, and the owner approved
    it as proposed and applied it the same day. The owner also asked that such a failure be made visible, since a host
    ended `complete` with exit status 0, its report dropped the method's last output, and
    `tbh plan resolve` gave the ordinary `rerun` reason with no word of the earlier
    attempt. Built the same day (*Running a host*; *A plan*): a host names every point
    not run in its last lines and ends with exit status 3, the host that ran the process
    prints what it last said, and the plan's reason counts the attempts that failed. The
    build made three choices the ruling did not state (14 to 16).
13. **Where landing reading the plan meets 9.** A re-run is declared by the hash of a
    point's state, and the state may sit in the other split folder. Occupancy and
    supersession stay within the entry's own split folder; landing reads the point's
    state only to ask the plan whether it declares the re-run. Confirmed as proposed, and
    built the same day with keeping what a freeze names ([the record](record.md),
    *Landing*).

Accepted later on 2026-12-23, as built (the three choices the build of 12 made):

14. **`tbh job exec` exits with status 3 for any point of the host's part that is
    recorded as not run,** not for a failed re-run alone. A first run whose method
    process is stopped at a cap ends its host with that status too.
15. **The status is 3,** apart from 0 (a clean end), 1 (a refusal) and 2 (a line that does
    not parse).
16. **A failed attempt at a declared re-run that was made under another plan is counted
    with this plan's own,** and the reason says how many were under this plan.

## An entry that chooses only its cut

Most roster entries of the first day sweep nothing: the one thing chosen on validation is
the cut, and the harness applies the cut itself in the score step. Such an entry's chosen
settings are empty, so the method process that reads test is given nothing that depends on
the truth host.

**Ruled by the owner on 2026-12-09, and built on the owner's word of 2026-12-17,** which
authorised the PRD's sentences for it and accepted both proposals below: for an entry that
chooses only its cut, the freeze is ordered against test scoring, not against the test
read.

- *Which entries.* An entry whose plan sweeps no setting and states a rule for the cut,
  in a plan that does not require committed freezes. The description says which order a
  point's freeze is held to (`freeze_before`: `test-scoring` or `test-read`). An entry with
  a swept setting waits as before. An entry that chooses nothing at all (no sweep, no cut
  rule) runs straight through as before, and the method host writes its freeze.
- *The method host* reads validation, sends it on, writes the chosen settings in a step of
  its own (`chosen-settings`: they follow from the plan alone), reads test and sends it on.
  It waits for nothing, and the truth host publishes nothing to it.
- *The truth host* scores validation at every value of the plan's list, applies the rule
  and writes the freeze, as for any point where something is chosen; then it scores test.
  The step that scores test reads the cut from the freeze and from nothing else: asked
  before the freeze is written, it refuses.
- *The links.* The test read's manifest names the hash of the chosen settings the method
  host wrote, and the freeze names the same hash, as for any result. The second link is on
  the truth side: the step that scores test names the freeze by its content hash, and the
  freeze names what it was chosen on, which is validation only. **Landing refuses** an
  entry that chose only its cut (its freeze holds a cut and no chosen value) whose last
  step does not name its freeze by that hash, or whose freeze names a prediction that no
  step wrote as a validation prediction.
- *A plan that requires committed freezes* keeps the order against the test read for every
  entry, this kind included: its method host waits, and its test read refuses unless its
  checkout holds the freeze in a pushed commit. A commit is asked for where a claim has to
  show to an outsider that the choice was fixed before anything of test existed.
- *A failure, in three cases.*
  The validation read fails or is stopped: the method host knows at once, makes no test
  read, and the point is not run at split `val`, as before.
  The test read fails or is stopped: the truth host still scores validation and writes
  the freeze, and the point is not run at split `test` with that freeze, as before.
  The validation read and the test read both end well and validation then cannot be scored
  (its prediction is not in the scorer's input shape, or the scoring program fails on it),
  so that no freeze can be written: the truth host never scores test. The point is not
  run at split `val`, with the reason. Its entry states the test read as a step, and when
  that read started (`test_read_started` follows the test read, not the split), so that
  the record shows that test was read once at these coordinates and was never scored, and
  the truth host's note names the test prediction it was sent by hash. The unscored test
  prediction is not kept, staged or published. A later read at those coordinates is a
  re-run that a plan declares, as for any point not run. What the scorer or the scenario
  said of the fault stays on the truth host, for whoever looks; the entry holds the reason
  in fixed words.

## What is not built yet

- A training stage, and a trained model shared by several roster entries. The floors train
  nothing, so every method step so far is one `predict`.
- Files an adapter declares to be fetched before it runs.
- A share of the corpus, for a study of the amount of data.
- Root-cause ranking, whose method reads case folders that an export step builds.
- Keeping the validation predictions a freeze names. They stay in the transfer store's
  from-method area and are not kept, by the owner's ruling of 2026-12-22. The sweep table
  and the validation score documents are kept since 2026-12-23
  ([what a freeze names](validation-artefacts.md)).

## Checking the chain

`tests/test_chain.py` runs both routes across hosts that are simulated by separate marks
folders, with no container runtime and no scoring environment. The test workflow runs the
method steps in real containers, and `checks/chain_public.py` runs the whole chain on the
public smallest rung for both floors, scores with the benchmark's own scorer, and requires
the chosen cut and both scores of each result to equal the earlier harness's landed numbers
exactly.
