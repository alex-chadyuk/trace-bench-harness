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

**The settings list is provisional.** It is the earlier floor read's five arguments under
their names (`ordering`, `num_sequences`, `sequence_sample`, `max_len`, `seed`). `seed` is the
seed of the sequence sample and is read by the uniform sample only; it is not the corpus's
seed. The list is fixed when the import's classification of the earlier harness's arguments is
reviewed; nothing has landed under version 1.
