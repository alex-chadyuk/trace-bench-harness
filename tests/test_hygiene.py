# Adapted from Mathugo/seq2cause@9d1f66767bc634b1 benchmarks/trace-bench (MIT) -- see NOTICE
# Adapted from alex-chadyuk/trace-cmi-bench@f54776a (MIT) -- see NOTICE
"""Acceptance scenarios 13, 16 and 19: a tracked file that holds a private identifier, that is
a patch against an algorithm, or that is a corpus, a trained model or a score matrix fails the
tests, and the failure names the file.

Each rule is tested twice: on this repository, which must be clean, and on a scratch
repository with one offending file planted in it, where the report must name that file.
Offending strings are assembled at run time so that this file holds none of them.
"""

import subprocess
from pathlib import Path

import pytest

from tbharness import hygiene

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def scratch(tmp_path):
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    return tmp_path


def plant(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    return name


def test_this_repository_is_clean():
    assert hygiene.check_tree(ROOT) == []


def test_gitignore_lists_generated_data():
    assert hygiene.missing_ignores((ROOT / ".gitignore").read_text(encoding="utf-8")) == []


PRIVATE_SAMPLES = {
    "object-store location": "s3" + "://some-bucket/key",
    "cloud resource identifier": "arn" + ":aws:iam::role/x",
    "12-digit account identifier": "account " + "1234" + "5678" + "9012" + " here",
    "access key identifier": "AKIA" + "ABCDEFGHIJKLMNOP",
    "cloud profile name": "aws s3 ls --profile" + " dev",
    "real host or organisation name": "Lotus" + "Flare",
    "real service name prefix": "the lf" + "-gateway service",
    "absolute local path": "/Users/" + "someone/code/x.py",
}


@pytest.mark.parametrize("what", sorted(PRIVATE_SAMPLES))
def test_a_private_identifier_fails_naming_the_file(scratch, what):
    name = plant(scratch, "notes/readme.md", f"first line\n{PRIVATE_SAMPLES[what]}\n")
    offences = hygiene.check_tree(scratch)
    assert len(offences) == 1
    assert offences[0].startswith(f"{name}:2: {what}")


def test_a_home_folder_path_on_a_host_is_an_absolute_local_path(scratch):
    plant(scratch, "run.json", '{"argv": ["/home/' + 'someuser/work/x.py"]}')
    assert "absolute local path" in hygiene.check_tree(scratch)[0]


def test_hashes_decimals_and_times_are_not_account_identifiers():
    harmless = [
        "sha256:" + "0123456789" * 6 + "abcd",  # digits inside a hex hash
        "0." + "123456" + "789012",  # a decimal fraction
        "9d1f66767bc634b1",  # a commit prefix
        "20261202T153000Z",  # a time stamp with a separator
    ]
    for text in harmless:
        assert hygiene.identifier_offences(text) == [], text


def test_an_ignored_file_is_out_of_scope(scratch):
    plant(scratch, ".gitignore", "secret.txt\n")
    plant(scratch, "secret.txt", PRIVATE_SAMPLES["object-store location"])
    assert hygiene.check_tree(scratch) == []


def test_a_copy_of_the_pattern_table_is_excused_only_while_identical(scratch):
    table = Path(hygiene.__file__).read_text(encoding="utf-8")
    plant(scratch, "table.py", table)
    assert hygiene.check_tree(scratch) == []
    plant(scratch, "table.py", table + "# edited\n")
    assert hygiene.check_tree(scratch) != []


PATCH_SAMPLES = {
    "fix.patch": "anything\n",
    "change.diff": "anything\n",
    "by-git.txt": "diff --git" + " a/model.py b/model.py\nindex 1..2\n",
    "by-hunk.txt": "--- " + "model.py\n" + "+++ " + "model.py\n" + "@@ -1,2 +1,2 @@\n-a\n+b\n",
    "by-mail.txt": "From " + "a" * 40 + " Mon Sep 17 00:00:00 2001\nSubject: x\n",
}


@pytest.mark.parametrize("name", sorted(PATCH_SAMPLES))
def test_a_patch_file_fails_naming_the_file(scratch, name):
    plant(scratch, f"adapters/algo/{name}", PATCH_SAMPLES[name])
    offences = hygiene.check_tree(scratch)
    assert offences == [f"adapters/algo/{name}: a patch file"]


GENERATED_SAMPLES = {
    "corpora/xs/seed=0/manifest.json": "{}",  # a corpus, by its folder
    "views/sequences.parquet": b"PAR1\0\0",  # a corpus file, by its suffix
    "models/model.safetensors": b"\0\0\0\0",  # a trained model
    "models/checkpoint.pt": b"\0\0\0\0",
    "scores/scores-request.npz": b"PK\0\0",  # a score matrix
    "out/prediction.json": "{}",  # a run's output folder
    "predictions/prediction.json.gz": b"\x1f\x8b\0\0",
    "infra/run.tfvars": 'instance = "x"\n',  # infrastructure is defined outside the repository
}


@pytest.mark.parametrize("name", sorted(GENERATED_SAMPLES))
def test_generated_data_fails_naming_the_file(scratch, name):
    plant(scratch, name, GENERATED_SAMPLES[name])
    offences = hygiene.check_tree(scratch)
    assert len(offences) == 1
    assert offences[0].startswith(f"{name}: ")


def test_a_large_file_fails_naming_the_file(scratch):
    plant(scratch, "record/big.json", "x" * (hygiene.MAX_TRACKED_BYTES + 1))
    assert hygiene.check_tree(scratch)[0].startswith("record/big.json: larger than")


def test_ordinary_files_pass(scratch):
    plant(scratch, "src/pkg/module.py", "VALUE = 1\n")
    plant(scratch, "record/entry.json", '{"format": 1}\n')
    plant(scratch, "docs/logo.png", b"\x89PNG\r\n\x1a\n\0\0")
    assert hygiene.check_tree(scratch) == []
