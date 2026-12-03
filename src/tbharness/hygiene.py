# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench (MIT) -- see NOTICE
# Adapted from alex-chadyuk/trace-cmi-bench@f54776a (MIT) -- see NOTICE
"""The public-repository rules, as checks.

Three rules of the PRD are kept by test and not by care:

- no private identifier in any tracked file (Non-Negotiable 4, scenario 13);
- no patch file against an algorithm (Non-Negotiable 2, scenario 16);
- no generated data, binary artifact or infrastructure definition in version
  control (Non-Negotiables 11 and 16, scenario 19).

The checks live in the package, not in a test file, because the test suite is
not their only caller: anything that writes into the record has to refuse the
same values.

Scope of `check_tree`: every file git tracks, plus every file it would not
ignore. A file that a `.gitignore` rule covers is out of scope unless it has
been added anyway.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

# What must never appear in a tracked text file, and what to call it.
PRIVATE_IDENTIFIERS = (
    (re.compile(r"s3://[a-z0-9]"), "object-store location"),
    (re.compile(r"arn:aws"), "cloud resource identifier"),
    # a run of exactly twelve digits that is not part of a decimal or a hex hash
    (re.compile(r"(?<![0-9a-fA-F.])\d{12}(?![0-9a-fA-F.])"), "12-digit account identifier"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "access key identifier"),
    (re.compile(r"\baidev\b|--profile [a-z]"), "cloud profile name"),
    (re.compile(r"(?i:lotusflare)|\.mgmt\.|qlab0\d|dc9\d-\d"), "real host or organisation name"),
    (re.compile(r"\blf-[a-z]+\b"), "real service name prefix"),
    (re.compile(r"/Users/[^/\s\"'`]+/|/home/[^/\s\"'`]+/"), "absolute local path"),
)

PATCH_SUFFIXES = (".patch", ".diff", ".rej")
PATCH_CONTENT = (
    re.compile(r"^diff --git a/", re.M),
    re.compile(r"^--- \S.*\n\+\+\+ \S.*\n@@ -\d", re.M),
    re.compile(r"^From [0-9a-f]{40} Mon Sep 17 00:00:00 2001$", re.M),
)

GENERATED_SUFFIXES = (
    ".parquet",
    ".arrow",
    ".npz",
    ".npy",
    ".gz",
    ".zst",
    ".pt",
    ".pth",
    ".ckpt",
    ".safetensors",
    ".bin",
    ".pkl",
    ".pickle",
    ".h5",
    ".jsonl",
)
GENERATED_FOLDERS = ("corpora", "out", "checkpoints")
INFRASTRUCTURE_SUFFIXES = (".tf", ".tfvars", ".tfstate")
MAX_TRACKED_BYTES = 1_000_000

# Patterns `.gitignore` must list, so that generated data is not picked up by accident.
REQUIRED_IGNORES = (
    "corpora/",
    "out/",
    "checkpoints/",
    "*.parquet",
    "*.npz",
    "*.npy",
    "*.safetensors",
    "*.pt",
    "*.gz",
    "*.tfvars",
)

_SNIFF_BYTES = 8192


def files_in_scope(root):
    """Every file under `root` that git tracks or would not ignore, as sorted relative paths."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        check=True,
        capture_output=True,
    ).stdout
    names = {name for name in listed.decode("utf-8").split("\0") if name}
    return sorted(Path(name) for name in names if (Path(root) / name).is_file())


def identifier_offences(text):
    """`(line number, what, matched text)` for every private identifier in `text`."""
    found = []
    for pattern, what in PRIVATE_IDENTIFIERS:
        for match in pattern.finditer(text):
            found.append((text.count("\n", 0, match.start()) + 1, what, match.group(0)))
    return sorted(found)


def is_patch(relative_path, text):
    """True for a patch file: by its suffix, or, when `text` is given, by its content."""
    if Path(relative_path).suffix in PATCH_SUFFIXES:
        return True
    return text is not None and any(pattern.search(text) for pattern in PATCH_CONTENT)


def generated_reason(relative_path, size):
    """Why this file may not be tracked, or None if it may."""
    path = Path(relative_path)
    if path.suffix in GENERATED_SUFFIXES:
        return f"generated data or a binary artifact ({path.suffix})"
    folders = set(path.parts[:-1]) & set(GENERATED_FOLDERS)
    if folders:
        return f"inside a generated-data folder ({sorted(folders)[0]}/)"
    if path.suffix in INFRASTRUCTURE_SUFFIXES:
        return f"an infrastructure definition ({path.suffix})"
    if size > MAX_TRACKED_BYTES:
        return f"larger than {MAX_TRACKED_BYTES} bytes ({size})"
    return None


def _is_this_table(data):
    """The one file excused from the identifier scan is a byte-identical copy of this module,
    which has to spell the patterns out."""
    return data == Path(__file__).read_bytes()


def check_tree(root):
    """Every offence under `root`, one line each, each line starting with the file's path."""
    offences = []
    for relative in files_in_scope(root):
        data = (Path(root) / relative).read_bytes()
        reason = generated_reason(relative, len(data))
        if reason:
            offences.append(f"{relative}: {reason}")
        text = None if b"\0" in data[:_SNIFF_BYTES] else data.decode("utf-8", errors="replace")
        if is_patch(relative, text):
            offences.append(f"{relative}: a patch file")
        if text is None or _is_this_table(data):
            continue
        for line, what, matched in identifier_offences(text):
            offences.append(f"{relative}:{line}: {what} ({matched!r})")
    return offences


def missing_ignores(gitignore_text):
    """The required ignore patterns that `.gitignore` does not list."""
    listed = set(gitignore_text.split())
    return [pattern for pattern in REQUIRED_IGNORES if pattern not in listed]
