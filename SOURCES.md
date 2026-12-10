# Sources of copied and adapted files

Every file in this repository that was copied or adapted from an earlier harness is listed
here with the file it came from. The licence notices are in `NOTICE`.

**Source:** `Mathugo/seq2cause`, branch `trace-bench-harness`, commit
`9d1f66767bc634b14df2e94002ad78afe1cc5af0` (tag `paper-submission-2026-11-14`). Source paths
below are relative to that repository's root. Both source folders, `benchmarks/trace-bench`
and `benchmarks/trace-bench-rca`, are MIT-licensed.

The last column says whether the source file was itself adapted from
`alex-chadyuk/trace-cmi-bench` at commit `f54776a` (MIT). A file for which it says *yes*
carries both header lines.

| File | Source file | From trace-cmi-bench |
|---|---|---|
| `adapters/floor/program.py` | `benchmarks/trace-bench/src/seq2causebench/floors.py` | yes |
| `scoring/rootcause/per_trace.py` | `benchmarks/trace-bench-rca/src/tracebenchrca/scoretrace.py` | no |
| `scoring/rootcause/run_averaged.py` | `benchmarks/trace-bench-rca/src/tracebenchrca/scorecausalrca.py` | no |
| `scoring/rootcause/service_graph.py` | `benchmarks/trace-bench-rca/src/tracebenchrca/graphaxis.py` | no |
| `src/tbharness/hygiene.py` | `benchmarks/trace-bench/tests/test_repo_hygiene.py` | yes |
| `src/tbharness/select.py` | `benchmarks/trace-bench/src/seq2causebench/select.py` | yes |
| `src/tbharness/transfer/objectstore.py` | `benchmarks/trace-bench/src/seq2causebench/artifacts.py` | yes |
| `tests/test_hygiene.py` | `benchmarks/trace-bench/tests/test_repo_hygiene.py` | yes |
| `tests/test_no_defaults.py` | `benchmarks/trace-bench/tests/test_no_defaults.py` | yes |
| `tests/test_notices.py` | `benchmarks/trace-bench/tests/test_notice_present.py` | no |

`adapters/floor/program.py` also carries portions of four more files of the same folder:
`floorprior.py`, `data.py`, `corpus.py` and `prediction.py`. The last three were themselves
adapted from trace-cmi-bench.

`src/tbharness/select.py` also carries the tie-break order of the same folder's `freeze.py`
(`select_cells`), which was itself adapted from trace-cmi-bench.

`tests/test_notices.py` fails if a file that opens with an "Adapted from" header is missing
from this table, or if a row here names a file that does not carry the header.
