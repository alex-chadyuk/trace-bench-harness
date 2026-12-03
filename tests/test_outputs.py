"""A method's output folder is data (PRD, Edge Cases; acceptance scenario 10's writes).

The harness walks the folder without following a link and refuses anything but the files the
scenario declares."""

import os

import pytest

from tbharness import canon
from tbharness.isolate import outputs

NAMES = ("scores.json",)


@pytest.fixture
def folder(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "scores.json").write_text('{"directed": [], "bidirected": []}')
    return out


def test_the_declared_files_are_listed_with_their_hashes(folder):
    data = (folder / "scores.json").read_bytes()
    assert outputs.walk(folder, NAMES) == [["scores.json", canon.content_hash(data), len(data)]]


def test_a_symbolic_link_is_refused_whatever_it_points_at(folder, tmp_path):
    secret = tmp_path / "labels.json"
    secret.write_text("the truth")
    for name, target in (("link.json", secret), ("dangling", tmp_path / "nowhere"), ("up", "..")):
        (folder / name).symlink_to(target)
        with pytest.raises(outputs.OutputRefused, match=f"{name!r} is a symbolic link"):
            outputs.walk(folder, NAMES)
        (folder / name).unlink()


def test_a_declared_file_that_is_a_link_is_refused_and_not_followed(folder, tmp_path):
    secret = tmp_path / "labels.json"
    secret.write_text("the truth")
    (folder / "scores.json").unlink()
    (folder / "scores.json").symlink_to(secret)
    with pytest.raises(outputs.OutputRefused, match="'scores.json' is a symbolic link"):
        outputs.walk(folder, NAMES)


def test_a_hard_linked_file_is_refused(folder, tmp_path):
    os.link(folder / "scores.json", tmp_path / "second-name")
    with pytest.raises(outputs.OutputRefused, match="hard-linked"):
        outputs.walk(folder, NAMES)


def test_a_pipe_is_refused(folder):
    os.mkfifo(folder / "pipe")
    with pytest.raises(outputs.OutputRefused, match="a device, a pipe or a socket"):
        outputs.walk(folder, NAMES)


def test_a_folder_or_an_undeclared_file_is_refused(folder):
    (folder / "sub").mkdir()
    with pytest.raises(outputs.OutputRefused, match="'sub' is a folder"):
        outputs.walk(folder, NAMES)
    (folder / "sub").rmdir()
    (folder / "model.pkl").write_bytes(b"\x80")
    with pytest.raises(outputs.OutputRefused, match="'model.pkl' is not a file the scenario"):
        outputs.walk(folder, NAMES)


def test_a_missing_declared_file_is_refused(folder):
    (folder / "scores.json").unlink()
    with pytest.raises(outputs.OutputRefused, match="did not write 'scores.json'"):
        outputs.walk(folder, NAMES)


def test_an_output_folder_that_is_a_link_is_refused(folder, tmp_path):
    (tmp_path / "link").symlink_to(folder)
    with pytest.raises(outputs.OutputRefused, match="is not a folder"):
        outputs.walk(tmp_path / "link", NAMES)


def test_what_is_declared_follows_the_scenario_and_what_the_entry_emits():
    assert outputs.declared("structure", "scores") == ("scores.json",)
    assert outputs.declared("structure", "graph") == ("prediction.json",)
    with pytest.raises(outputs.OutputRefused, match="no output is declared"):
        outputs.declared("rootcause", "scores")
