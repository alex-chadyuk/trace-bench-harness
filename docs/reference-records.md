# Reference records: the written form

**Proposed on 2026-12-17, approved by the owner on 2026-12-18 as proposed (*What the owner
approved*, below), and built that day** for the import: the form and its reader, the
tracked table of reference rows, the writer, the check `reference rows` of the dry run, and
the comparison of the earlier root-cause tables' rows that are no run of an arm. The owner
ruled on what the build had added on 2026-12-22, with one change to the form (`computed`
holds `max_len` too). Since 2026-12-22 the rows are also computed again from truth where it
is held (*Computed again from truth*). The owner accepted on
2026-12-06 how the root-cause baselines are represented ([root
cause](import-root-cause.md), *How they are represented*): a number the scorer computes
with no prediction is a *reference row*, recorded once per corpus and not once per arm, in
a record of its own, `record/_reference/<scenario>/...`, with "a small written form of its
own, fixed like the entry formats before anything lands". This page gives that form and
what the import checks before it writes one.

## What there is to record

Measured on 2026-12-17 over the entries the dry run writes from the tag, after the owner's
ruling of that day on the readings (no row of the reading `upstream-only` is carried, so
none is recorded), and again on 2026-12-18 with the writer: the counts below are the
writer's.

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
   Between two copies of one corpus at two context lengths the fields that differ are, at
   whatever depth of the row: `c`; the count of root causes that fall inside the context
   (`n_rc_unreachable_context`, of the row and of each case); each case's count of traces
   too short for the window (`n_skipped`); and for `control/trace-random` also its
   position-level numbers (`p@1` and `p@3`, wherever the row holds them: its metrics, its
   expectation, its intervals and its breakdowns). No other field differs. These are the
   fields the earlier report dropped before it compared two arms' copies of a row. (The
   page of 2026-12-17 said that the per-case detail differs as a whole; measured with the
   writer, it differs in those fields only.)
2. **Two copies of one corpus at one context length are the same bytes:** 0 of the 255
   corpus rows have two contents at one `c`.
3. **A broadcast row says whose it is.** Each names the SHA-256 of the ranking it was
   computed from, and in 1,110 of 1,110 that is the tracked ranking of the roster entry's
   own case-level entry on that corpus.

## The form

One reference record per corpus, benchmark version and scenario:

    record/_reference/<scenario>/<benchmark>/<rung>/<variant>/seed=<k>/r0-<hash>.json

