# What a freeze names: keeping it with a result

**Proposed on 2026-12-18, for the owner. Nothing of it is built.** A freeze of a result this
harness runs names what its choice was made on: the sweep table, the validation
predictions and their scores, each by content hash ([the chain](chain.md), *The freeze*).
The owner ruled on 2026-12-18 that a validation read is a step of its point's test entry
and not an entry, and that what the freeze names is not yet kept with the result: that is
unfinished work of format 1. This page says where the three things are today, proposes how
two of them are kept, and gives measured sizes for the third, which the owner decides
separately.

## Where they are today

Read in the code at `main` on 2026-12-18 (commit `2a635b63985979a3`, `src/tbharness/job.py`),
not from the documents. The transfer store is written at four places and no other.

| What the freeze names | Written by | Where it is | In the record, or in the landing staging folder |
|---|---|---|---|
| The sweep table (`chosen_on.sweep_table`) | the truth host's `val-score` step | the truth host's work folder, and the transfer store's **results** area: `freeze_the_choice` puts it there as an item of the point's `frozen` crossing | no: `tbh job collect` fetches the `result` crossing only (the entry, its test prediction files, the locks), and from `frozen` only the freeze of a plan that requires it committed |
| The validation predictions (`chosen_on.predictions`) | the method host's validation reads | the method host's work folder, the store's **from-method** area (`send`), and the truth host's work folder once received | no |
| The validation score documents (`chosen_on.scores`) | the scoring call, in `_score_validation` | **only the truth host's work folder** (`<point>/val-score/candidate-<i>/cut-<j>/`): no line puts one into the store. The sweep table holds the hash of each and the one metric value read from it | no |

So the three locations are as the ruling states them. Two things follow. A landed result
names by hash three kinds of file that nobody can fetch once the run's hosts and its
transfer store are gone. And the cut prediction a validation score was computed from (the
validation prediction cut at one value) is in the sweep table by hash too, and is likewise
only on the truth host; it can be made again from the validation prediction and the value.

## Proposed: the sweep table and the validation score documents

Both are small canonical JSON documents that the freeze already names by content hash, and
both are needed to show from the record alone that the rule picked what the freeze says.
The proposal keeps them the way an environment lock is kept, with no change to format 1.

1. **The truth host keeps them with the result.** Each validation score document is
   written in canonical JSON, so that the file's hash is the hash the sweep table and the
   freeze name. The sweep table and the score documents become items of the point's
   `result` crossing, beside the entry, its prediction files and the locks. A point not
   run at `test` has a freeze, so it keeps them too; a point not run at `val` has none
   and keeps nothing.
2. **`tbh job collect`** copies them into the landing staging folder, each checked against
   its hash, as it does the locks.
3. **`tbh land`** fetches from staging every hash the entry's freeze names under
   `chosen_on.sweep_table` and `chosen_on.scores`, refuses an entry one of which is not
   staged or does not have that content, and writes each under

       record/_chosen_on/<hash>.json

   which is append-only like `record/_env/`. Landing also refuses a sweep table whose rows
   do not name exactly the predictions and scores the freeze lists, or in which the row
   the plan's rule picks is not the freeze's cut and chosen settings. That last check
   needs the plan, which landing does not read today: see the first point for the owner.
4. **`tbh record check`** asks the same of every landed format-1 entry with a freeze.
5. **Format 1 does not change:** the freeze names the hashes already. Format 0 is not
   touched: an imported entry names the earlier harness's validation tables as tracked
   files of that repository.

What it costs, from sizes measured on 2026-12-18:

| Document | Size | How many a point |
|---|---|---|
| A sweep table row | 297 bytes with no swept setting, 326 with two (canonical bytes of a row built by hand: three content hashes, the cut, the value, the settings) | one for each candidate and cut value |
| A score document of `structure-population` | median 4.4 kB, largest 4.6 kB (the scorer's output in the 1,720 imported entries the dry run wrote) | one for each row whose scored object is cut, else one a candidate |
| of `rootcause-case`, `rootcause-servicegraph` | median 1.1 kB (555 and 24 entries) | |
| of `rootcause-trace` | median 37.9 kB, largest 65.8 kB (245 entries) | |

By arithmetic on those sizes, not by measurement: an entry of `structure-population` that
sweeps nothing and lists 4 cut values (as the plan shown in [the chain](chain.md)) keeps a
table of about 1.2 kB and 4 score documents, about 18 kB; at 15 values, 4.5 kB and 66 kB.
If every one of the 1,720 imported cells were run again at 15 values, that would be about
113 MB of score documents in the repository and 8 MB of tables.

## For the owner to decide separately: the validation predictions

They are the large part. Measured, all on files of the earlier harness, since this harness
has run no method on a real corpus yet:

- **A test prediction, as the import holds it** (3,545 distinct files, 13.46 GiB, in the
  2,744 entries of the dry run of 2026-12-17). The ranking a structure method emits
  (`type-level-ranking`), median and largest by rung: xs 94 kB and 0.42 MB; s 755 kB and
  8.4 MB; m 3.7 MB and 20.9 MB; l 6.2 MB and 33.0 MB; xl 7.7 MB and 35.3 MB. A per-trace
  ranking: xs 0.49 MB; s 16.4 MB; m 18.6 MB; l 13.6 MB; xl 14.0 MB (medians).
- **A validation read of a floor, in the earlier harness** (the folders the laptop holds:
  ten a rung, two files each): median 0.07 MB at xs, 0.35 MB at s, 2.39 MB at m, for the
  two files of a read together.
- **A validation read of a swept method.** The one measure there is: the folders of
  TRACE's validation sweep at rung l that the laptop holds, 20 of them, six files each,
  median 349 MB a folder and 11.8 GB together. What each file holds was not read, and the
  layout is the earlier harness's, where this one would keep one prediction file a
  candidate: it is a mark of scale and not an estimate. 166 of the 296 folders of
  validation scorings are not on the laptop and were not measured.

What keeping them would mean: one file a candidate and point in the prediction store
beside the test prediction (never in the repository), staged at landing and published
with the rest. An entry that sweeps nothing would keep one more file, from the same
program as its test prediction; one that sweeps `G` candidates would keep `G` more. No
size of either has been measured in this harness. Nothing in format 1 would have to
change to name them, since the freeze does; a receipt for each, as a test prediction has,
would need a place in the entry, which is a change of format 1 before its first entry
lands.

## For the owner

1. **Whether landing checks the choice itself** (re-applies the plan's rule to the kept
   table). It is the one check that makes the kept table more than a file, and it needs
   the plan at landing: the plan's hash is in the entry and the plan is a tracked file, so
   landing can read it, but the standing arrangement of 2026-12-18 is that landing does
   not read the plan. Without it, landing checks only that the table, the scores and the
   freeze name each other.
2. **Whether the score documents go into the repository or into the prediction store.**
   The proposal says the repository, with the table, so that the record alone shows the
   choice. The other way keeps the repository smaller by the larger of the two figures
   above and leaves the table's values unverifiable without the store.
3. **The folder's name,** `record/_chosen_on/`, after the freeze's field.
4. **The validation predictions:** kept or not; and if kept, with a receipt in the entry
   (a change of format 1) or without.
5. **The PRD and the plan.** Neither says where what a freeze names is kept. If the form
   is approved, the plan's record layout (D2) gains a folder, and Non-Negotiable 8's
   sentence on the freeze may want a clause. No wording is proposed before the form is
   chosen.
