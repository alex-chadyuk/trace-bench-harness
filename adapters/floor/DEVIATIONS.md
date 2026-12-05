# The floors: what differs from the earlier harness

`program.py` is adapted from the earlier harness's `floors.py`, with portions of
`floorprior.py`, `data.py`, `corpus.py` and `prediction.py` (source commit in `SOURCES.md`).
The two floors compute what they computed there. What differs:

1. **No cut.** The earlier program took the frozen threshold of each cell (`--cells KEY=TAU`,
   `--freeze`) and wrote a cut prediction file beside the full ranking. This one is given no
   cut. It writes every scored pair to `scores.json`, and the harness applies the cut in the
   score step.

2. **The topology floor reads no truth file.** The earlier one took its tokens from the
   benchmark's alphabet record (`graphs/alphabet.json`), which a method process may not read.
   This one takes the operations from the vocabulary of the view it is given
   (`views/<ordering>-<grain>/model-vocab.json`, which a method may read) and pairs each with
   all five outcome classes. A pair the scorer does not score is the scorer's to drop and
   count, as before.

3. **The benchmark is not imported.** The five outcome-class names and the rule that turns an
   endpoint path into a prior column are written out in the program. The outcome names are
   checked against the view's vocabulary on every run.

4. **One entry per run, and no run mechanics.** The earlier program read both floors in one
   call and took staging, replica and record arguments. This one runs the entry it is named,
   and the harness writes the record.

5. **The output holds the edges only.** The earlier ranking file also carried a
   `structural_limitation` note and a `meta` block, which the scorer ignores.

**Checked.** On every corpus of the three smallest rungs held locally (xs, s, m; five seeds
each; both grains; test split), with the settings each earlier run recorded, `scores.json`
holds the same edges, in the same order, with the same scores to the last bit, as the earlier
harness's ranking file: 30 of 30 for each floor. On xs seed 0 the scores re-score, through
`tbh score`, to the landed ranking scores exactly, at both grains.

6. **The seed is told, not set.** The earlier floor read took `--seed` as an argument of its
   own and used it for the uniform sequence sample only. Here the harness tells the program
   its corpus's seed (`--seed`), as it tells it the grain and the split, and the uniform
   sample is seeded with that. Every landed run of the earlier harness used the head sample,
   which draws nothing, and recorded a seed equal to its corpus's.

**The settings list** is the earlier floor read's four settings under their names: `ordering`,
`num_sequences`, `sequence_sample`, `max_len`. It is version 0's list, as the import's
classification defines it (owner's rulings, 2026-12-04), so a version 1 run at the same values
sits at the imported result's coordinates. Nothing landed under version 1 before the list was
fixed.
