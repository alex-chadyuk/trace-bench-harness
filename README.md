# trace-bench-harness

A harness for benchmarking algorithms on [trace-bench](https://github.com/alex-chadyuk/trace-bench)
datasets. Any algorithm joins through one adapter contract; results are kept in this
repository as an append-only record.

**Status: under construction.** So far the repository holds the package skeleton, the
command with its first sub-command, and the tests that guard the repository itself. No
algorithm can be run and no result is recorded yet.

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

## Tests

```
ruff check .
ruff format --check .
pytest
```

The same three commands run on every pull request.

## Licence

MIT; see `LICENSE`. Some files are adapted from earlier harnesses: `NOTICE` carries their
licence notices and `SOURCES.md` lists each file with its source.
