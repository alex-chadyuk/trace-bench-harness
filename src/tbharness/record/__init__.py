"""The results record: entry formats, their readers, and the append-only store.

A landed entry is never edited or deleted. A re-run lands as a new entry that names the entry
it supersedes; which entry is current is worked out from those links. Every entry states the
format it is written in, and an earlier format is converted as it is read: its file stays as
written, and a field it did not carry reads back as *not recorded* (PRD Non-Negotiable 13).
"""
