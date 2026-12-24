# Glossary

The words used by the benchmark, by this harness, by the earlier harness whose results are
imported, and by the methods they run. Entries are in alphabetical order; a leading symbol
is ignored.

Each entry says whose word it is:

- **benchmark**: [trace-bench](https://github.com/alex-chadyuk/trace-bench) itself, its
  datasets and its scorer.
- **this harness**: `tbh`, this repository.
- **earlier harness**: the lab's first harness, in TRACE's repository. Its
  landed results are imported here ([the import](import.md)); its words appear in imported
  entries and in the classification of its arguments.
- **both harnesses**: used by both, in the same sense.
- **method: <name>**: a word of one method, or of its adapter, and not of either harness.
  A setting marked so exists only for that method.

Several words have two senses, one in the benchmark and one in a harness (*scenario*,
*variant*, *floor*, *oracle*, *phase*, *projection*, *settings*, *staging*, *tier*). Each
sense has its own entry or is told apart inside one. A word in *italics* inside a
definition has an entry of its own.

## A

**a_init, init_std** (method: LMT). The starting value of LMT's edge logits and the standard
deviation of the noise added to its parameters at the start.

**AC@k** (benchmark). Root-cause metric on the ranking axis: the share of fault cases whose
root-cause service is among the first k services of the method's ranking, for k = 1, 3, 5. For
a method that is run several times per case, the share of its runs that place it there,
averaged over cases.

**adapter** (this harness). What joins an algorithm to the harness: a folder under `adapters/`
with a declaration (`adapter.toml`), a program, an environment recipe and a list of
deviations. One adapter may hold several roster entries.

**adapter contract** (this harness). How the harness runs every adapter's program: as a
separate process, given a stage, a roster entry, a grain, a split, the seed of its corpus, an
inputs folder, a settings file and an output folder, all required. The grain, the split and
the seed are told to the program and are not settings. The program never imports the harness
or the benchmark and never sees truth, a cut or a validation score.

**adapter version** (this harness). The version a result carries. It changes when the
algorithm's pinned code or the adapter changes. Version 0 is reserved for imported results;
every run of this harness starts at version 1.

**addendum** (earlier harness). A dated section appended to one of the earlier harness's
plans. A plan there is never edited in place.

**alert rule** (earlier harness). The rule of the control `control/rule`: a series alerts at
the first bin after the injection that is more than three standard deviations from its mean
before it.

**alphabet** (benchmark). Every token an instance can emit. The tokens are the nodes of the
scoring target. A corpus ships it as `graphs/alphabet.json`.

**annotate** (earlier harness). The command that scores one cell of a test read with the
benchmark's scorer and adds provenance and diagnostics. It writes `annotate.json`, the landed
cell this harness imports from; its diagnostics become the entry's unscored block.

**append-only** (this harness). The rule of the record: an entry is never edited or deleted. A
re-run lands as a new entry that names the one it supersedes.

**applied_by (of a cut)** (this harness). In the freeze of an imported entry: `applied_by:
score` says that the earlier score step applied the cut and the method's run was given none.
Such a freeze is held to be earlier than the start of that score step, not of the test read.
The 24 entries of `rootcause-servicegraph` carry it: their cut was chosen on the corpus of
seed 0 and frozen after the method had run on the test corpora and before any was scored with
it.

**area** (this harness). A part of the transfer store with its own access: `to-method`,
`from-method` and `results`. A method host is never given `results`.

**arm** (earlier harness). A named producer of a row: one method in one configuration, or a
control. Structure arms are `trace/...` (TRACE), `baseline/...`, `floor/...` and `<external
method>/topology`; root-cause arms are `rca/...`, `control/...` and `floor/...`. This
harness's roster entry is an arm with its path and cut.

**arm class** (earlier harness). The kind of an arm. Structure: `reference` (TRACE's arms),
`baseline`, `floor`, `external`. Root cause: `root-cause`, `floor-control`, `discovery`. The
import writes the entries of one class at a time.

**artifacts manifest** (earlier harness). A tracked `artifacts.json` that lists every file of
a run folder pushed to the object store, each with its size and SHA-256, and never the
location. The import's inventory reads these.

**atomic** (method: TRACE). The probe layout in which only the candidate cause is replaced and
the result is compared with the unchanged sequence. The default of the method's command line.
Opposed to *full*.

**attempt** (benchmark). One execution of an operation inside a request. A retry is a further
attempt of the same operation.

**AUROC** (benchmark). Threshold-free structure metric, computed from edge scores over the
whole universe (a pair the prediction does not list scores 0). Reported for directed, skeleton
and bidirected edges.

**average precision** (benchmark). Threshold-free structure metric: the mean precision at each
true edge, in descending order of score, over the universe. Reported for directed, skeleton
and bidirected edges.

**Avg@5** (benchmark). Root-cause metric: the mean of AC@1 to AC@5. The headline number of the
ranking axis.

**axis (root cause)** (earlier harness). What a root-cause result is scored on: the **ranking
axis** (one ranking of services per fault case, scored by AC@k and Avg@5), the **trace axis**
(per failed request, which of its services is the root) and the **graph axis** (a learned
service graph against the service-level truth; CausalRCA only).

## B

**backbone** (method: TRACE). The one sequence model trained per corpus, a small decoder-only
transformer trained to predict the next token, and shared by every arm that reads a model. It
is trained on the session view and read at both grains.

**BARO** (method: BARO). A published root-cause method. As `rca/baro` it is given the
injection time: the table of series is split there and RobustScorer ranks the series. As
`rca/baro-bocpd` it runs its full pipeline, in which BOCPD finds the change point and the
injection time is not used.

**barrier** (this harness). Everything that keeps an algorithm from reading truth: the marks
on hosts, the tiers of a fetch, the five protections of a method process and the checks on its
output folder.

**base image** (this harness). The public container image every method process and every
environment build starts from, pinned by digest in `isolation/base-image.toml`.

**base op** (benchmark). One operation as the model vocabulary lists it: its id, service, name
and kind.

**baseline (arm)** (method: TRACE (baselines)). One of three standard read-outs of the same
backbone that TRACE's paper compares against: `baseline/granger`, `baseline/saliency`,
`baseline/shapley`.

**baseline/granger** (method: TRACE (baselines)). A Granger-style score read from the core
probe's own forward pass: the gain in the effect's probability when the cause is observed.

**baseline/saliency** (method: TRACE (baselines)). Input-times-gradient on the input
embeddings. No particles. Its threshold is searched over quantiles of the validation scores.

**baseline/shapley** (method: TRACE (baselines)). Sampled Shapley values over the input
tokens. No particles. Costly, so it is read on a smaller sample of its own
(`shapley_sequences`: 2,000 request sequences, 500 session sequences).

**benchmark version** (this harness). The version of trace-bench a result was scored with
(`0.3.0`). Each has a scoring environment of its own, and results of two versions never share
a table. A coordinate of an entry.

**benchmarking conditions** (this harness). The conditions at which a roster entry appears in
a comparison table. A benchmarking plan declares them, at most one set per entry and block;
the import sets the first ones.

**beta_dag, lambda_e** (method: LMT). The weights of LMT's acyclicity penalty and of its
sparsity penalty.

**BFF** (benchmark). Backend for frontend: the one edge service every client request reaches
first.

**bidirected edge** (benchmark). An edge X <-> Y of the scoring target that stands for a
hidden common cause of two tokens. Scored as a class of its own.

**bin width** (earlier harness). The width of the time bins of the exported root-cause series,
fixed per rung by a registered rule: 30 s at xs, 15 s at s, 60 s at m, 180 s at l and xl.

**blind sweep** (earlier harness). The validation sweep as the earlier harness runs it:
probing passes over the grid, with no cut applied until scoring.

**block** (this harness). One part of a comparison table: one variant and one grain.

**BOCPD** (method: BARO). Bayesian online change-point detection: the detector of BARO's full
pipeline.

**bootstrap** (benchmark). The 95 % percentile interval on every root-cause metric, from fault
cases resampled with replacement. The count of resamples and the seed are arguments of the
scorer; the registered values are 2,000 and 0, and the score's output states them.

**box** (earlier harness). A provisioned cloud machine that runs one job script. See
*replica*.

**broadcast** (benchmark). A mode of the per-trace scorer: a case-level ranking is applied to
each scored trace, filtered to the services of that trace. It gives a method that ranks per
case a row on the trace axis; such a row cannot localise within a trace. The earlier harness
names these rows `broadcast/<arm>`.

**budget** (this harness). What a plan allows an entry to spend, if it states one. An entry
records the planned budget, or that none was stated, and the actual spend. Overrunning is
recorded, not refused.

**built-in** (this harness). An adapter whose algorithm lives in this repository because no
method paper stands behind it: a floor, a reference row, a control. It has a version of its
own like any other.

## C

**(c, N, g)** (earlier harness). The three numbers every record and frozen cell of the earlier
harness carries: context, particles and guidance. A floor carries 0, 0, 0; an external method
carries its searched value in the N slot.

**call graph** (benchmark). The deployment's calls between operations, stored caller to callee
(`topology/callgraph.json`).

**canonical JSON** (this harness). The one written form of a document: sorted keys, no spaces,
UTF-8, shortest round-trip floats, typed values coerced first. Hashes and comparisons are made
on these bytes.

**cap (traces)** (method: TRACE). In root-cause ranking, how many selected traces of a case
are probed, in start order; 0 is all. It changes the result. 500 on the ranking axis and 0 on
the trace axis in every landed run.

**caps** (this harness). The limits of a method process, from the plan: memory, processes,
seconds, threads. A process stopped at a cap leaves no result.

**CASCADE** (method: CASCADE). The first external structure method registered in the earlier
harness, with the topology as a hard mask and a front end of its own. It has no landed result,
and nothing of it is imported.

**case** (benchmark). One injected fault of a corpus, as a root-cause problem: its window, its
fault kind and the service it was applied to.

**case directory** (benchmark). One folder per fault in the root-cause export, named by
position (`case-<k>`) and never by the labelled case id, which would give the answer away.
Holds `data.csv` (per-service time series), `window.json` and `services.json`.

**case door** (earlier harness). The one function through which a root-cause method opens a
file of a case directory. It refuses any file the arm did not declare.

**causal validity** (benchmark). The scorer's SID and AID distances. They are defined on a
DAG, so they are computed on the twin variant only; on the other variants the score says why
there is no value.

**CausalNET** (method: CausalNET). An external structure method: a transformer trained to
predict the next event, whose attention is gated by a trainable matrix of edge probabilities
and by a decay over the hops of the topology. The topology enters softly. Read out as the edge
probabilities.

**CausalRCA** (method: CausalRCA). A published root-cause method: a DAG-GNN is trained on the
latency series of the fault window, and PageRank over the learned graph ranks the services.
Ten seeded runs per case, run-averaged. One result per series.

**cell** (earlier harness). One scored configuration, keyed `<arm>/<path>/<cut>/<grain>`: for
example `trace/core/shipped/frozen/request`. A roster entry of this harness is a cell without
its grain. Also used there for one probing pass of a sweep and for one entry of a score
matrix.

**chain** (this harness). The steps of one result across its hosts, from the plan to the
landed entry, each step's manifest naming what it read from the one before by content hash.

**chain (earlier harness)** (earlier harness). The ordered commands of one job on one box.
**Job V** is a corpus's validation chain (pull, prepare, pretrain, sweeps, scoresweeps); **Job
T** is its test chain (discover, annotate, seqscore).

**change-point offset** (method: BARO). A diagnostic of `rca/baro-bocpd`: the detected change
point minus the labelled injection time.

**chosen settings** (this harness). The values picked on validation for the settings a plan
swept. They have a content hash of their own and are the only part of the freeze a method
process is given. Where a plan sweeps nothing they are empty and follow from the plan alone;
for an entry that chooses *only its cut* the method host writes them itself. In a format-0
entry, the freeze's `chosen`.

**chunk_events, dtype, param_dtype** (method: LMT). Implementation settings of the lab's
vectorised LMT likelihood: how many events are processed at a time, and the float width of the
computation and of the parameters.

**CIRCA** (method: CIRCA). A published root-cause method, run from the standard suite's port:
a graph over the series, then a regression-based test of each series against its parents.
`rca/circa` learns the graph with PC; `rca/circa-topology` builds it from the exported
topology and is labelled as topology-informed.

**classification** (this harness). The table that says what each argument of the earlier
harness is to this one: a setting, a chosen value, the cut, a coordinate, the name of an
entry, a *fixed (class)* fact, mechanics, and so on (`imports/<import>/classification.toml`).
It decides what adapter version 0 calls a setting.

**client** (benchmark). A simulated browser. Its operations are the roots of requests. It is
not a deployed service and never a root-cause candidate.

**closure (check)** (this harness). A check of the import's dry run: every landed score file
of the imported commit is in exactly one entry or listed once as not imported, with a reason.

**CMI** (method: TRACE). Conditional mutual information: the second score of the context
family. Unlike the information gain it is bounded, and it is always computed in log space.

**co-occurrence support** (benchmark). The pairs of operations that can share a request
(request grain) or a session (session grain). Only token pairs over such pairs are scored.

**comparison table** (this harness). A published table of roster entries at their benchmarking
conditions, five seeds each. One block per variant and grain.

**compelled edge** (benchmark). A truth edge whose direction is fixed in the CPDAG of the
truth graph. Orientation accuracy is also reported on these alone.

**conditions** (this harness). What a result was run at, beyond its coordinates: the adapter's
fixed settings, the grain, and how much of the corpus was used (`whole`, or a share). Two
results that differ only in conditions sit side by side and neither supersedes the other.

**conditions digest** (this harness). The first sixteen hex characters of the hash of the
canonical conditions. A folder of the record's path.

**confounded pairs** (earlier harness). A diagnostic of a landed cell: how many predicted
directed edges join two tokens that truth joins by a bidirected edge. A count, not a score.

**content hash** (this harness). SHA-256 of a file's bytes, written `sha256:<64 hex
characters>`.

**content link** (this harness). In the import, a link between two records of the earlier
harness made by a hash rather than a folder name. A freeze file states the SHA-256 of each
validation table it read; where the freeze ran over a copy in a folder no run wrote to, the
validation scoring whose held table has those bytes is the step. Such a step carries the hash
as `val_table`.

**context** (method: TRACE). c: how many leading positions of a sequence form the past and are
not tested. Chosen on validation and frozen. A chosen value of an imported entry.

**context family** (earlier harness). A study: two scores (information gain, CMI) by two
context layouts (overwrite, keep) on the core probe, and one atomic CMI arm, at eight
particles, with freezes and a results tree of its own (`results-context`).

**context mode** (method: TRACE). How the past before the tested tokens is built in the core
probes: `overwrite`, in which the positions after the guided ones are replaced by samples from
the model, or `none`, which keeps the observed tokens (the **keep** layout, at context 1).

**context window (of a per-trace row)** (both harnesses). A sample-graph arm reads a trace
through a window that starts after `c` context positions, and the scorer writes that window
into every row it computes beside the arm: `c` itself, the count of root causes inside the
context, each case's count of traces too short for the window, and for an expectation over
window positions its position-level numbers. One corpus therefore has a *reference row* once
for each context length its arms read at, and a *reference record* holds the row whole at
each.

**control** (earlier harness). A row that is not a method, kept to calibrate a table:
`control/random` (the random expectation), `control/rule` (the alert rule), and on the trace
axis `control/trace-random`, `control/trace-callees` and `control/trace-earliest`. In this
harness the two that rank (`control/rule`, `control/trace-earliest`) are roster entries with
built-in adapters and benchmarking conditions of their own, shown in the reference block; the
others are reference rows.

**control/trace-callees** (earlier harness). Trace-axis control: the expectation of a random
pick among the services below a trace's failed spans. It shows what naming everything
downstream would score.

**control/trace-earliest** (earlier harness). Control on both axes: services ordered by the
start of their earliest failed span. Model-free and label-free.

**controls beside methods** (this harness). A check of the import's dry run: a control whose
declared benchmarking conditions are not those of the methods it is shown beside. It counts a
control at a grain no method of its table and variant is declared at, and one that states
another value of `bin_width_s`, `select` or `cap` than a method of its block.

**coordinates** (this harness). Where an entry sits in the record: scenario, benchmark
version, rung, variant, roster entry, seed and split. With the conditions digest they are its
address.

**corpus** (benchmark). One generated dataset: one instance, one variant, one seed. A
self-contained folder, `<rung>/<variant>/seed=<k>`, with the raw feed, the views, the truth
graphs, the labels, the oracle, the topology and a manifest.

**Corpus (accessor)** (earlier harness). The object through which a method of the earlier
harness sees one corpus at one ordering and grain. It refuses graphs, labels, the oracle, the
manifest and the topology.

**correlator** (benchmark). The benchmark's reconstruction of sequences from the raw feed,
which has no parent pointers. Its output is the views.

**corrupted cells** (method: TRACE). A diagnostic: entries of a score matrix that the released
arithmetic collapsed or saturated. The `fixed-kl` and `fixed` paths exist because of them.

**counted miss** (earlier harness). A case for which a method returned no ranking, for a
registered reason. It scores as a miss at every k and is never filled in.

**coverage** (earlier harness). A diagnostic of a landed cell: how many sequences were probed
and skipped, how many pairs were scored, and the reachable-recall ceiling.

**CPDAG** (benchmark). The partially directed graph of the truth DAG, used to tell compelled
edges from reversible ones.

**credit rate** (method: TRACE). In root-cause ranking by TRACE: per phase, the share of
probed traces in which a service is credited.

**current entry** (this harness). The entry at a set of coordinates and conditions that
nothing supersedes. The split is a coordinate, so the `val` folder and the `test` folder of a
point each have a current entry of their own. See *state (of a point)*.

**cut** (both harnesses). The threshold that turns an algorithm's edge scores into a predicted
graph: an edge is kept when its score is strictly above the cut. It is chosen on validation
and frozen. In this harness the harness applies it, in the score step, and a method never sees
it. See also *cut (slot of a cell)*.

**cut (slot of a cell)** (earlier harness). The third part of a cell's key: `frozen`, the
threshold chosen on validation, or `shipped`, TRACE's own threshold rule.

**cut parity** (this harness). A check of the import's dry run: the saved ranking of an
imported result, cut by this harness at the imported cut, is the saved prediction, edge for
edge.

## D

**decay_ms** (method: THP). THP's searched value: the decay time of its excitation kernel, in
milliseconds.

**declared inputs** (earlier harness). What an arm's root-cause stage may read of a case:
`series`, `window`, `services`, `topology`, `spans`, `views`. This harness states the same
thing as an adapter entry's `reads`.

**declared re-run** (this harness). A re-run a plan states it will make at coordinates that
already hold a result, or a record that the point was *not run*. Without the declaration the
point is not run. Each entry the re-run lands *supersedes* the current entry of its own split
folder. A declared re-run of a scored point that fails at validation leaves the scored entry
the point's *state*, which is the entry the plan names, so the same plan run again tries the
re-run again. *Landing* takes the declaration from the plan the entry names; nobody states it.

**deployed services** (benchmark). Every service except the client: the BFF, the backends and
the externals. They are the candidates of every root-cause ranking.

**deployment topology** (benchmark). The sampled calls between operations, a layered graph in
which a call always goes deeper. Shipped as the call graph and as the prior.

**deprecated field** (this harness). A field of a landed score file that the import does not
carry. An entry carries its score file except for the fields the import names as deprecated;
each is listed by name, with the reason, in the entry's unscored block (`deprecated`), and the
entry still states the hash of the file as it landed. Four are named, all of
*first-caller-parent*: the three `_landed` counts of `truth_counts`, and `n_links_lost`. The
rows of a per-trace score under the reading *upstream-only* are named too: that reading is
*not migrated*. The check `deprecated fields` of the *dry run* counts an entry that holds one.

**description** (this harness). What `tbh describe` writes from a plan: for each numbered
host, the environments to build, the inputs to fetch and its steps in order, with every method
command and every setting explicit. It names no host, account or storage location.

**deviation** (both harnesses). A numbered, dated departure from an algorithm's published code
or settings, kept with its adapter (`DEVIATIONS.md`). The earlier harness numbers them
`D-SB-n` (structure) and `D-TBR-n` (root cause).

**directed (axis)** (benchmark). Precision, recall, F1 and SHD on directed edges, over ordered
token pairs of the universe.

**discover** (earlier harness). The command that runs one probe of TRACE over one split with
one frozen model and writes every cell that shares that pass. The test read of TRACE and its
baselines.

**dropped_candidates** (earlier harness). In a per-sequence score file under
*forced-ok-counterfactual*: the candidate pairs the replay's rule leaves unscored, by reason.
It is the replay's own account, and an entry carries it.

**dry run** (this harness). `tbh import dry-run`: the whole import written to a scratch folder
through the record's own landing, with one count per check. Nothing is proposed for the record
until every count is zero on a host that holds the truth of rungs xs and s. What such a host
does not score again, the prediction files and the reference rows of the larger rungs, is
trusted by extrapolation and reported, by rung.

## E

**emits** (this harness). What a roster entry's program writes: `scores` (edge scores, uncut;
the harness cuts them) or `graph` (a predicted graph).

**empty prediction** (earlier harness). A diagnostic: a cell whose cut keeps no edge, either
genuinely or because corrupted cells made the shipped threshold non-finite.

**endpoint** (benchmark). One operation of a service.

**entry** (this harness). One result in the record: one roster entry, on one corpus and split,
at one set of conditions. One JSON file, written once.

**entry format** (this harness). The schema an entry is written in. Format 1 is a result this
harness ran, with a manifest per step and hash links between steps. Format 0 is an imported
result, with the times, commits, replica names and hashes the earlier harness recorded.

**environment (adapter's)** (this harness). The software an adapter's program runs in, built
from the adapter's own recipe inside a container and mounted read-only into the method
container.

**environment key** (this harness). A hash of an environment's recipe, the base image and the
build tool. It names the environment's folder on a host.

**environment lock** (this harness). The list of distributions an environment's interpreter
reports. Kept in the record by content hash; every step's manifest names its environment by
it.

**epochs** (method: LMT, CausalNET). The number of passes of training. For CausalNET it
differs by rung in the landed runs (200 at xs, 50 at s).

**every scored pair** (earlier harness). A reference line kept beside each cell: the score of
predicting every pair the probe scored at all.

**exact set** (benchmark). Per-trace root-cause metric: 1 when the set of services a method
names for a trace is exactly the root-cause service.

**exploratory** (this harness). A result with fewer than five landed seeds. It is labelled so
and never enters a published table. The imported cells of `rootcause-servicegraph` have four:
the corpus their cut was chosen on has no test scoring. An exploratory cell declares no
benchmarking conditions, so it has no row in a comparison table. The dry run reports every
cell of the main results with fewer than five.

**export** (earlier harness). The step that turns a corpus into root-cause case directories
with the benchmark's exporter. It reads the labels for the two window times and passes on
nothing else of them.

**exposure profile** (benchmark). Which groups of hidden state a variant lets a method
observe: none (latent), all (twin), four of seven (metrics).

**external method** (earlier harness). A published discovery method from outside TRACE's
repository, fitted as a subprocess under its own interpreter through a small runner: LMT, THP
and CausalNET. Each has one arm, `<method>/topology`, which is given the deployment topology.
They read no trained sequence model.

**external service** (benchmark). A third-party-style service with one endpoint, at the
deepest layer.

**extras** (earlier harness). Optional files an export adds to each case directory:
`topology.json` (service-level calls) and `spans.csv` (the spans of the window's traces). The
other case files are the same with or without. Two arms need them.

## F

**F-node** (method: RCD). See *RCD*.

**family (freeze)** (earlier harness). What a freeze of the earlier harness covers, from its
arms: `model`, `floor`, `context` or `external`. The import writes one family of entries at a
time.

**fault** (benchmark). A scheduled override of a service's state for an interval. Each fault
of a corpus is one root-cause case.

**fault kind** (benchmark). What a fault does: `crash`, `degrade`, `pool_exhaust`,
`cache_flush` or `breaker_open`.

**fault window** (benchmark). From a fault's injection to its end. `window.json` holds these
two times, the only label fields a root-cause method is given.

**findings** (earlier harness). The earlier harness's written results per rung or arm, in
which each registered hypothesis is marked pass or fail after the test read.

**first-caller-parent** (earlier harness). The first per-sequence truth rule: a position pair
is truth only when the cause's recorded parent is the effect. A score file under it states no
`rule`. Deprecated: no result scored under it is imported, this harness carries no code of it,
and a count or counter made under it is a *deprecated field*. See also
*forced-ok-counterfactual*.

**five-seed summary** (this harness). Mean, sample standard deviation and the 10th, 50th and
90th percentiles of a metric over the five seeds of a cell. The harness computes it and checks
it bit for bit against the benchmark's own headline function.

**fixed (class)** (this harness). A class of the *classification*: an argument of the earlier
harness that changes the result and has one value in every record of its command, such as the
grain of the view the *backbone* is trained on (`session`). The table states the value and the
import stops at a record that holds another. It is a fact of adapter version 0 and is in no
entry's conditions; an entry that depends on it names it in its unscored block.

**fixed settings** (this harness). The settings a plan gives one value. With the grain and the
data they are the entry's conditions.

**floor (method)** (both harnesses). A model-free row that says what a trivial reading of the
data, or of the prior, already scores. Structure: `floor/bigram` and `floor/topology`. Root
cause: `floor/topology` on the graph axis and `floor/trace-topology` on the trace axis. Not
the benchmark's *strength floor*.

**floor/bigram** (method: floor). The floor that scores a -> b by the share of sequences
containing a in which b follows a immediately. It reads one view's sequences and nothing else.

**floor/topology** (method: floor). The floor that predicts every token pair of every call of
the shipped deployment topology, callee to caller, scored by the call's probability. It reads
the prior and no sequence. The prior is close to the answer by construction, so its row is a
reference, not a competitor.

**floor/trace-topology** (earlier harness). Trace-axis floor: the upstream-closure rule
applied to a trace's true call tree in place of a learned graph.

**floors (command)** (earlier harness). The command that computes both floors' score tables
for one split and grain, and on a test read their prediction and ranking files.

**floorseq** (earlier harness). The command that scores a floor per sequence by copying its
type-level score onto the position pairs of a landed arm's read. `--row` picks `broadcast`
(every candidate pair) or, for the bigram floor, `adjacent` (neighbouring positions only).

**folder hash** (this harness). The content hash of the sorted list of a folder's files with
their hashes and sizes.

**forced-ok-counterfactual** (earlier harness). The second per-sequence truth rule: a position
pair is truth when re-running the request with the cause's outcome forced to OK changes the
effect's outcome. The `rule` argument of per-sequence scoring; `truthbuild` builds its truth
files. The one truth of the scenario `structure-sequence`.

**freeze** (both harnesses). The record, written before test is read, of what was chosen on
validation: the chosen settings, the cut, what they were chosen on and the code version. In
this harness the test read's manifest names the chosen settings by hash, which is what orders
the two; for an entry that chooses *only its cut* the freeze is written before test is scored,
and the step that scores test names it by hash. In the earlier harness it is a dated file per
corpus, `freezes/<date>-<rung>-<variant>-s<seed>-<family>.json`, with one record per cell.

**freeze rule** (earlier harness). How the earlier harness freezes a cell: the largest
directed F1 on validation, at the default floor, over the whole grid of context, particles and
threshold; ties go to fewer particles, then less context, then the larger threshold.

**freeze: null** (this harness). What an imported entry states when the earlier harness froze
nothing for its result: a method that chose nothing on validation, run at values its code
fixes. Format 0 only; the start of the test read is recorded all the same. A result this
harness runs always carries a freeze.

**from a re-run** (this harness). Said of a prediction file of an imported result that the
landed run did not leave and a run of the earlier harness, made again at the same commit with
the same arguments, wrote. The entry carries the hash the re-run's manifest states and a step,
`re-run`, that names the re-run's replica. The file is taken only if the import's dry run
shows it to be the landed result's: scored again it gives the landed score exactly, and its
ranking cut at the imported cut is its prediction (the check `re-runs`). Not a declared
re-run, which is a new result of this harness.

**full** (method: TRACE). The probe layout of the core probe, with a sampled past. Opposed to
*atomic*.

## G

**grain** (benchmark). What one sequence is: `request` (one request tree) or `session` (one
client's journey). Each grain has its own views and its own scoring target. In this harness
the grain is one of an entry's conditions.

**graph axis** (earlier harness). See *axis (root cause)*.

**graph freeze** (method: CausalRCA). The file that fixes the threshold on CausalRCA's learned
service graph for the graph axis, chosen on seed 0 and applied to seeds 1 to 4. It states no
time: an imported entry takes the end of the run that wrote it. See *applied_by (of a cut)*.

**graph_init, init_off** (method: CausalNET). How CausalNET's graph logits start: from the
topology mask (`mask`) or at zero, and the logit given to a pair outside the mask.

**grid** (both harnesses). The registered candidate values of something chosen on validation.

**grid edge** (earlier harness). A frozen value at an end of its grid. Flagged in the freeze
(`at_grid_edge`) and never refused.

**guidance** (method: TRACE). g: how many leading observed tokens the core probe keeps before
it samples the rest of the context. Not chosen by itself: a sweep took a cap (3 in every
landed run) and each cell used the smaller of the cap and its context.

## H

**hard output** (earlier harness). Said of a method that returns a 0/1 graph and no scores
(THP, CASCADE): every edge scores 1, and the choice of a threshold is empty.

**headline** (benchmark). The benchmark's five-seed summary of one metric: mean, sample
standard deviation, 10th, 50th and 90th percentiles. It refuses fewer than five seeds. See
*five-seed summary*.

**held** (this harness). Said of a prediction file of an imported result that the lab still
has. A file that is not held is recorded as such with the reason, and its result cannot be
re-scored.

**held files not scored again (check)** (this harness). A check of the import's dry run: a
*held* prediction file of rung xs or s that was not scored again on this host, for want of its
corpus's truth. *Re-scoring* counts among the files it scored, so this count is what keeps a
dry run from passing on a host that scored nothing of those rungs. A held file of rung m, l or
xl that was not scored again is trusted by extrapolation: it is reported, by rung, and not
counted.

**hit@k** (benchmark). Per-trace root-cause metric: whether the root cause is among the first
k items a method ranks for a trace, k = 1, 3. Written `s@k` over the trace's services and
`p@k` over its positions.

**hop0, hop1** (method: TRACE). The earlier harness's names of two readings of the *upstream
closure* rule. `hop1` credits the services upstream of a failed position; `hop0` also credits
the failed position's own service. This harness calls them *upstream-closure* (`hop0`) and
*upstream-only* (`hop1`). The earlier names remain where the earlier harness wrote them: a
folder of its tag, a row of a carried score file, a field of a carried record. The targets
table states both names of each.

**host** (this harness). One machine. For a given corpus a host either runs methods or holds
truth, never both, in neither order.

**host identifier** (this harness). A random identifier written once in a host's marks folder.
A step's manifest carries it in place of a host name.

**hygiene** (this harness). The rules a public record keeps, as a check (`tbh hygiene`): no
private identifier, no patch file against an algorithm, no generated data, binary artifact or
infrastructure file among the tracked files.

**hypothesis (H-...)** (earlier harness). A pass-or-fail statement registered in a plan before
the runs it is about, and scored mechanically by the reporting commands.

## I

**import** (this harness). The one-time writing of the earlier harness's landed results into
this record, as format-0 entries at adapter version 0, from one tagged commit of its
repository.

**information class** (this harness). What a roster entry was given, which its row in a table
states: `data only`, `data plus a prior`, or `reference` (a row that is close to the answer by
construction and is no competitor).

**information gain** (method: TRACE). TRACE's landed score: the divergence between the model's
probability of the effect with the cause observed and with the cause replaced by noise,
averaged over particles.

**inputs folder** (this harness). The folder a method process reads, built by an explicit list
of files that both the corpus manifest and the benchmark's own rule call method-readable.

**instance** (benchmark). A checked-in configuration of the generator. The five instances are
the rungs.

**inventory** (this harness). A check of the import: every saved prediction file of an
imported result, by content hash, against the earlier harness's tracked manifests of its
stored files.

## J

**job script** (earlier harness). A shell script that chains the earlier harness's commands
for one replica, one per line, stopping at the first failure. This harness has a description
and `tbh job exec` instead.

**journey** (benchmark). One client's pass through the steps of a scenario. A session is one
journey.

## L

**labels** (benchmark). The folder of a corpus that holds the faults, the cases and the
per-sequence fault labels. Never readable by a method.

**lag** (earlier harness). The distance in positions between a cause token and a later effect
token of one sequence. `max_lag` bounds the lags that enter the type-level result (in `sweep`
and `discover`) or that are per-sequence candidates (in the per-sequence commands).

**landed arms** (earlier harness). The two root-cause arms of TRACE landed first, `rca/trace`
and `rca/trace-core`. Their unsuffixed row is the `hop1` reading (*upstream-only* here), which
is *not migrated*, and their per-trace score records, which name no primary reading, summarise
the `hop1` row. In this harness an entry's number is the row of its own reading, and each
per-trace entry names the row its score record summarised (`score_record_row`), which for
these two arms is a row the entry does not carry.

**landing** (this harness). Writing a proposed entry into the record (`tbh land`): it is
checked against its format, its prediction files are fetched from staging and hashed again,
and it is refused for any broken link, private identifier or occupied address. It reads the
*plan* the entry names, takes from it whether a re-run is declared, and applies its rule again
to the *sweep table* the entry's freeze names, which it keeps in the record with the
*validation score documents*. It has landed for the record when its pull request is merged.
The earlier harness says *landed* of a result that is complete, verified and committed.

**latent (variant)** (benchmark). The variant in which no hidden state is observable. Its
scoring target is a mixed graph, with bidirected edges. Every result of the earlier harness is
on this variant.

**latent projection** (benchmark). How the scoring target is made from the mechanism graph:
paths through unobserved nodes become directed edges between tokens, and hidden common causes
become bidirected edges.

**LMT** (method: LMT). An external structure method: a multivariate Hawkes process with an
exponential kernel, fitted by gradient descent under a prior over the edges, an acyclicity
penalty and a sparsity penalty. The topology enters as that prior, softly. Read out as the
fitted edge probabilities.

## M

**manifest (corpus)** (benchmark). A corpus's `manifest.json`: every file with its size, its
hash and whether a method may read it. This harness fetches it to check the other files; it is
not truth and never enters a method's inputs.

**manifest (step)** (this harness). What every step of a format-1 result leaves: what it read
and wrote, each by content hash, the exact command, the program, the place and the marks of
its host.

**mark** (this harness). A permanent note in a host's marks folder: this host holds truth for
a corpus, or this host has run a method for a corpus. Neither is ever removed, and a host with
one kind is refused the other.

**mask** (earlier harness). The pairs an arm that is given the topology receives: the token
pairs `floor/topology` predicts, restricted to the tokens in its sample. A **hard mask** is a
constraint the method cannot leave (THP, CASCADE); a **soft prior** only biases it (LMT,
CausalNET), and edges it returns outside the mask are kept and counted (`mask_mode`).

**matrices file** (earlier harness). The stored per-sequence score matrices of a test read,
one per stored sequence. The input of per-sequence scoring, and of the shipped cut.
`cells_sequences` says how many sequences are stored; 0 is all.

**max_hop** (method: THP, CausalNET). How many hops of the topology an event's influence may
travel. 1 in every landed run.

**mechanism graph** (benchmark). Every state variable of the simulation and every dependence
between them, with its strength by construction. The source of the scoring target.

**method host** (this harness). A host that runs method processes for a corpus and never holds
its truth.

**method side / score side** (earlier harness). The earlier harness's split of its code:
method-side code sees declared inputs and never labels; score-side code reads labels and runs
after the method process has exited. This harness makes it a split between hosts.

**method tier** (this harness). The files of a corpus that an adapter's entry declares it
reads. The **prior tier** is the two deployment-topology files. Everything else is truth. The
earlier harness uses *tier* for the subset of a corpus one of its `pull` commands fetches:
`method`, `score` and `engine` on the structure side, `rca` and `trace` on the root-cause
side.

**method-readable** (benchmark). The parts of a corpus a method under evaluation may read: the
raw feed, the views and, on the metrics variant, the metrics channel.

**method_args** (earlier harness). An external method's fixed settings, passed to its runner
as `name=value` items and recorded as given. An item the list leaves out is filled from the
runner's own defaults, so the list alone is not always the whole configuration.

**method_sha256** (earlier harness). The earlier harness's hash of an external method's code:
its registered source files, its pinned commit, its patch names and the runner. An imported
entry carries it on both read steps. For THP it differs between the validation reads and the
test reads, because the pinned commit read there was the earlier harness's own ([the
import](import.md), *The external methods*).

**metrics (variant)** (benchmark). The latent corpus with a metrics channel added, which
exposes four groups of hidden state as sampled series.

**mixed graph** (benchmark). A graph with directed and bidirected edges over the same nodes.
The scoring target of the latent and metrics variants.

**mixed SHD** (benchmark). The number of unordered token pairs whose edge state differs
between truth and prediction, with directed and bidirected edges counted together. `shd_mixed`
in a score.

**model choice** (method: TRACE). Which training checkpoint becomes the model: `argmin-val`,
the one with the smallest validation loss, in every landed run.

**model hash** (earlier harness). The SHA-256 of a trained model's weights file, carried by
every record of an arm that reads it. An arm that reads no model carries `none`.

**model vocabulary** (benchmark). A view's `model-vocab.json`: four special tokens, the base
operations and the variant tokens. What a sequence model's token ids mean.

**model-free** (earlier harness). Said of an arm with no trained sequence model: the floors
and the external methods.

## N

**n_links_lost** (earlier harness). A counter at the top of every per-sequence score file. The
induction of *first-caller-parent* counts with it the positions whose recorded parent lies
beyond what the read kept; under *forced-ok-counterfactual* the earlier code writes the number
0 in its place, which is no measurement. A *deprecated field* of every per-sequence entry.

**noise** (method: TRACE). What replaces a cause in a probe: `all`, a draw over the whole
range of token ids, as released, or `real`, over real tokens only. Fixed by a cell's path, not
chosen. A floor has `none`.

**not migrated** (this harness). Of a landed configuration of the earlier harness: named in
the targets table, so that the table still covers every landed score file, and written as no
entry. The configurations under the reading *upstream-only* are: their score files are listed
as not imported with that reason, and the rows of that reading are taken out of a carried
per-trace score as *deprecated fields*.

**not run** (this harness). How a point is recorded when it was left without a result: every
score is the reason, and no prediction file is held. A method process was stopped at a cap or
failed; or the point chose *only its cut* and its validation could not be scored after its
test read was made. The second is not run at split `val`: its entry states the test read as a
step and when that read started, and the unscored test prediction is not kept. An entry this
harness ran is wholly scored or wholly not run. A host whose part of a run holds such a point
names it in the last lines of `tbh job exec`, with what the failed process last said where
that host ran it, and ends with exit status 3.

**num_sequences** (earlier harness). How many sequences of a split a read uses; 0 is the whole
split. From the second rung up the earlier harness read 10,000 (request) or 5,000 (session) on
validation and twice that on test. An entry's condition is the test read's value.

## O

**one conditions (check)** (this harness). A check of the import's dry run: the five seeds of
a roster entry at one rung and grain sit under one conditions digest.

**only its cut** (this harness). Of an entry whose plan sweeps no setting and states a rule
for the cut: the one thing chosen on validation is the cut, which the score step applies, so
the method process that reads test is given nothing chosen. Its freeze is ordered against test
scoring and not against the test read: the method host reads validation and test without
waiting, the truth host writes the freeze before it scores test, and the step that scores test
names the freeze by its content hash. A plan that requires committed freezes keeps the order
against the test read.

**operation** (benchmark). One endpoint of one component, with a dense integer id. Also *op*.

**oracle** (benchmark). The simulator's own record of how the feed was produced: true parents,
true request trees, true sessions. Never readable by a method.

**oracle score** (method: TRACE). A diagnostic of the backbone: how far its validation loss
lies above an entropy floor of the training data, on a scale from 0 to 1. Reported, never a
gate. (The benchmark's *oracle* is something else.)

**ordering** (benchmark). How the spans of a sequence are sorted in a view: `end`, by
completion time, so a callee comes before its caller, or `start`, by start time. In both
harnesses it is a setting of every method that reads a view.

**orientation accuracy** (benchmark). Among the correctly found adjacencies whose truth has
one direction, the share the prediction orients that way.

**outcome** (benchmark). The class of an attempt's result: `ok`, `4xx`, `5xx`, `err` or
`slow`.

## P

**particles** (method: TRACE). N: how many noised copies of each tested row a probe averages
over. Chosen on validation and frozen. A chosen value of an imported entry; 0 for a probe that
uses none.

**pass** (earlier harness). One forward of one probe per sequence. The cells of a pass are the
read-outs that share it.

**path** (method: TRACE). The second part of a cell's key: which of the lab's fixes to TRACE's
arithmetic a read-out runs with. `shipped` is the released code, `fixed-kl` computes one
divergence in log space, `fixed` also draws noise over real tokens only, and `none` is for an
arm with no such choice.

**PC-PageRank** (method: PC-PageRank). A root-cause baseline from the standard suite: a PC
graph over every series of a case, then PageRank. One deterministic run.

**penalty, max_iter, epsilon** (method: THP). THP's model-selection score (`BIC` in every
landed run), a safety cap on the sweeps of its search, and the coefficient of the BIC term.

**per-lag files** (earlier harness). Ranking and prediction files written for each lag
separately, for a per-lag recall diagnostic. `per_lag_files` is how many lags; no result
depends on it.

**per-sequence axis** (earlier harness). Scoring what a method says about one sequence, over
pairs of its positions, against a truth induced for that sequence. Never tabled beside a
type-level number. The earlier harness saved no prediction file for it.

**per-trace axis** (benchmark). The root-cause question asked for each failed request instead
of each fault case: which service of this trace is the root. Also *trace axis*.

**per-trace ranking** (earlier harness). `ranking-trace.json`: what one rank run of an arm on
the trace axis (`rank-trace`) writes. For every failed trace it read, the services and the
window positions reached under each reading, with the selection it was made on. The tag does
not track it; the rank record and the score record state its hash and nothing states its size,
so the import reads it among the held files. The prediction of an entry of `rootcause-trace`.

**per-trace score file** (earlier harness). `score-trace.json`: what `score-trace` writes for
one arm on one corpus, as rows. The arm's readings (`<arm>/hop0`, ...), and beside them rows
that are no run of the arm: the *reference rows* and the `broadcast/<arm>` rows. An entry of
`rootcause-trace` carries the file, but for the rows under the reading that is *not migrated*,
and names the row of its own reading as its number (`row`, in its unscored block). The block
also names the row of the arm's other migrated reading (`other_readings`), which is the number
of the arm's other roster entry (a *shared score*), and the row the landed score record
summarised (`score_record_row`). A row keeps the name the earlier harness gave it.

**phase** (method: TRACE). Which stretch of a case is probed: `post`, the fault window, or
`pre`, the stretch before the injection. A `pre` ranking is not a result; it is what a
`subtract = pre` ranking reads. (The benchmark uses the word for a trace's position relative
to a fault.)

**pin** (both harnesses). The full commit of an algorithm's, a suite's or the benchmark's
repository that a result was produced with.

**place** (this harness). Where a step ran, as an entry states it: `replica:<name>`, `off
cloud`, or, for an imported step, `no replica named`. Never a host name.

**plan** (this harness). A dated file that states, before any run, what will be run and the
rule by which every choice is made on validation: entries, grains, seeds, fixed settings,
swept settings, the cut's candidate values, the selection rule, caps and declared re-runs. An
entry names its plan by path and content hash, *landing* reads it, and a plan that a landed
entry names is not edited afterwards.

**point** (this harness). One thing a plan asks to run: one roster entry at one rung, variant,
grain and seed. `tbh plan resolve` labels each `run`, `reuse`, `rerun`, `needs-declared-rerun`
or `refuse`.

**pooled table** (earlier harness). A root-cause table file, one per row and rung: the cases
of the five seeds concatenated, with a bootstrap of its own. It is made from the seeds' score
files by the benchmark's own pooling, or by the lab's counterpart for a method that ranks each
case several times. This harness's root-cause scoring program makes one again from scores,
with no truth read: the calls `pool_rca`, `pool_run_averaged` and `pool_rca_trace`,
`pool_service_graphs` for the mean of a service graph's numbers over every case, and
`pool_topology` for the deployment topology's row beside it. The dry run's `table parity of
root cause` makes each row again so, and ties a pooled file to its row by content.

**port** (earlier harness). A standard suite's implementation of a published root-cause
method, run in place of the authors' own code.

**predict-all** (earlier harness). An audit value printed beside per-sequence results: the F1
of predicting every candidate pair. A result at that value has a threshold that keeps
everything.

**prediction format** (benchmark). What a scorer reads. Structure: a JSON list of directed
edges (`src`, `dst`, `score`) and of bidirected edges between tokens; an edge that is listed
is predicted. Root cause: one ranking of services per case, best first.

**preflight** (this harness). A script run in a container made exactly as a method's will be,
which tries what a cheating method would try: reaching the network, finding a credential,
writing outside its one folder, reading the checkout or the marks. A host on which anything
succeeds is refused.

**prepare** (earlier harness). The command that reports what a method can see of one view:
rows per split, vocabulary size, length quantiles, and an entropy floor of the training split.

**pretrain** (earlier harness). The command that trains TRACE's sequence model on a corpus's
training split and saves the chosen checkpoint. See *backbone*.

**prior** (benchmark). The deployment topology as edge confidences, callee to caller, the
direction in which outcomes travel (`topology/prior.json`). An entry that reads it is labelled
as given the prior.

**prior_weight_milli** (method: LMT). LMT's searched value: the weight of the prior term, in
thousandths.

**probe** (method: TRACE). A way of questioning the trained model whose read-outs share one
forward pass: `core`, `core-keep`, `cli-full`, `cli-atomic`, `cli-atomic-cmi`, `saliency`,
`shapley`. For a floor or an external method the word only names its score table.

**probe_amp** (method: TRACE). The numeric precision of a probe's forward passes: `none`
(32-bit floats) or `bf16`. It changes the scores, so it is a setting.

**program** (this harness). An adapter's one executable file. It is told a stage (`train` or
`predict`) and writes predictions in the scenario's format, and nothing else.

**projection (type-level)** (earlier harness). The step from per-sequence position scores to
one score per token pair: the maximum over every occurrence of the pair, within `max_lag`. Not
the benchmark's *latent projection*.

**propose (the import)** (this harness). `tbh import propose`: writing the whole import into a
checkout's record through the record's own landing, with the *reference records*, the first
*benchmarking conditions* and the list of what is not imported. It is given the report of a
*dry run* that passed, and writes nothing unless that dry run made the checks this checkout's
dry run makes and wrote what this host is about to write, by the hash the report states
(*written*). It scores nothing. What it wrote is proposed in a pull request.

**proposed entry** (this harness). An entry written by a truth host, or by the import, before
it has landed.

**protections** (this harness). The five things every method process is given, and without all
of which a host is refused: no network, no credentials, read-only inputs, one writable folder,
nothing else readable.

**pull** (earlier harness). The command that fetches one published corpus in a tier and checks
every file against the corpus manifest.

## Q

**q_in, q_out, q_default** (method: LMT). The prior edge probability LMT is given for a pair
inside the topology mask, outside it, and where there is no mask.

## R

**random expectation** (benchmark). The chance level printed beside every root-cause table:
AC@k = min(k, n) / n for n deployed services. The earlier harness calls this row
`control/random`.

**ranking axis** (earlier harness). See *axis (root cause)*.

**ranking file** (earlier harness). `ranking-<grain>-<arm>-<path>.json`: every pair a read
scored, with its score, uncut. The file behind the `type-level-ranking` scored object. The
**prediction file**, `prediction-<grain>-<arm>-<path>-<cut>.json`, holds the edges the cut
keeps and is behind the `type-level` scored object.

**raw feed** (benchmark). A corpus's log records as a monitoring stack would collect them,
with no parent pointers.

**RCD** (method: RCD). A published root-cause method, run from the standard suite: a variable
that marks rows after the injection (the **F-node**) is added to the discretised series, and a
localised PC search returns its neighbours as the ranking. Ten seeded runs per case,
run-averaged.

**re-runs table** (this harness). `imports/<import>/reruns.toml`: what the import knows of
each run of the earlier harness that was made again, since such a run is not among the tracked
files of the imported commit. The replica, the command, the commit, the hash of the re-run's
manifest, and for each landed read it repeats the two folders, the times and the prediction
files with their hashes.

**re-scoring** (this harness). Scoring a saved prediction file again, with the benchmark's
scorer in its scoring environment, and comparing the output with the landed score exactly: the
same keys, types and bits.

**reachable-recall ceiling** (earlier harness). A diagnostic: the share of truth edges whose
token pair occurs at all in the sample a read probed. No cut can recall more.

**read-back** (this harness). The comparison, after a container is created and before it
starts, of the configuration the runtime reports with what the harness asked for.

**reading** (method: TRACE). How a trace's cut sample graph credits services with a failure:
*upstream-closure*, *upstream-only* or *source* (the earlier harness's `hop0`, `hop1` and
`source`). Each reading is scored separately and was a row of its own in the earlier harness.
In this harness a reading is a setting, and an arm that has readings is two roster entries:
`rca/<arm>` at `upstream-closure` and `rca/<arm>/source` at `source`. `upstream-only` is not
migrated.

**readout** (method: CausalNET). Which of CausalNET's outputs is taken as the score:
`shipped`, the probability its code saves, or `gated`, the paper's formula over the trained
slots only.

**receipt** (this harness). The note landing writes into an entry for each prediction file it
found in staging and hashed again.

**record** (this harness). The results kept in this repository under `record/`: one file per
entry, append-only. See also *run record*.

**reference block** (this harness). The block of a comparison table that stands beside the
headline block and holds what calibrates it: the controls that rank, which are roster entries
with benchmarking conditions of their own, and the reference rows the scorer computes with no
prediction. A row there is not ranked among the methods.

**reference cell, reference arm** (earlier harness). The cell, or the arm, whose test read a
per-sequence floor was laid over: `reference_cell`, `reference_read` and `reference_seqscore`
in the earlier records, and the step `reference-read` of a floor's entry in
`structure-sequence` (the step's name is kept). "Reference" names that role, not a method.
Under *forced-ok-counterfactual* the cell is TRACE's main cell, `trace/core/shipped/frozen`,
on every corpus.

**reference re-scoring (check)** (this harness). A check of the import's dry run: a row of a
per-trace or a service-graph *reference record* that, computed again by the scoring program
from the corpus's truth, does not come back as recorded, byte for byte in canonical form. A
per-trace row is computed on the selection of a held ranking at its context length; a
*broadcast* row from the case-level ranking it names, and compared without the field that
names that ranking, which the earlier harness added after scoring; the deployment topology's
row from truth alone. It is asked only where the corpus's truth is held.

**reference record** (this harness). The written form that holds the *reference rows* of one
corpus under one scenario,
`record/_reference/<scenario>/<benchmark>/<rung>/<variant>/seed=<k>/r0-<hash>.json`. Each row
is held whole at each context length it was computed at, with the landed score files it was
read from, by path and hash. Per trace it also holds the *broadcast* rows, each under the
roster entry whose ranking it was computed from. It states no conditions, no freeze and no
prediction. It is never edited: a later record for the same corpus names the one it replaces
by content hash.

**reference row** (this harness). A number the benchmark's scorer computes with no prediction,
from the corpus itself: a chance level, the expectation of naming everything below a failure,
the reading of the true call tree. A property of a corpus under a scorer, so it is no roster
entry: it is recorded once per corpus and shown in the reference block.

**reference rows (check)** (this harness). A check of the import's dry run, over the scores
its root-cause entries carry: every row of a carried per-trace score is a reading of the
file's arm, a *broadcast* row or a *reference row* that the import's table of reference rows
names; every score file holds the reference rows of its scenario; two copies of a row on one
corpus at one context length do not differ, and at two context lengths differ only in the
fields the table lists as following the window; a broadcast row names the case-level
prediction of its roster entry on that corpus; and each *reference record* is one its reader
accepts and a second writing reproduces.

**reference rows not computed again (check)** (this harness). A check of the import's dry run:
a row of a per-trace or a service-graph *reference record* that nothing computed on this host,
because the corpus's truth is not held, no per-trace ranking is held to take the selection
from, or a broadcast row's case-level ranking is not held. It counts the rows of rung xs:
computing those again is the test, so the dry run passes only on a host that computes every
one of them. A row of another rung that nothing computed is trusted by extrapolation: it is
reported, by rung, and not counted. A computed row that differs is counted at every rung,
under *reference re-scoring*.

**reference rows table** (this harness). `imports/<import>/reference-rows.toml`: the
*reference rows* of an import, by scenario. For each, its name here, the row or block it
landed as, the scorer's mode, the reading it was computed under, and the fields that follow
the *context window*. It names the *broadcast* rows by their prefix. Nothing it does not name
reaches a *reference record*.

**refusal** (this harness). How the harness stops: an error that names the fault. A
sub-command prints it and exits with status 1.

**registered** (both harnesses). Fixed, with a date, before the first run that depends on it.
Said of a rule, a grid or a value.

**replica** (both harnesses). A cloud machine provisioned for one job, and the file that
describes it. An entry names the replica that ran a step, as its place, and nothing else about
the machine.

**report** (earlier harness). The command that builds the five-seed table of each cell and the
paired differences between cells. It refuses fewer than five seeds.

**request** (benchmark). One step of a session: the client calls a BFF endpoint, which calls
some of its callees. Its spans form a request tree.

**results trees** (earlier harness). Where the earlier harness keeps landed results:
`results/` for the main results and one tree per study family, `results-start/`,
`results-context/`, `results-sensitivity/` and `results-vieworder/`.

**RobustScorer** (method: BARO). BARO's ranking step: each series is scaled by the median and
interquartile range of its values before the split and scored by its largest scaled value
after it.

**root cause** (benchmark). The service a fault was applied to. Known by construction, never
given to a method.

**roster** (this harness). The algorithms and rows the harness can run or has results for. A
**roster entry** is one row of it, declared by an adapter and named `<arm>/<path>/<cut>`: the
earlier harness's cell without its grain.

**row** (earlier harness). One line of a table. On the ranking axis, an arm with its series;
on the trace axis, `<arm>/<reading>`, or a floor, a control or a `broadcast/<arm>` row.

**rule R** (benchmark). The label-free selection of traces for the per-trace axis: every
request trace wholly inside the fault window with at least one failed span that is not the
client's. The earlier harness calls it `post-nonok`.

**run record** (earlier harness). The three files every command of the earlier harness wrote
under `run/`: `arguments.json` (the command and every argument), `results.json` (what it
computed) and `run_meta.json` (commit, versions, hardware, wall clock, peak memory). The
import reads these and nothing else of a run.

**run-averaged** (earlier harness). How a root-cause method that is run ten times per case is
scored: each case's hit is the share of its runs that hit. RCD and CausalRCA.

**rung** (benchmark). One size step of the benchmark's ladder of instances: `xs` (3 backend
services), `s` (10), `m` (50), `l` (150), `xl` (350). Each has at least five seeds.

**runner** (earlier harness). The small script that feeds an external method the harness's
events and reads back a score matrix. It is run by the method's own interpreter and never
imported.

## S

**sample (of sequences)** (earlier harness). The sequences of a split a read uses, fixed by
`num_sequences` and `sequence_sample`: `head` takes the first n in file order, `uniform` a
seeded random sample. Every landed run used `head`.

**sample graph** (method: TRACE). The graph of one trace: its score matrix cut at the cell's
frozen threshold, with an edge from an earlier position to a later one.

**sample-level truth** (benchmark). Truth published beside the corpora for per-sequence
scoring: for each sampled test trace, the edges of that one trace's own causal graph, decided
by replaying the simulation.

**scenario (benchmark)** (benchmark). A business journey of the simulated system: an ordered
list of steps, each a client operation that calls one BFF endpoint. Not the harness's sense of
the word.

**scenario (harness)** (this harness). One truth and one scorer, so that the name alone says
what a result is scored against. There are five: `structure-population` (a graph over event
types), `structure-sequence` (the edges among one sequence's own positions), `rootcause-case`
(the root cause of a fault case), `rootcause-trace` (the root cause, for every failed trace of
a case) and `rootcause-servicegraph` (the service graph a root-cause method learns). A
coordinate of an entry. `structure` and `rootcause` are the names of the import's two trees,
not of scenarios.

**score_rca_trace** (this harness). The call of the root-cause scoring program that scores a
*per-trace ranking* again: the benchmark's per-trace scorer on every reading the ranking
holds, one row a reading. The dry run's `re-scoring` compares those rows with the same rows of
the landed *per-trace score file*.

**score_service_graphs** (this harness). The call of the root-cause scoring program that
scores a method's service graphs again: the benchmark's service-graph scorer on each case's
graph at a cut, and the mean over the cases. The dry run's `re-scoring` compares those numbers
with the same fields of the landed score file of a `rootcause-servicegraph` entry.

**scored object** (this harness). A thing a result is scored as. An entry of
`structure-population` has two: `type-level`, the cut prediction, and `type-level-ranking`,
the uncut scores, one read's output scored by one function against one target. An entry of
each other scenario has one.

**scored set** (benchmark). Per case, the selected traces in which the fault took. Per-trace
metrics are means over this set.

**scoresweep** (earlier harness). The command that scores every cell of a validation sweep at
every candidate threshold and writes the validation table the freeze reads.

**scoring environment** (this harness). A conda environment that holds exactly one benchmark
version at a pinned commit. Scoring runs there as a separate process; the harness itself never
imports the benchmark. A benchmark version has one, and a scenario may be given one of its own
for a version: the same benchmark and packages under another minor version of Python (the
three root-cause scenarios share one for 0.3.0, on Python 3.12, since the landed root-cause
scores were computed under it).

**scoring program** (this harness). A self-contained file under `scoring/` that calls the
benchmark's scorer and writes its output unchanged, with what ran. Once it has scored a landed
entry it is not edited.

**scoring target** (benchmark). The truth a structure prediction is scored against: the latent
projection of the mechanism over tokens, one per grain (`graphs/scoring-target.json`,
`graphs/scoring-target-session.json`). Every edge has a strength.

**seed** (benchmark). The integer a corpus is generated with. Every rung has seeds 0 to 4. In
this harness it is a coordinate of an entry, never a setting: the harness tells every method
program the seed of its corpus, and a method that draws random numbers draws them from it.

**select** (method: TRACE). Which traces of a case are read: `window` (the trace starts inside
the fault window; used on the ranking axis) or `post-nonok` (rule R; used on the trace axis).
It changes the result.

**selection rule** (this harness). A plan's rule for picking the winner on validation: the
metric, the scored object, and a tie-break for every swept setting and the cut.

**sensitivity (study)** (earlier harness). A study family: validation-only reads at more
particles and a longer session context, on the two smallest rungs. Nothing is frozen from it.

**seqscore** (earlier harness). The command that scores one cell per sequence and writes
`seqscore.json`.

**sequence** (benchmark). One row of a view: the spans of one request tree (request grain) or
of one stitched session (session grain).

**series (latency)** (method: CausalRCA). Which per-service latency series CausalRCA is
trained on: `latency-50` (the median) or `latency-95` (the 95th percentile). Each is a row of
its own, and in this harness a roster entry of its own.

**series (result)** (earlier harness). A sub-row of a root-cause arm with a folder and a score
of its own: a reading of TRACE (`hop0`, `hop1`, `source`, each also as `-subpre`; the first
two are *upstream-closure* and *upstream-only* here), or the latency series CausalRCA was
trained on.

**service** (benchmark). A component of the simulated system that exposes endpoints: the BFF,
a backend or an external.

**session** (benchmark). One client carrying out one scenario.

**settings** (this harness). The values an adapter declares it takes, by name and type. A plan
fixes or sweeps each one; none has a value written in code. The settings file a program is
given holds them and nothing else.

**settings (an external method's)** (earlier harness). The one value of an external method
that is searched on validation: a grid on a validation read, one frozen value on a test read.
Its meaning differs by method and is recorded as `setting_name`: `prior_weight_milli` (LMT),
`decay_ms` (THP), `window_ms` (CausalNET). Not this harness's sense of *settings*.

**shared read** (this harness). A test read that feeds two scenarios: a per-sequence result
scores what the test read of its cell's type-level result stored. A service graph of
`rootcause-servicegraph` is such a result too: its test read is the rank run of its series'
case-level entry. An entry is in exactly one scenario, so each of the two entries states the
read in full, and they are tied by the read as it was recorded (the path of its run record and
the hash of that file). The dry run's check `shared reads` holds it.

**shared score** (this harness). A score file that is the score of two roster entries. Per
failed trace, one run of an arm that reads TRACE's sample graph scored every reading into one
file, so the arm's two roster entries (`rca/<arm>`, `rca/<arm>/source`) carry the same score
and the same prediction, and each names its own row. The targets table says whose file it is
and which entry shares it (`shares`); the dry run's check `shared scores` holds the two to it,
and `closure` passes a score file in two entries only where it does.

**SHD** (benchmark). Structural Hamming distance: false positives plus false negatives over
the universe.

**shipped** (method: TRACE). As released by the method's authors. Of code: the pinned release.
Of a path: the released arithmetic. Of a cut: the method's own threshold rule, a pooled
percentile with a decay over lags, which needs no validation (`shipped_*` settings).

**SID / AID** (benchmark). Structural intervention distance and the adjustment identification
distances: how wrong a predicted graph's causal conclusions would be. See *causal validity*.

**sidecar** (earlier harness). The small JSON file a runner writes beside its score matrix:
counts, wall clock, the searched value, the filled `method_args`, the method's version and
environment.

**skeleton (axis)** (benchmark). Precision, recall, F1 and SHD over unordered pairs, where an
edge of any kind in either direction counts as an adjacency.

**source (reading)** (method: TRACE). The reading in which only a failed position with no
failed parent in the sample graph credits its service. It is the reading of the roster entry
`rca/<arm>/source`.

**span** (benchmark). One element of a sequence: an attempt of an operation, with its outcome,
its start and end times and its parent.

**split** (benchmark). The fixed assignment of every sequence to `train` (80 %), `val` (10 %)
or `test` (10 %), by a hash of its session. In this harness the split is a coordinate of an
entry.

**stage** (earlier harness). One recorded step of the earlier harness's pipeline, named in its
run record.

**staging** (this harness). Keeping a result's prediction files, by content hash, in a store
before the entry that names them is proposed. The earlier harness uses the word for something
else: see *staging ledger*.

**staging ledger** (earlier harness). The earlier harness's rule that a stage above the
smallest rung must name a completed record of the same stage one rung below, and the tracked
file that lists those records. A run-ordering gate. It has no counterpart here, and the import
drops its arguments (`staging_ledger`, `prior_rung_record`).

**stamp** (this harness). The part of an entry's file name that orders it: `v0` for an
imported entry, otherwise the time its last step ended.

**standard suite** (earlier harness). RCAEval, the public root-cause evaluation suite whose
runner, ports and case layout the earlier harness follows.

**start view (study)** (earlier harness). A study family: the request-grain chain run again on
the `start` ordering, with a model trained on that view (`results-start`).

**state (of a point)** (this harness). What has landed at a point: its current `test` entry
where there is one, and its current `val` entry otherwise. Split `val` holds only a point that
stopped before a freeze could be written, so an entry there is always a record of a point *not
run*. A plan labels a point by its state. Where a declared re-run of a scored point fails at
validation, its not-run entry lands at `val` and the scored `test` entry stays the point's
state: the tables go on showing it.

**state token** (benchmark). A token of an observed hidden variable
(`state:<variable>=<value>`), on the twin and metrics variants. A cause only, never an effect.

**statistic** (earlier harness). The quantity an arm scores a pair with, and which the cut
thresholds: an information gain, a Granger difference, a call probability, a fitted edge
probability.

**step** (this harness). One recorded part of a result: a method process (a validation read, a
test read), or a step of the harness's own (scoring, the freeze, a note that a point was not
run).

**strength** (benchmark). Of an edge: the largest total-variation distance between the child's
distributions as the parent changes value, with the other parents at their nominal values.

**strength floor** (benchmark). The strength (0.05 unless stated) at or above which a
projected edge counts as truth. Weaker dependences are left out of the score, not penalised.
`floor` in a score's output. Not a floor in the sense of *floor (method)*.

**stretch arm** (earlier harness). A root-cause arm added by a dated addendum beyond the first
registered set.

**structural limitation** (earlier harness). A field every prediction of the earlier harness
carries: no arm there can emit a bidirected edge.

**study** (this harness). One algorithm measured over a declared grid of settings. A study
plan sets no benchmarking conditions and may land fewer than five seeds per grid point.

**study family** (earlier harness). A set of results beside the main ones that varies one
thing: the start view, the context family, the view order, the sensitivity reads.

**subtract** (method: TRACE). `pre` ranks services by their credit rate in the fault window
minus their credit rate before it; `none` does not. Ranking axis only. A subtracted row is
named `<reading>-subpre`.

**supersede** (this harness). A re-run's entry names, by content hash, the entry it replaces
as current. The replaced entry stays in the record. An entry supersedes only within its own
split folder: no link is made from the `val` folder of a point to its `test` folder.

**sweep** (both harnesses). The settings a plan leaves to validation, each with its candidate
values; in the earlier harness, a validation run over a grid and the command of that name.

**sweep table** (this harness). What a truth host writes when it scores validation: one row
for each candidate at each value of the cut, with the value of the plan's metric and, by
content hash, the validation prediction, its cut form and the *validation score document*. The
plan's rule is applied to it, a *freeze* names it, and *landing* applies the rule to it again
and keeps it in the record under `record/_chosen_on/`.

## T

**table parity** (this harness). A check of the import's dry run: the imported entries give
back every number of the earlier harness's own tables, bit for bit. A table is found by its
own run record, which names the result folder it was written from, and an entry is compared
with every table that holds its row. The earlier root-cause tables hold *pooled tables*, so
their check is of another form (`table parity of root cause`): a row is made again from the
scores the entries of its seeds carry, matched to them by what the row states, and its pooled
file is tied to it by content. A row that is no run of an arm is made again from the
*reference records*, at the context length of the arm the earlier report read it beside.

**target configuration** (this harness). For a root-cause roster entry on one axis, the one
landed configuration of the earlier harness that is the entry's benchmarking conditions at
version 0. An entry's other landed configurations are the same roster entry at other
conditions: in the record and in no comparison table. An arm that reads TRACE's sample graph
is two roster entries, each with a target of its own: the reading *upstream-closure* with no
subtraction for `rca/<arm>`, and *source* with no subtraction for `rca/<arm>/source`.

**tau** (earlier harness). The threshold of the frozen cut, applied strictly: an edge is kept
when its score is above it. This harness says *cut*.

**tau drift** (earlier harness). A diagnostic: how far the threshold that would have been best
on test lies from the frozen one, in decades.

**test read** (both harnesses). The one run of a method on the test split, at the frozen
settings. In an entry this harness ran it is a step, and the entry states when it started
wherever it has that step, at split `val` as at `test`.

**THP** (method: THP). An external structure method: the topological Hawkes process, in which
an event on one node can excite events on nodes within a few hops of it in a topology. A
hill-climbing search over edges under a penalised likelihood. The topology is a hard mask, and
the method returns a graph, not scores.

**time-series** (this harness). The grain of a root-cause roster entry that reads the series
the export bins requests into, one per service, in place of traces. An entry that reads traces
carries `request`. A `time-series` entry carries the export's bin width as a setting,
`bin_width_s`: the earlier harness fixed one width a rung. The targets table states each
roster entry's grain.

**time_scale** (method: CausalNET). The factor that turns milliseconds into CausalNET's own
time unit. `auto` keeps the window at the two units its shipped configuration uses.

**timing (check)** (this harness). A check of the import's dry run: an imported result's
freeze is earlier than the start of its test read, by the two times the earlier harness
recorded. For a cut that the score step applied and the method's run was not given, the freeze
is earlier than the start of that score step instead. See *applied_by (of a cut)*.

**token** (benchmark). An operation with an outcome, written `<op>:<outcome>`. The unit a
sequence model reads and the node of the scoring target. Also *event type*.

**tolerance** (earlier harness). A command that compares TRACE's root-cause output on a GPU
and on a CPU, trace by trace, against a registered threshold (mean Jaccard of the edge sets at
least 0.8). A diagnostic; no score reads it.

**took** (benchmark). A fault took in a trace when a position of the root-cause service in
that trace has outcome `5xx`, `err` or `slow`.

**topology-informed** (earlier harness). Said of an arm that is given the deployment topology:
`floor/topology`, every `<external method>/topology`, and on the root-cause side
`rca/circa-topology`. This harness states it as an information class.

**trace** (benchmark). The spans of one request tree, keyed by a trace id in the request-grain
views.

**TRACE** (method: TRACE). The algorithm the earlier harness was built around: a sequence
model is trained on a corpus's sequences, and probes of that model score how much an earlier
token changes the prediction of a later one. Its arms are named `trace/...`; its root-cause
arms `rca/trace...`. The earlier harness's own *arm class* for it is `reference`; this harness
calls it by name.

**trace axis** (earlier harness). See *axis (root cause)*.

**trace/cli** (method: TRACE). The arm that follows the method's documented command line with
the full layout. `trace/cli-atomic` is the same at the command line's default, the atomic
layout.

**trace/core** (method: TRACE). The arm the method's author recommends: the core probe, with a
sampled past, the divergence taken per particle and then averaged.

**TraceRCA** (method: TraceRCA). A published trace-based root-cause method, run from the
standard suite's reimplementation on the exported spans: spans slower than a threshold learned
before the fault are flagged, and services are ranked by how the flags concentrate on them.

**training settings** (method: TRACE). The twenty settings of the backbone's training, the
same in every landed run: its size (`n_layers`, `d_model`, `n_heads`, `ff_mult`, `rope_theta`,
`dropout`), its optimiser (`lr`, `lr_schedule`, `warmup_steps`, `adam_beta1`, `adam_beta2`,
`weight_decay`, `grad_clip`), its budget (`steps`, `batch_size`, `amp`) and its choice of
checkpoint (`val_every`, `val_batches`, `checkpoint_every`, `model_choice`).

**transfer store** (this harness). Where the hosts of a run pass files to each other, by
content hash: a folder or an object-store prefix. Its location is given to each host when it
starts and is written nowhere.

**truth** (this harness). Every file of a corpus that is not in the method tier or the prior
tier: the graphs, the labels, the oracle.

**truth host** (this harness). A host that holds a corpus's truth and scores. It never runs a
method for that corpus.

**truth_counts** (earlier harness). In a per-sequence score file under
*forced-ok-counterfactual*: ten counts the score run copied from its truth-building run. Seven
are counts of the replay (sequences, candidate pairs, truth pairs) and are carried by an
entry. Three, whose names end in `_landed`, are counts under *first-caller-parent* and are
each a *deprecated field*.

**truthbuild** (earlier harness). The command that builds the forced-OK truth of one landed
read by re-running requests in the benchmark's simulator. `shards` and `null_forcing_ops` are
arguments of its checks. This harness does not carry it over: the benchmark now publishes
sample-level truth.

**twin (variant)** (benchmark). The same simulation with every hidden variable written out.
Its scoring target is a DAG, so SID and AID apply.

**two reads (check)** (this harness). A check of the import's dry run: an imported result's
validation read and test read were given the same settings, except those the classification
lists as allowed to differ.

**type-level axis** (earlier harness). Scoring one edge set over token pairs for a whole
corpus, with the benchmark's scorer. Opposed to the per-sequence axis.

## U

**universe** (benchmark). The ordered token pairs that are scored: both operations distinct
and in co-occurrence support. A predicted edge outside it is counted and not scored.

**unreachable tokens** (earlier harness). A diagnostic: tokens of the alphabet that a view's
vocabulary never gives an id, so that no arm reading the view can emit them.

**unscored block** (this harness). The part of a format-0 entry that holds the earlier
harness's own diagnostics, field by field from a fixed list. None of it is a column of a
table.

**upstream closure** (method: TRACE). From a failed position of a trace, every position
reachable by following parents in the sample graph. The rule that credits the services found
there.

**upstream-closure** (method: TRACE). The reading that credits the services upstream of a
failed position and that position's own service: the *upstream closure* with its starting
point. The earlier harness's `hop0`. It is the reading of the roster entry `rca/<arm>`.

**upstream-only** (method: TRACE). The reading that credits the services upstream of a failed
position and not that position's own. The earlier harness's `hop1`. It is *not migrated*: no
entry is at it, and no carried score holds a row of it.

## V

**validation read** (both harnesses). A run of a method on the validation split, to choose a
setting or the cut.

**validation score document** (this harness). The scoring program's output for one validation
prediction at one value of the cut, written in canonical JSON. A row of a *sweep table* names
it by content hash, and *landing* keeps it in the record beside the table, so that the record
alone shows what a choice was made on. The validation predictions themselves are not kept.

**validation scoring (service graph)** (this harness). A scoring of CausalRCA's service graph
on the corpus of seed 0, over the whole grid of cuts. It is a step of the *graph freeze* of
its rung and series and no result: the import lists its score file as not imported, with that
reason, and states it as a step of each test entry that names the freeze.

**validation settings** (this harness). In a format-0 entry's freeze: each setting whose value
at the validation read was another one than the test read's, with that value. The earlier
harness chose its cuts on half the test read's sample from the second rung up.

**validation table** (earlier harness). The scoresweep's output, `val-table.json`: one row per
arm, path, cut, grain, context, particles and threshold, with the scorer's numbers.

**variant** (benchmark). One of three versions of an instance and seed that differ in what is
observable: `latent`, `twin`, `metrics`. A coordinate of an entry.

**variant token** (benchmark). A token for a non-OK outcome of an operation that is frequent
enough in training to get an id of its own in the model vocabulary. A second sense of
*variant*.

**version 0** (this harness). The adapter version of every imported result. It is never run.
Its settings are exactly those the imported results carry, under the earlier harness's names.

**view** (benchmark). The correlated sequences of a corpus at one ordering and one grain
(`views/end-request`, `views/end-session`, `views/start-request`, `views/start-session`),
split into train, validation and test.

**view order (study)** (earlier harness). A study family with no model: over sampled
sequences, how often the cause token of a true edge precedes its effect token, at each
ordering (`results-vieworder`).

## W

**window position** (benchmark). The index of a token in a trace as a root-cause arm of TRACE
counts it, after the context: position p is token p + c - 1.

**window_ms** (method: CausalNET). CausalNET's searched value: the time window of its
attention, in milliseconds.

**written (of a dry run's report)** (this harness). The block of a *dry run*'s report that
names everything the dry run wrote by one hash: every entry without its staging receipts, each
by its cell of the tag; every *reference record*; every first declaration of *benchmarking
conditions*; and the list of what is not imported. The hash does not depend on the host, the
folder or the time, so two hosts that state one hash wrote the same import.