The file's name carries its format (`r0`: an imported reference record) and the first
eight characters of its content hash, as an entry's does. A record is append-only: a later
one for the same corpus names the one it supersedes. The schema is
`src/tbharness/record/reference-0.json`, the reader `record/reference.py`; like an entry
format's, the schema may change until the first record lands, and a test fails if it
changes after. It is frozen: the import's 65 records landed on 2026-12-24, and the owner
confirmed the schema as it stood.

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
    computed        what the scorer was asked: { mode }, and for a per-trace row also
                    { select, cap, max_len, bootstrap: { b, seed, level } }, as the row
                    states: the whole selection it was computed on but for the context
                    length, which is the key of by_context
    by_context      { "<c>": the scorer's output for the row at that context length }
                    for a per-trace row; one key, "none", for a row with no window
    copies          the landed score files it was read from: [{ path, sha256, context }],
                    in order of path; context is a key of by_context
broadcast           a list, empty but per trace: one item for each published arm's row:
    entry           the roster entry whose ranking it is
    ranking         the hash of that ranking (sha256:<64 hex>), which the row names and
                    the entry's case-level prediction states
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

The reader refuses, naming the fault: a field that is missing or is not one of the
format's; a record with no row; rows that are not in order of name, each once; a row held
at no context length, or at `none` beside a context length; a context that is neither a
whole number nor `none`, or whose row does not state that `c`; copies that are not in order
of path, each once; a copy at a context the row is not held at, and a context with no
copy. It knows no scenario and no row by name: that is the table's.

## What the import checks before it writes one

A tracked table beside the targets table, `imports/<import>/reference-rows.toml`, names
the reference rows of each scenario: the name here, the name or block it landed as,
whether that is a row or a block, the scorer's mode, the reading, and the fields that
follow the window. It names the broadcast rows by their prefix and by the field that holds
the ranking's hash. The check `reference rows` of the dry run counts:

- a row of a carried per-trace score that is none of: a reading of the file's arm, a
  broadcast row, or a reference row the table names (a row the import took out by name is
  in no carried score). This is the *closure of rows*: every row of every carried
  per-trace score is an entry's number, a recorded reference row, a recorded broadcast
  row, or named as taken out;
- a reference row the table names that a score file of its scenario does not hold. A
  per-trace file that holds no row but its arm's own was scored for the arm alone (the
  earliest-error control's), and is not asked for them;
- a row that is not of the mode the table gives it, or is not named after the reading the
  table gives it;
- two copies of one corpus at one context length that differ at all;
- two copies of one corpus at two context lengths that differ in a field the table does
  not list as following the window;
- a broadcast row whose ranking is not the case-level prediction of the roster entry it
  names, on that corpus;
- a record that the reader refuses, or that a second writing does not reproduce byte for
  byte.

The dry run writes the records under its output folder, at the paths above.

**On the tag, 2026-12-18:** 65 records. 25 of `rootcause-case`, each one row from every
case-level score file of its corpus (555 copies); 25 of `rootcause-trace`, each three rows
(375 copies) and ten broadcast rows at rungs xs, s and m, three at l and xl (180 rows,
1,110 copies); 15 of `rootcause-servicegraph` (30 copies: 24 of the entries' files and the 6
validation scorings'). Of the 75 per-trace rows, 48 are held at one context length, 18 at
two and 9 at three. 2,070 copies were examined, and the check counts nothing. All 1,110
broadcast copies name the case-level prediction of their roster entry.

## The earlier tables, made again from the records

The earlier root-cause tables hold rows that are no run of an arm: the reference rows and
the broadcast rows of the four per-trace tables, and the deployment topology's row beside
each service graph's ([root cause](import-root-cause.md), *The check of the earlier
root-cause tables*). They are now made again from the reference records.

The earlier report read every such row of a per-trace table from the score files of one
arm: the first arm its arguments name whose file carries them. So a table's row is pooled
from each corpus's record at the context length of that arm's file there, which the record
states for each copy. A row of the reading that is not migrated is in no record; it is
made again from what the import took out of that same arm's carried score, and reported
with the others of its reading. A per-trace row's whole-number counts are compared too,
as the sums over its seeds' rows: the pooled numbers of most of these rows do not depend
on the window, and their counts do. The topology row is the mean of each corpus's row
over its cases, by a call of the scoring program (`pool_topology`), since the earlier
report took it under the scoring environment's interpreter.

**On the tag, 2026-12-18,** with the scoring program's calls: nothing differs, of 1,674
things compared. 122 per-trace rows and all 14 topology rows are made again from the
records; 22 more per-trace rows are of the reading that is not migrated (the two rows the
scorer computed under it, at each of the 11 rungs the four tables hold between them);
together the 144 rows that waited. Their
204 pooled files are all accounted for by content: 174 more are given back than before,
and 30 more are of that reading. Every pooled file of a per-trace folder is now accounted for, as every one of a
case-level folder was.

That the rule matters was shown by breaking it: read from the last arm a table names
instead of the first, 49 things differ. A corpus has more than one context length only at
rungs xs and s, so only there can the choice of arm show.

## Computed again from truth

A recorded row is a landed copy until something has computed it again. Since 2026-12-22
the dry run asks the scoring program for every row of a per-trace record and of a
service-graph record, where the corpus's truth is held, and requires it back as recorded,
byte for byte in canonical form.

- **A per-trace row is computed for a selection:** the traces an arm read at its context
  length. So each context length a record holds rows at takes one call
  (`reference_rows_trace`), given a per-trace ranking that the import holds for one of
  the score files the rows were read from at that length. The call reads the ranking's
  selection (`c`, `max_len`, `select`, `cap`, and per case the traces read and skipped)
  and nothing else of it. It asks the benchmark's per-trace scorer for each row in the
  mode the tracked table gives it, with the scorer's flag for the reading set for
  `upstream-closure` and for no other row, as the earlier harness asked.
- **A broadcast row** is computed in the same call, from the case-level ranking it names,
  which is its roster entry's prediction on that corpus. The earlier harness wrote the
  ranking's hash into the row after the scorer had returned it (read in its source at the
  tag), so a broadcast row is compared without that one field.
- **The deployment topology's row of a service graph** is computed from truth alone
  (`score_topology`): the benchmark's own reading of the topology, scored as a graph over
  services.
- **The `random` block of a case-level record** needs no call of its own: every
  case-level ranking, scored again, gives it back with its own numbers, and `re-scoring`
  compares it.

Two checks of the dry run count the outcome, as `re-scoring` and `re-runs` do for
prediction files. `reference re-scoring` counts the rows that do not come back as
recorded, of the rows computed, at any rung. `reference rows not computed again` counts
the rows of a per-trace or a service-graph record **at rung xs** that nothing computed on
this host: its truth is not held, no per-trace ranking is held to take the selection
from, or the case-level ranking of a broadcast row is not held.

