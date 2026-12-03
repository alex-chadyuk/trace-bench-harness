"""Moving files by content hash: the transfer store and the staging check.

Large files (prediction files, trained models, case folders) are not in the repository. They
are kept in a store under their content hash, and the record names them by that hash. Before
an entry is proposed, its prediction files are staged in such a store and checked against the
hashes the entry names, so the record never names a file that is not held (PRD, Behavior
step 8; acceptance scenario 36).
"""
