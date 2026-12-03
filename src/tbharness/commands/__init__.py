"""The sub-commands of `tbh`, one module each.

A module here exposes `register(commands)`, which adds its sub-command (or its group of
sub-commands) to the registry it is given. `tbharness.cli.build_parser` finds the modules by
scanning this package, so adding a sub-command adds a file and edits none.
"""
