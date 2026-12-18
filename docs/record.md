# The results record

Results are kept in this repository, under `record/`, one file per entry:

```
record/<scenario>/<benchmark>/<rung>/<variant>/<entry>/<conditions digest>/conditions.json
record/<scenario>/<benchmark>/<rung>/<variant>/<entry>/<conditions digest>/seed=<k>/<split>/<stamp>-<sha8>.json
```

`<entry>` is a roster entry's name with `/` written `__`. `<stamp>` is `v0` for an imported
entry and the UTC time its last step ended otherwise (`20261202T153000Z`). `<sha8>` is the
first eight hex characters of the content hash of the entry's own bytes, so an edit to a
landed entry shows in the tree.

## Append-only

An entry is never edited or deleted. A re-run lands as a new entry that names, by content
hash, the entry it supersedes; the entry that nothing supersedes is the *current* one. The
entries at one set of coordinates form one chain: one current entry, and one successor per
entry. Two results that differ only in their conditions sit in different folders, are both
current, and neither supersedes the other.

The split is a coordinate, so the `val` folder and the `test` folder of a point each hold
a chain of their own, and an entry supersedes only within its own. The `val` folder holds
nothing but records of a point that stopped before a freeze could be written. What has
landed at a point is its current `test` entry where there is one, and its current `val`
entry otherwise ([the chain](chain.md), *A plan*).

## The written forms

- **Canonical JSON:** sorted keys, no spaces, UTF-8, Python's shortest round-trip form for
  floats; not-a-number and infinity are refused. A value with a declared type is coerced to
  it first, so one setting has one written form.
- **Content hash:** SHA-256 of raw bytes, written `sha256:<64 lowercase hex>`.
- **Folder hash:** the content hash of the canonical JSON of
  `[[relative path, content hash, bytes], ...]`, sorted by path.
- **Conditions:** `{"settings": {...}, "grain": ..., "data": "whole" | {unit, percent, draw, seed}}`.
  Their digest is the first sixteen hex characters of the SHA-256 of their canonical JSON.

`tests/data/canonical-vectors.json` holds inputs with their expected bytes, hashes and
digests. A test fails if that file changes.

## Entry formats

Every entry states the format it is written in. A format's field list is a small JSON file
that the harness's own validator reads; every field is required, and a refusal names the
first one missing.

- **Format 1** (`src/tbharness/record/formats/schema-1.json`, with the step manifest's fields
  in `src/tbharness/manifest-1.json`) is a result this harness ran. Every step of it leaves a
  manifest: what it read and wrote, each by content hash, the exact command, the program,
  and what its host was marked with. A later step names what it read from an earlier one by
  the same hash, so the steps form a chain from the first to the scores. The freeze names its
  chosen settings by a content hash that the test read's manifest also names.
- **Format 0** (`schema-0.json`) is a result imported from the earlier harness. It has no
  manifests and no hash links; it carries the times, commits, replica names and hashes that
  harness recorded. With no link, the order of freeze and test read is checked on the two
  recorded times. A freeze's cut may say that the score step applied it (`applied_by:
  score`), where the method's run was given no cut: such a freeze is held to be earlier
  than the start of that score step instead (owner's ruling, 2026-12-09, for the service
  graph of the import).

A step of a format-1 result is a method process, whose program is `<adapter>:<roster entry>`
and which states its isolation, or a step of the harness's own (`tbharness:<step>`): scoring,
the freeze, a note that a point was not run. A step on the truth side is always the
harness's own.

A point that was left without a result, because a method process was stopped at a cap or
failed, or because its validation could not be scored, is recorded as **not run**: every
score is `{"not_run": <reason>}`, no prediction file is held, and the last step is the truth
host's note. It sits at the coordinates of the split that did not run, and a later plan
that declares the re-run supersedes it. A format-1 entry is wholly scored or wholly not
run: one that scores some objects and says of others that they were not run is refused,
and so is one whose `scores` is empty.

In format 1, `freeze` follows the split and `test_read_started` follows the test read. A
`test` entry carries a freeze and a `val` entry none. An entry states `test_read_started`
wherever one of its steps is a test read (a method process that wrote a test prediction),
at `val` as at `test`, and it is the start of that step; a `test` entry whose test read
left no result states the start of the process that failed; a `val` entry with no test
read states none. Two steps that read test are refused: a point's test is read once.
Format 0 is as it was: an imported `test` entry may state `freeze: null`.

An earlier format is converted as it is read. Its file stays as written, and a field it did
not carry reads back as *not recorded*, never with a supplied value.

A format's schema may change until the first entry of that format lands. After that a test
fails if it changes.

## Landing

```
tbh land --root . --entry <proposed entry.json> --staging <folder store> --rerun not-declared
tbh record check --root .
```

A result's prediction files are staged first, in a store that keeps each file under its
content hash. `tbh land` fetches each file the entry names, hashes it again, writes a receipt
into the entry, and then writes the entry into the record. It refuses, naming the fault:

- an entry that states no format, or is missing a field of its format;
- a prediction file that is not staged, or whose content does not match the hash the entry
  names;
- a broken link between steps, or between the freeze and the test read;
- a step that states neither the replica that ran it nor that it ran off the cloud;
- a step whose environment lock is not staged with the result;
- a method step and a truth-reading step of one corpus on one host;
- a second current entry at occupied coordinates, or a second successor of one entry;
- a re-run at occupied coordinates that the plan does not declare;
- a private identifier anywhere in the entry.

A step names the environment it ran in by the content hash of that environment's lock. The
host that built the environment is gone by the time its result lands, so the lock travels
with the result and landing keeps it under `record/_env/`.

Overrunning a planned budget is not a fault: the entry records the planned budget (or
"no budget stated") and the actual spend.

An entry written by `tbh land` is proposed in a pull request. It has landed for the record
when that pull request is merged.

## Beside the entries

Three folders of the record hold something other than entries. Each is append-only too.

- `record/_env/<hash>.txt`: environment locks, one per environment a landed step ran in.
- `record/_declared/<scenario>/<benchmark>/<rung>/<variant>/<grain>/<entry>/`: the
  benchmarking conditions declared for a roster entry in one block of a table. The
  declarations of one entry and block form a chain, each naming the one it replaces.
- `record/_freezes/...`: freezes, where a plan requires them committed before test is read.
