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
| `reuse` | A result of the plan's adapter version has landed. It is not run again |
| `rerun` | A result has landed and the plan declares the re-run. The new result supersedes it |
| `needs-declared-rerun` | A result of another adapter version has landed and the plan declares nothing. The point is not run; the plan's other points are |
| `refuse` | A result of a later adapter version has landed |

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
| **Something is chosen on validation** (a swept setting, or the cut) | reads validation once per candidate and sends the scores on; waits; reads test with the chosen settings; sends on | waits; fetches truth; cuts and scores every candidate; applies the plan's rule; writes the freeze; publishes the chosen settings; waits; cuts at the frozen value and scores |
| **Nothing is chosen** | writes the freeze, which needs no truth; reads test; sends on | waits; fetches truth; scores |

With `method_hosts = "split"`, the first method host stops after its validation reads and a
third host, also a method host, waits for the chosen settings and reads test. A plan that
requires committed freezes is always split.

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
| `results` | Freezes, sweep tables, proposed entries | no access | writes |

Two things from truth reach a method host: the chosen settings, which are values the plan
itself listed, and nothing else in this scenario. The cut, the scores and what the choice was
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
as **not run**, with the reason, and the run's other points go on.

## The freeze

The freeze is written before test is read, in two parts.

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

Where a plan sets `require_committed_freeze`, the test read also refuses unless its checkout
holds the freeze under `record/_freezes/`, in a commit that has been pushed. `tbh job collect`
(below) writes each such freeze at the path it is committed at.

## Landing

```
tbh job collect --description <file> --store <location> --out <folder>
tbh land --root . --entry <folder>/entries/<entry>.json --staging <folder>/staging \
    --rerun not-declared
```

`tbh job collect` fetches every proposed entry the truth host has kept, with its prediction
files and the lock of every environment its steps ran in, each checked against its content
hash. It prints the `tbh land` line of each and lands nothing itself. Landing is then as
[the record](record.md) describes: the entry is checked, its files are hashed again, and it
is written into `record/` for a pull request.

## Choices approved as built

The pull request that built the chain ended with a list of choices the build had made. The
owner approved the first two on 2026-12-09, as built.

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

## An entry that chooses only its cut (ruled, not built)

Most roster entries of the first day sweep nothing: the one thing chosen on validation is
the cut, and the harness applies the cut itself in the score step. Such an entry's chosen
settings are empty, so the method process that reads test is given nothing that depends on
the truth host. As built, its method host still waits between its validation read and its
test read until the truth host has scored validation and written the freeze.

**Ruled by the owner on 2026-12-09:** for an entry that chooses only its cut, the freeze is
ordered against test scoring, not against the test read. The method host runs its
validation read and its test read straight through, and the truth host refuses to score
test before the freeze is written. Nothing of this is built. The PRD words the order
against the test read in its frozen sections; the sentences it touches are listed for the
owner, who authorises them before the build.

**Proposed, for the owner, with the build:**

- *Which entries.* An entry whose plan sweeps no setting and states a rule for the cut. An
  entry with a swept setting waits as today. An entry that chooses nothing at all (no
  sweep, no cut rule) already runs straight through, and the method host writes its freeze.
- *The link.* The chosen settings of such an entry are empty and are known from the plan
  alone, so the method host writes them itself and the test read's manifest names their
  hash, as for any result. The freeze, written by the truth host after validation scoring,
  names the same hash. The order that matters is then fixed by content on the truth side:
  the step that scores test reads the cut from the freeze and names the freeze by its
  hash, and the freeze names what it was chosen on, which is validation only. Landing
  refuses a result whose test scoring does not name its freeze, or whose freeze names
  anything of the test read.
- *A plan that requires committed freezes.* Proposed: such a plan keeps today's order for
  every entry, this kind included. Its method host waits, and its test read refuses unless
  its checkout holds the freeze in a pushed commit. A commit is asked for where a claim
  has to show to an outsider that the choice was fixed before anything of test existed;
  with the test predictions already on the truth host that would rest on the harness's
  own refusal, which is a weaker thing to show. The alternative is to move the
  requirement to the truth host (test is not scored unless the freeze is in a pushed
  commit its checkout holds): it keeps the saving and changes what the commit proves.
- *A validation failure after the test read was made.* Three cases.
  The validation read itself fails or is stopped: the method host knows at once, makes no
  test read, and the point is not run at split `val`, as today.
  The test read fails or is stopped: the truth host still scores validation and writes
  the freeze, and the point is not run at split `test` with that freeze, as today.
  The validation read and the test read both end well and validation then cannot be
  scored, so that no freeze can be written: the truth host never scores test. Proposed:
  the point is not run at split `val`, with the reason; its entry states the test read as
  a step, so that the record shows that test was read once at these coordinates and was
  never scored; the unscored test prediction is not kept, staged or published. A later
  read at those coordinates is a re-run that a plan declares, as for any point not run.

## What is not built yet

- A training stage, and a trained model shared by several roster entries. The floors train
  nothing, so every method step so far is one `predict`.
- Files an adapter declares to be fetched before it runs.
- A share of the corpus, for a study of the amount of data.
- Root-cause ranking, whose method reads case folders that an export step builds.
- Validation entries. A result's validation steps are part of its test entry's chain.

## Checking the chain

`tests/test_chain.py` runs both routes across hosts that are simulated by separate marks
folders, with no container runtime and no scoring environment. The test workflow runs the
method steps in real containers, and `checks/chain_public.py` runs the whole chain on the
public smallest rung for both floors, scores with the benchmark's own scorer, and requires
the chosen cut and both scores of each result to equal the earlier harness's landed numbers
exactly.
