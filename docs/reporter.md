# The reporter

The reporter shows what the record holds: comparison tables, paired comparisons, the roster
and, later, the outputs of a study. It reads the record and writes nothing into it, and it
needs no network, no object store and no scoring environment.

Its bottom layer is built: **the rows of a comparison table, and what a cell may show**
(`src/tbharness/report/rows.py`). Nothing is rendered yet. What is left, and what the
owner has to rule on before it is built, is at the end.

## A table, a block, a row

A comparison table is of one scenario, benchmark version and rung. It has one block per
variant and grain. In a block there is one row for every roster entry that has
benchmarking conditions for that block, at those conditions.

So rows are read from the declarations of benchmarking conditions under
`record/_declared/` ([the record](record.md)), never from what happens to have landed:

- **An entry with no declared conditions for a block has no row there,** whatever has
  landed. A study family's results and an exploratory cell declare none
  ([the import](import.md)).
- **An entry with declared conditions has its row,** with nothing landed too.
- **A row is read at the current declaration.** Where a benchmarking plan declared that it
  replaces a block's conditions, the row is at the new ones; the earlier results stay in
  the record and are in no row.
- **A table is there where a declaration is.** `rows.tables` lists the scenarios, versions
  and rungs under which anything is declared.

A row's results are the current `test` entries at its conditions, one a seed. A seed whose
current entry records a point that was not run has no value and counts as no seed; the row
keeps its reason, for the table to show.

A row hands its entries on as the readers gave them. A field that an entry's format did
not carry is still *not recorded* when a table comes to print it, and nothing on the way
supplies a value.

## A cell

A cell is one row under one axis of one scored object: `directed.f1` of `type-level`, say.
What it may show is decided in one place, for every table:

| The row's results | The cell |
|---|---|
| seeds of more than one algorithm version | no mean, and why: `its seeds came from algorithm versions 0 and 1, so no mean is shown` |
| fewer than five seeds, of one version | no number, and how many: `4 of the 5 seeds a published number needs` |
| five seeds or more, of one version | the five-seed summary: mean, sample standard deviation and the 10th, 50th and 90th percentiles |

The version is asked first, so a cell of two versions shows no number however many seeds
it has. The values are summarised in the order of their seeds, since the mean of a float
array can differ in its last digit with the order of its values. The summary is
`summary.five_seed_summary`, the one `tbh bench check-summary` holds to the benchmark's
own headline function bit for bit.

A cell is of one scored object. Asked for an object that no result of the row holds, the
reporter refuses, naming what the row does hold: a per-sequence number and a type-level
number are results of two scenarios and share no column, row or aggregate.

## What this repository's record gives

Read with `rows.tables` and `rows.rows` on the record as imported:

| Scenario | Tables | Rows |
|---|---|---|
| `structure-population` | 5 (rungs xs to xl) | 222 |
| `rootcause-case` | 5 | 81 |
| `rootcause-trace` | 5 | 49 |
| `structure-sequence` | 5 | 30 |
| `rootcause-servicegraph` | none | none |

382 rows in 20 tables, one for each declaration. Every row has five seeds of version 0,
none recorded as not run. `rootcause-servicegraph` has no table: its six cells have four
seeds each, are exploratory, and declare no benchmarking conditions.

## Choices the build made

For the owner to accept or send back:

1. The version rule is asked before the seed count.
2. A seed recorded as not run is no seed of a cell.
3. A cell with more than five seeds is summarised over all of them.
4. A table exists where a declaration exists, and only there.
5. Declared conditions whose grain is not their block's are refused, naming the block.

## Not built yet

- **The tables themselves:** their columns, the reference block, the notes (planned
  budgets that differ, information classes not ranked against each other, conditions
  declared after results had landed), and the two forms, one for reading and one a tool
  can load.
- **Paired comparisons** between two rows across seeds.
- **The roster** as an output, with where each algorithm has landed.
- **The exploratory views,** which show a mean and range with the seed count.
- **The regeneration test:** every committed table made again from the repository alone.
- **The commands** that write any of these.
- The outputs of a study come with the milestone that builds study plans.

## For the owner to rule on before the rest is built

1. **Whether generated tables are committed while the paper is in review.** The
   regeneration test compares with committed tables. A table made from the record states
   nothing the entries do not already state in this repository, but it states it side by
   side.
2. **The columns of each scenario.** For `structure-population` the PRD names five axes
   (structural distance, F1, discrimination, orientation accuracy, the intervention
   distance) and not which field of the scorer's output each is: the scorer reports a
   directed, a skeleton and a bidirected graph and a mixed distance. For the other four
   scenarios the columns are "the axes its scoring call reports", and a list has to be
   written for each.
3. **The information class, form and licence of an imported roster entry.** Each row
   shows its class and the roster lists all three, and they are a declaration of an
   adapter. Only the two floors have an adapter; the other roster entries of the record
   are version 0 alone and state none of the three anywhere in this repository. A tracked
   table of the import, ruled row by row, would hold them.
4. **The significance test of a paired comparison.** The PRD asks for one and names none.
   With five seeds the smallest two-sided p-value an exact paired test can give is 1/16.
5. **How a table knows that conditions were declared after results had landed.** A
   declaration states what declared it and no time. One reading: a row carries the note
   where a result at its conditions names another plan than the one that declared them.
6. **The spread a cell shows in the form for reading:** the sample standard deviation, the
   percentiles, or both. The form a tool loads can hold all of the summary.
7. **The two forms:** proposed as Markdown for reading and canonical JSON for a tool.
8. **That `rootcause-servicegraph` has no comparison table** until its cells have five
   seeds and a plan declares conditions, and is shown in an exploratory view only.
