"""The import of the earlier harness's landed results.

The lab's earlier harness lives in another repository and recorded its results as run
records: for every command it ran, its arguments, its results and facts about the run. The
import turns the results of one tagged commit of that repository into entries of this
record, at adapter version 0 and in entry format 0 (PRD, Goal 3; plan D7).

It reads tracked files of the tag and nothing else of that repository. `source` names the
tag and exports its trees to a folder; `index` lists every run record in the export, by
command and argument; `classify` reads the table that says what each argument of the earlier
harness is to this one, and refuses, naming it, an argument the table does not classify.

The table, `imports/<import>/classification.toml`, decides what version 0 calls a setting.
With the canonical form of conditions and the schema of format 0, it fixes the address of
every imported entry for good, which is why the import fails closed on anything unclassified
and why the whole import is dry-run before any entry is proposed.

What turns the classified records into entries, and the parity checks on them, are not built
yet.
"""
