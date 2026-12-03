# The import of the earlier harness's results

The lab's earlier harness lives in another repository. The results it had landed when the
benchmark paper was submitted are imported into this record as entries at adapter version 0,
in entry format 0 ([the results record](record.md)). Version 0 is never run by this harness:
it is defined by the import, and its settings are exactly the ones the imported results
carry, under the earlier names.

`imports/predecessor-2026-11-14/` holds what defines the import:

- `source.toml`: the repository, the one commit that is read, and where its two result trees
  sit. The import reads tracked files of that commit and nothing else.
- `classification.toml`: what each argument of the earlier harness is to this one. **A draft,
  for the owner's review.**

## The classification

The earlier harness recorded every run as a command with its arguments. The classification
gives each argument of each command one class:

| Class | What becomes of it |
|---|---|
| `setting` | Kept, under its earlier name, in an entry's conditions |
| `chosen` | Kept, under its earlier name, among the freeze's chosen values |
| `cut`, `freeze` | Kept in the entry's freeze |
| `coordinate`, `grain`, `entry` | Say where the entry sits: its corpus, its grain, its roster entry |
| `place` | Where a step ran |
| `provenance` | Names an earlier record; carried as a source record where that file is tracked |
| `sweep`, `scoring` | Not carried by an entry |
| `mechanics` | Dropped: folders, interpreters, devices, workers, profiles |

The table decides what version 0 calls a setting. With the written form of conditions and
the schema of format 0, it fixes the address of every imported entry for good, so the import
fails closed. It stops, naming the fault, at:

- an argument found in the tag's records that the table does not classify;
- a row of the table that no record matches;
- a value that would be kept in an entry and reads as a path or holds a private identifier.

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

At the tag there are 6,177 run records of 24 commands, with 334 pairs of command and
argument under 130 distinct names. The draft classifies all of them.

## Not built yet

What turns the classified records into entries; the dry run of the whole import to a scratch
folder; and the checks on it: that every landed score file is in exactly one entry or listed
as not imported with its reason, that every freeze precedes its test read, that the tables
come out the same, that cutting a saved ranking at the imported cut gives the saved
prediction, and that saved predictions re-score exactly. No entry is proposed before all of
them pass.
