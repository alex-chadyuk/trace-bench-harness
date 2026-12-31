# trace-bench-harness

A harness for benchmarking algorithms on [trace-bench](https://github.com/alex-chadyuk/trace-bench)
datasets. Any algorithm joins through one adapter contract; results are kept in this
repository as an append-only record.

**Status: under construction.** So far the repository holds the package skeleton, the tests
that guard the repository itself, scoring (a scoring environment for benchmark version 0.3.0,
scoring programs for the five scenarios, the five-seed summary), the written forms of the
record, and the barrier between methods and truth, with the two floors as the first
adapters. The record holds the results imported from the lab's earlier harness, 2,744
entries at adapter version 0; no result that this harness ran is recorded yet.

## Install

The harness uses conda. The core environment is small: it holds no benchmark version and no
deep-learning stack.

```
conda env create --file environment.yml
conda run --name trace-bench-harness python -m pip install --no-deps --editable .
conda activate trace-bench-harness
```

## The command

```
tbh --help
tbh hygiene --root .
```

Every setting of every sub-command is a required argument. Nothing falls back to a value
written in code, so the arguments recorded for a run are enough to repeat it.

`tbh hygiene` checks a repository tree against the rules a public record has to keep: no
private identifier, no patch file against an algorithm, and no generated data, binary
artifact or infrastructure definition among the files git tracks.

## Scoring

The harness never imports the benchmark. Each benchmark version has a conda environment of
its own, which holds exactly that version, installed at the commit `benchmarks/pins.toml`
names. Scoring is a separate process: a scoring program under `scoring/`, run by that
environment's interpreter, which writes the benchmark's own output unchanged with provenance
fields added.

A scenario is scored in its version's environment unless `benchmarks/pins.toml` gives it one
of its own for that version: the same benchmark at the same commit, and the same packages,
under another minor version of Python. For 0.3.0 the three root-cause scenarios share one,
on Python 3.12, and the two structure scenarios are scored in the version's, on 3.11: every
landed score of the earlier harness is scored again under the interpreter it was computed
with, because the benchmark's ranking scorer adds with the language's built-in sum, which is
not the same sum in both.

A scenario is one truth and one scorer, and there are five: `structure-population` (a graph
over event types), `structure-sequence` (the edges among one sequence's own positions),
`rootcause-case` (the root cause of a fault case), `rootcause-trace` (the root cause, for
every failed trace of a case) and `rootcause-servicegraph` (the service graph a root-cause
method learns). `docs/five-scenarios.md` says what each is scored against.

```
tbh bench env build --root . --benchmark 0.3.0 --scenario structure-population   # build, then check
tbh bench env build --root . --benchmark 0.3.0 --scenario rootcause-case
tbh bench env check --root . --benchmark 0.3.0 --scenario rootcause-case   # is it what its pin says?
tbh score --root . --benchmark 0.3.0 --scenario rootcause-case --call score_rca \
    --predictions <folder> --truth <corpus folder> --args <arguments.json> --out <result.json>
tbh score-compare --scored <result.json> --landed <a landed score file>
```

Each scoring program lists its calls, and the arguments each call takes, at the top of its
file. `tbh score-compare` reports whether a re-scored result equals a landed one exactly:
the same types, keys and lengths, and the same bits in every number.

A table's five-seed summary (mean, sample standard deviation, quantiles) is computed by the
harness. `tbh bench check-summary` checks it bit for bit against the benchmark's own summary
function, in every scoring environment of the version, when one is added, and keeps the
values compared in `benchmarks/<version>/summary-check.json`; the tests recompute them
without a scoring environment.

`checks/rescore_public.py` re-scores landed results of the earlier harness from public files
and compares them exactly. The test workflow runs it on every pull request.

## The record

Results are kept in this repository as an append-only record: one file per entry, in a
canonical written form, each step of a result leaving a manifest linked to the next by
content hash. `docs/record.md` describes the forms, `tbh land` and `tbh record check`.

## The barrier

No algorithm ever reads a truth file. Every adapter's program runs in a container with no
network, no credentials, read-only inputs and one writable folder; a machine either runs
methods for a corpus or holds its truth, never both; and a host that cannot give a method
process all of its protections is refused, with no setting that runs one anyway.
`docs/barrier.md` describes the marks, the tiers of a fetch, the preflight, adapter
environments and what an adapter is.

```
tbh host check --root . --device none --work <new folder> \
    --memory-gib 1 --processes 256 --seconds 300 --threads 1
tbh env build --root . --adapter floor --memory-gib 6 --processes 4096 --minutes 30
```

## The chain

A result is planned before it is run: a dated plan under `plans/` states what will be run and
the rule for every choice made on validation. `tbh describe` turns a plan into what each host
of the run must provide and do, numbered and never named; `tbh job exec` carries out one
host's part; the hosts pass files through a transfer store by content hash; and the truth
host writes the proposed entry. Where a setting is chosen on validation the method host
waits for it before it reads test; where only the cut is chosen it waits for nothing, and
the freeze is written before test is scored. `docs/chain.md` follows a result from its plan
to its landing.

```
tbh plan resolve --root . --plan plans/<plan>.toml
tbh describe --root . --plan plans/<plan>.toml --out <description>
tbh job exec --root . --description <description> --host 1 --store <location> \
    --place replica:<name> --work <folder> --cache <folder>
tbh job collect --description <description> --store <location> --out <folder>
tbh roster --root .
```

`checks/chain_public.py` runs the whole chain on the public smallest rung for the two floors
and compares the result with the earlier harness's landed numbers exactly. The test workflow
runs it on every pull request.

## The import

The results of the lab's earlier harness are imported as entries at adapter version 0:
2,744 entries under `record/`, with 65 reference records and 382 first declarations of
benchmarking conditions, and under `imports/` the tables that define the import and the
list of every earlier score file that was not imported, by reason. A dry run writes the
whole import to a scratch folder and checks it, and on a host that holds truth it scores
the saved predictions again; `tbh import propose` writes the entries only when it is given
the report of a dry run that passed. `docs/import.md` describes all of it.

## The reporter

Tables are made from the record alone. The rows of a comparison table are read from the
declared benchmarking conditions, and a cell shows a number only for five seeds or more of
one algorithm version. That layer is built; the tables, the paired comparisons and the
roster as outputs are not yet. `docs/reporter.md` describes what is built and what the
owner has still to rule on.

## Glossary

`docs/glossary.md` defines, in alphabetical order, the words of the benchmark, of this
harness, of the earlier harness whose results are imported, and of the methods they run. It
says of each word whose it is, and marks a word that belongs to one method only.

## Tests

```
ruff check .
ruff format --check .
pytest
```

The same three commands run on every pull request. Tests that run a scoring program for real
are skipped, and say so, on a machine where the scoring environment is not built. Tests that
run a container are skipped, and say so, on a machine with no container runtime; the test
workflow runs them for real.

## Licence

MIT; see `LICENSE`. Some files are adapted from earlier harnesses: `NOTICE` carries their
licence notices and `SOURCES.md` lists each file with its source.
