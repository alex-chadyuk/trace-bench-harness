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
fails if it changes. Format 0 is frozen: its first entries, the import's, landed on
2026-12-24, and the owner confirmed the schema as it stood. Format 1 is free until the
first result this harness runs lands.

## Landing

```
tbh land --root . --entry <proposed entry.json> --staging <folder store>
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
- a plan the entry names that the checkout does not hold, or holds with other content, or
  that has no entry the result was run under;
- a sweep table or a validation score document the freeze names that is not staged, is not
  the content it is named by, or is not written in canonical JSON;
- a choice that the plan's rule, applied again to that sweep table, does not give;
- a second current entry at occupied coordinates, or a second successor of one entry;
- a re-run at occupied coordinates that the plan does not declare;
- a private identifier anywhere in the entry.

A step names the environment it ran in by the content hash of that environment's lock. The
host that built the environment is gone by the time its result lands, so the lock travels
with the result and landing keeps it under `record/_env/`.

**Landing reads the plan an entry names.** An entry of this harness states its plan by path
and content hash, and landing reads that file from the checkout's `plans/`. It takes two
things from it, and nobody states either to it. One is whether a re-run is declared: where
the entry's own split folder holds a current entry, the plan's entry for this result has to
declare the re-run of the point's state, by its hash or by its adapter version. The state
may sit in the other split folder, and it is read for that one question; occupancy and
supersession stay within the entry's own folder. The other is the rule of the choice. A
plan that a landed entry names is not edited afterwards: an edited one is no longer the
file the entry names, and `tbh record check` says so. An imported entry names no plan, so
none is read and it cannot be a re-run; its format has no successor to name.

**What a freeze names of its choice is kept.** The freeze of a result names the sweep table
its choice was made on and the validation score documents the table's rows name, each by
content hash. They travel with the result, and landing keeps them under
`record/_chosen_on/<sha256>.json`, so that the record alone shows the choice. Before it
does, it asks that the table's rows name exactly the validation predictions and the score
documents the freeze lists; that a row's value is the plan's metric read from the score
document the row names; that the rows are the plan's candidates, each at each value of its
cut, once; and that the row the plan's rule picks holds the chosen settings and the cut
the freeze states. A value the plan lists is compared with the written form the table
holds, so no adapter declaration is needed and an entry stays checkable when its adapter
has moved to a later version. The validation predictions are not kept. A point not run at
`test` has a freeze and keeps what it names; a point not run at `val` has none.
`tbh record check` asks all of this again of every landed entry, from the record.

Overrunning a planned budget is not a fault: the entry records the planned budget (or
"no budget stated") and the actual spend.

An entry written by `tbh land` is proposed in a pull request. It has landed for the record
when that pull request is merged.

## Choices approved as built

The pull request that built the record ended with ten choices the build had made. The
owner ruled on them on 2026-12-18, as they stand on `main` that day, and reversed the
ninth on 2026-12-22.

1. **An entry's identity is the content hash of its canonical bytes.** `supersedes` names
   that hash in full; the file name carries its first eight hex characters.
2. **An entry file is canonical JSON exactly:** one line, no trailing newline.
3. **A format-1 stamp is the time the entry's last step ended,** not the time of landing,
   written `20261202T153000Z`.
4. **How an entry is tied to its steps.** A step that reads the chosen settings names
   them with role `chosen-settings`; a prediction file is `prediction:<object>`, a
   validation prediction `validation:<object>`; a score is `score:<object>`, by the hash
   of the canonical JSON of the scoring program's output; the freeze is `freeze`. The
   last step is a truth-side step: the scoring step, or the truth host's note for a point
   not run.
5. **"No gap" in the chain** is: every step but the last wrote something a later step
   read.
6. **A scored object recorded as not run,** ruled in three parts. That "an entry with no
   score at all is refused" is superseded by "Not run is an entry" ([the chain](chain.md),
   *Choices approved as built*): only an empty `scores` map stays refused. That one scored
   object may be not run beside others that are scored is narrowed: a format-1 entry is
   wholly scored or wholly not run, and the reader refuses the mixed form. And the reason
   of a not-run entry stays a string in the format; the fixed sentences are kept by the
   chain.
7. **Coercion makes one conversion:** a whole number given for a declared float becomes
   that float, and -0.0 becomes 0.0. Anything else not of its declared type is refused.
8. **Landing refuses an entry that holds a private identifier,** by the repository's own
   hygiene patterns.
9. **`--rerun declared | not-declared` is stated by the caller.** `tbh land` keeps it,
   `tbh job collect` prints it from the description's label, and landing does not read
   the plan. Approved on 2026-12-18 as the standing arrangement, and **reversed in full
   by the owner on 2026-12-22** (17, below). `tbh land` takes no such word since
   2026-12-23.
10. **`tbh record check`,** which the plan did not ask for.

On a validation read's entry, which the PRD and the plan left open, the owner ruled the
same day:

11. **`test_read_started` follows the test read, not the split.** A format-1 entry states
    it wherever it has a test-read step, at `val` as at `test`; `freeze` stays null at
    `val`. Format 0 is untouched.
12. **An entry supersedes the current entry of its own split folder,** at `val` as at
    `test`. A point's state is its current `test` entry where there is one and its current
    `val` entry otherwise. No link is made across split folders. Before this was built, a
    test showed that a declared re-run failing at validation a second time could not
    land: its entry named nothing to supersede and was refused as a second current entry.
13. **The difference between the formats stays:** a format-0 test entry may state `freeze:
    null`; a format-1 test entry may not.

Accepted on 2026-12-22, as built (two refusals of the format-1 reader that the ruling on
`test_read_started` did not name):

14. **A point's test is read once.** The reader refuses an entry in which two steps read
    test.
15. **`test_read_started` is the start of the entry's test-read step** where it has one;
    any other time is refused.

Ruled on 2026-12-22, with the form of [what a freeze names](validation-artefacts.md):

16. **What a freeze names is kept with the result,** in the repository: the sweep table
    and the validation score documents, under `record/_chosen_on/`. Landing checks the
    choice again by applying the plan's rule to the kept sweep table. The validation
    predictions are not kept, so they have no receipt and format 1 does not change.
17. **Landing reads the plan an entry names and takes the re-run declaration from it,**
    in place of a `--rerun` stated by the caller. This reverses choice 9 in full. An
    entry that names no plan, as every format-0 entry does, has none read and cannot be
    a re-run. A plan in `plans/` that a landed entry names is kept unedited from then
    on.

Confirmed on 2026-12-23, where 17 meets 12:

18. **Landing reads a point's state only to ask the plan whether it declares the
    re-run.** A re-run is declared by the hash of a point's state, or by its adapter
    version, and the state may sit in the other split folder: a scored point with an
    older not-run record at `val`, whose declared re-run fails at validation, lands a
    `val` entry that supersedes the one at `val`, while the plan names the `test` entry.
    Occupancy and supersession stay within the entry's own split folder (12). Only where
    that folder holds a current entry does landing ask the plan the entry names whether
    it declares a re-run of the point, and for that one question it reads the point's
    state as the plan does.

**16 to 18 were built on 2026-12-23** (*Landing*, above). The build made four choices the
approved text did not state, and the owner accepted all four later that day, as built:

19. **A row's value is checked against the score document it names:** at landing, the
    plan's metric, read from the kept document, has to be the number the sweep table
    states, and a difference refuses the landing. The approved form asked that the
    documents be kept; this is what keeping them lets landing ask.
20. **A kept document is named by its whole content hash,** 64 hex characters, as the
    plan's layout writes it (`record/_chosen_on/<sha256>.json`). An environment lock under
    `record/_env/` is named by 16.
21. **The plan's listed values are compared with the table's written forms,** not coerced
    by the adapter's declared types; a whole number given for a float is the one
    conversion. So the check needs no adapter declaration and is made of every landed
    entry, where the check of declared settings leaves an entry of an earlier adapter
    version alone.
22. **Which of a plan's entries a result was run under** is found by its roster entry and
    adapter version, its corpus, its grain and its fixed settings. A plan that holds none,
    or more than one, is refused at landing.

## Beside the entries

Four folders of the record hold something other than entries. Each is append-only too.

- `record/_env/<hash>.txt`: environment locks, one per environment a landed step ran in.
- `record/_chosen_on/<sha256>.json`: what a landed entry's freeze names of its choice, the
  sweep table and the validation score documents, each in canonical JSON under its content
  hash. Two entries whose freezes name a document of the same content share the file.
- `record/_declared/<scenario>/<benchmark>/<rung>/<variant>/<grain>/<entry>/`: the
  benchmarking conditions declared for a roster entry in one block of a table. The
  declarations of one entry and block form a chain, each naming the one it replaces.
- `record/_freezes/...`: freezes, where a plan requires them committed before test is read.
