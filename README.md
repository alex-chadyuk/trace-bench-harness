# trace-bench-harness

A harness for benchmarking algorithms on [trace-bench](https://github.com/alex-chadyuk/trace-bench)
datasets. Any algorithm joins through one adapter contract; results are kept in this
repository as an append-only record.

**Status: under construction.** So far the repository holds the package skeleton, the tests
that guard the repository itself, and scoring: a scoring environment for benchmark version
0.3.0, scoring programs for the two scenarios, and the five-seed summary. No algorithm can be
run and no result is recorded yet.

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

```
tbh bench env build --root . --benchmark 0.3.0     # build the scoring environment, then check it
tbh bench env check --root . --benchmark 0.3.0     # exactly one benchmark, at the pinned commit?
tbh score --root . --benchmark 0.3.0 --scenario rootcause --call score_rca \
    --predictions <folder> --truth <corpus folder> --args <arguments.json> --out <result.json>
tbh score-compare --scored <result.json> --landed <a landed score file>
```

Each scoring program lists its calls, and the arguments each call takes, at the top of its
file. `tbh score-compare` reports whether a re-scored result equals a landed one exactly:
the same types, keys and lengths, and the same bits in every number.

A table's five-seed summary (mean, sample standard deviation, quantiles) is computed by the
harness. `tbh bench check-summary` checks it bit for bit against the benchmark's own summary
function when a benchmark version is added, and keeps the values compared in
`benchmarks/<version>/summary-check.json`; the tests recompute them without a scoring
environment.

`checks/rescore_public.py` re-scores landed results of the earlier harness from public files
and compares them exactly. The test workflow runs it on every pull request.

## Tests

```
ruff check .
ruff format --check .
pytest
```

The same three commands run on every pull request. Tests that run a scoring program for real
are skipped, and say so, on a machine where the scoring environment is not built.

## Licence

MIT; see `LICENSE`. Some files are adapted from earlier harnesses: `NOTICE` carries their
licence notices and `SOURCES.md` lists each file with its source.
