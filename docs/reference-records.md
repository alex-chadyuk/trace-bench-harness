# Reference records: the proposed written form

**Proposed on 2026-12-17, for the owner. Nothing of it is built.** The owner accepted on
2026-12-06 how the root-cause baselines are represented ([root
cause](import-root-cause.md), *How they are represented*): a number the scorer computes
with no prediction is a *reference row*, recorded once per corpus and not once per arm, in
a record of its own, `record/_reference/<scenario>/...`, with "a small written form of its
own, fixed like the entry formats before anything lands". This page proposes that form,
what the import checks before it writes one, and what is left for the owner to choose.

## What there is to record

Measured on 2026-12-17 over the entries the dry run writes from the tag, after the owner's
ruling of that day on the readings (no row of the reading `upstream-only` is carried, so
none is recorded).

| Scenario | Reference rows | Where the landed copies are | Copies | Corpora |
|---|---|---|---|---|
| `rootcause-case` | `control/random` | the `random` block of every case-level score file | 555 carried | 25, one content each |
| `rootcause-trace` | `control/trace-random`; `control/trace-callees` and `floor/trace-topology`, each at the reading `upstream-closure` | rows of the per-trace score files of the seven sample-graph arms | 375: three rows in 125 files | 25 |
| `rootcause-trace` | the broadcast rows: a published arm's case ranking applied to every failed trace | rows of the same 125 files | 1,110 copies of 180 rows | 25 |
| `rootcause-servicegraph` | `floor/topology` | the `floor_topology` block of every service-graph score file | 24 carried, and the 6 validation scorings' | 15: 12 with an entry |

Three facts shape the form.

1. **A per-trace row follows the window of the arm it was computed beside.** A sample-graph
   arm reads a trace through a window that starts after `c` context positions, and the
   scorer writes that window into every row it computes in the arm's file. On 16 of the 25
   corpora every arm has one `c` and a row has one content; on 6 it has two and on 3 three.
   Between two copies of one corpus the fields that differ are `c`, the per-case detail
   (`cases`) and one count (`counts.n_rc_unreachable_context`) for every row, and for
   `control/trace-random` also its position-level expectation and what is computed from it
   (`p@1` and `p@3` under `metrics` and `random`, with the bootstrap and the breakdowns that
   hold them).
2. **Two copies of one corpus at one context length are the same bytes:** 0 of the 255
   corpus rows have two contents at one `c`.
3. **A broadcast row says whose it is.** Each names the SHA-256 of the ranking it was
   computed from, and in 1,110 of 1,110 that is the tracked ranking of the roster entry's
   own case-level entry on that corpus.

## The form

One reference record per corpus, benchmark version and scenario:

    record/_reference/<scenario>/<benchmark>/<rung>/<variant>/seed=<k>/r0-<hash>.json

The file's name carries its format (`r0`: an imported reference record) and the first
characters of its content hash, as an entry's does. A record is append-only: a later one
for the same corpus names the one it supersedes.

```
format              0
scenario            rootcause-case | rootcause-trace | rootcause-servicegraph
benchmark           the benchmark version
corpus              { rung, variant, seed }
scored_object       case-level | per-trace | graph
imported_from       { repository, commit }
rows                one item for each reference row of the scored object:
    name            the reference row, by its name here (control/trace-callees)
    reading         the reading it was computed under, by its name here, or null
    landed_as       its name in the landed score files (control/trace-callees/hop0),
                    or the block that holds it (random, floor_topology)
    computed        what the scorer was asked: its mode, and for a per-trace row the
                    selection and the bootstrap the row states
    by_context      { "<c>": the scorer's output for the row at that context length }
                    for a per-trace row; one key, "none", for a row with no window
    copies          the landed score files it was read from: [{ path, sha256, context }]
broadcast           per trace only: one item for each published arm's row:
    entry           the roster entry whose ranking it is
    ranking         the hash of that ranking, which the row names and the entry's
                    case-level prediction states
    landed_as, by_context, copies       as for a row
supersedes          null, or the content hash of the record this one replaces
```

A row is held whole at each context length, as the scorer wrote it. Nothing landed is
dropped and nothing is chosen: which context length a table shows beside an arm is the
arm's own, which its entry states. The fields that do not follow the window are not stored
twice in another shape; the import checks that they agree (below).

The record states no conditions, no freeze and no prediction: a reference row is a property
of a corpus under a scorer. It states no adapter version either. What ties it to the
entries is the list of copies, by path and hash, each of which is the score file of an
entry or a file the import lists as not imported (a validation scoring).

## What the import checks before it writes one

A tracked table beside the targets table, `imports/<import>/reference-rows.toml`, names
the reference rows of each scenario: the name here, the name or block it landed as, the
scorer's mode, the reading, and the fields that follow the window. A new check of the dry
run, `reference rows`, then counts:

- a row of a per-trace score file that is none of: a reading of the file's arm, a row the
  import took out by name, a broadcast row, or a reference row the table names;
- a reference row the table names that a score file of its scenario does not hold;
- two copies of one corpus that differ in a field the table does not list as following
  the window;
- two copies of one corpus at one context length that differ at all;
- a broadcast row whose ranking is not the case-level prediction of the roster entry it
  names, on that corpus;
- a reference record that the record's own reader refuses, or that a second writing does
  not reproduce byte for byte.

With the records written, three things that wait today are checked, and the dry run's
`not run yet` line goes:

- **table parity of the rows that are no run of an arm:** the 144 rows of the four
  per-trace tables and their 204 pooled files, pooled again from the reference records'
  rows at the context length each table's arm states, and the deployment topology's row
  beside each of the 14 service-graph rows;
- **re-scoring of a reference row,** where truth is held: the scorer asked again with no
  prediction gives the recorded output (a scoring call to add to the root-cause scoring
  program, with the per-trace calls of the reference rows);
- **`closure` of rows:** every row of every carried per-trace score file is an entry's
  number, a recorded reference row, a recorded broadcast row, or named as taken out.

## For the owner

1. **The grain of a record: one per corpus and scenario** (proposed), holding every
   reference row of the scored object and, per trace, the broadcast rows. The alternative
   is one record per reference row, which makes 5 small files a corpus where this makes 3
   and splits the broadcast rows from the rows they are read beside.
2. **A row is held whole at each context length** (proposed). The alternative stores the
   window-free part once and the window fields by context length; it is smaller, and it
   needs the list of window fields to be part of the format rather than of a check.
3. **The broadcast rows live in the per-trace reference record,** under the roster entry
   each belongs to (accepted on 2026-12-06; the form above is the proposal).
4. **The `floor/topology` row of a validation scoring** (seed 0 of each rung and series)
   is recorded too, from a score file that is no entry: the row is a property of the
   corpus, and a table of the graph axis does not read seed 0. The alternative leaves the
   three seed-0 corpora without a graph reference record.
5. **The name of a per-trace reference row drops the reading from its name** and states
   it as a field (`control/trace-callees` at `upstream-closure`), since one reading of
   each is left. The landed name stays in `landed_as`.
6. **A reference record is superseded, never edited,** as an entry is.
7. **The PRD has no word for a reference record:** Non-Negotiable 2's *built-in* form
   names "a floor, a reference row or a control" as an ordinary adapter, the plan's record
   layout (D2) has no `_reference` folder, and Output 2's comparison tables have no
   reference block. Listed on 2026-12-06; still the owner's.