**Computing the rows of rung xs again is the test** (owner's ruling, 2026-12-23). The rows
of rungs s, m, l and xl are trusted by extrapolation: one that a host cannot compute is
reported, by rung, and is not counted against the dry run's pass. A row of rung xs that is
not computed still keeps the dry run from passing, and so does a computed row that
differs, at any rung. As built on 2026-12-22 the second check counted the rows of every
rung, so that the dry run passed only on a host with the truth of every rung; the ruling
changed that. The rung is named once, in `referencerows.RECOMPUTED`.

**On the tag, 2026-12-22, on the laptop** (per-trace truth for rung xs; the service view
for rungs xs, s and m): `reference re-scoring` 0 of 184, which is all 169 per-trace rows
and broadcast rows of rung xs (13 calls: its five corpora are held at two or three
context lengths each) and the 15 topology rows. `reference rows not computed again` 242
of 426: the per-trace rows of rungs s (117), m (65), l (30) and xl (30), for want of
their truth.

**On the tag, 2026-12-23, on the laptop, under the ruling on the rungs** (the same
folders): `reference re-scoring` 0 of 184, unchanged. `reference rows not computed again`
0 of 174: the rows of rung xs, 169 per trace and 5 of the service graph, every one
computed. The other 242 are reported by rung, s 117, m 65, l 30 and xl 30, and are no
part of the count.

That the zero means something was shown by breaking each rule it rests on, on rung xs:
with the scorer's flag not set for `upstream-closure`, 26 rows differ; with the selection
of a ranking at another context length of the same corpus, 169; with the ranking's hash
left in a broadcast row, 130; with two broadcast rows given each other's ranking, 22.

## What is not built

- **A reference record of this harness's own runs** (version 1), which a truth-side step
  writes.
- **The comparison tables' reference block,** which reads the records (the reporter).

## What the owner approved

On 2026-12-18, each as proposed here on 2026-12-17.

1. **The grain of a record: one per corpus and scenario,** holding every reference row of
   the scored object and, per trace, the broadcast rows.
2. **A row is held whole at each context length,** as the scorer wrote it, under
   `by_context`. The list of fields that follow the window stays in the tracked table the
   check reads, and is no part of the format.
3. **The broadcast rows live in the per-trace reference record,** under the roster entry
   each belongs to. The `broadcast` block is as written above: `entry`, `ranking`, and
   `landed_as`, `by_context` and `copies` as for a row.
4. **The `floor/topology` row of a validation scoring** (seed 0 of each rung and series)
   is recorded too, from a score file that is no entry. Each of the three seed-0 corpora
   therefore has a service-graph reference record, whose copies name the validation
   scorings the import lists as not imported.
5. **The name of a per-trace reference row drops the reading,** which is stated as a field
   by its name here (`control/trace-callees` at `upstream-closure`). The landed name stays
   in `landed_as`.
6. **A reference record is superseded, never edited,** as an entry is. A later record for
   the same corpus names the one it replaces by content hash in `supersedes`.

On 2026-12-22, on what the build of 2026-12-18 had added to the approved text:

7. **The fields that follow the window are five names,** listed in the tracked table
   (`reference-rows.toml`): `c`, `n_rc_unreachable_context`, `n_skipped`, and for
   `control/trace-random` also `p@1` and `p@3`. They stand in place of the proposal's
   whole per-case block. Approved as built.
8. **`computed` states the whole selection a per-trace row was computed on, apart from
   `c`.** Approved with one change: beside `mode`, `select`, `cap` and the bootstrap's
   `b`, `seed` and `level`, it also holds `max_len`. The context length is not repeated
   there: it is the key of `by_context`. Built on 2026-12-22 (the schema, the writer, the
   tests); the format changed, which it may until the first record lands.
9. **`broadcast` is a list in every reference record,** empty in a record that is not per
   trace, so that the format has one field list. Approved as built.
10. **Two refusals of the reader beyond the approved text,** accepted as built: a key of
    `by_context` that is neither a whole number in its plain written form nor `none`, and
    a row whose `c` is not the context length it is held under.

The owner also extended an earlier ruling of the import to two rows of the reading that is
not migrated ([the import](import.md), *Choices approved as built*, 24).

On 2026-12-23, on the list of the pull request that computed the recorded rows again from
truth:

11. **Two checks in place of the one line** the dry run named as not run yet: accepted,
    with a change to what the second one counts. Computing the reference rows of rung xs
    again is test enough, and the rows of the other rungs are trusted by extrapolation. A
    row of rung s, m, l or xl that a host cannot compute is reported and not counted. A
    row of rung xs that is not computed, and any computed row that differs at any rung,
    still keeps the dry run from passing. Built that day (*Computed again from truth*).
12. **The names are accepted as written:** the two scoring calls `reference_rows_trace`
    and `score_topology`, and the two checks `reference re-scoring` and `reference rows
    not computed again`.
13. **Which ranking gives the selection** is accepted as written: the first, in order of
    path, of the score files a record's rows were read from at that context length for
    which the import holds a ranking. Two arms at one context length have one selection,
    which the scorer checks against its own rule, and their copies of a row are byte-equal,
    which the check `reference rows` requires.

**The word for a reference record in the PRD and the plan.** This page said on
2026-12-17 that the PRD's *built-in* form still named a reference row as an adapter and
that its comparison tables had no reference block. That was out of date: the PRD has said
since 2026-12-07 that a reference row has no adapter and is no roster entry, and that
every root-cause table has a reference block. What neither it nor the plan named was the
record: where a reference row is written, in what form, and that a table reads it from
there. The owner approved the wording proposed for that on 2026-12-22, as proposed: one
sentence added to Non-Negotiable 2, two sentences of Output 2 replaced, and one line added
to the record layout of the plan.
