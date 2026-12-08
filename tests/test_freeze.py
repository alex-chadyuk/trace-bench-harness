"""The freeze, where a plan requires it committed (PRD Non-Negotiable 8; acceptance scenario
11): "given a plan that requires committed freezes, when a test read is requested and the
freeze is not in a pushed commit that the run has checked out, then it is refused"."""

import subprocess

import pytest

from tbharness import canon, freeze

COORDINATES = {
    "scenario": "structure-population",
    "entry": "floor/bigram/none/frozen",
    "benchmark": "0.3.0",
    "rung": "xs",
    "variant": "latent",
    "seed": 0,
    "split": "test",
}
PLAN_HASH = "sha256:" + "1" * 64
CHOSEN = freeze.chosen_settings(
    COORDINATES, "0123456789abcdef", PLAN_HASH, {"name": "floor", "version": 1}, {"max_len": 64}
)


def _git(folder, *arguments):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *arguments],
        cwd=folder,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def checkout(tmp_path):
    """A checkout with a remote it can push to."""
    (tmp_path / "remote").mkdir()
    _git(tmp_path / "remote", "init", "--bare", "--initial-branch=main")
    root = tmp_path / "checkout"
    root.mkdir()
    _git(root, "init", "--initial-branch=main")
    _git(root, "remote", "add", "origin", str(tmp_path / "remote"))
    (root / "README.md").write_text("a checkout\n")
    _git(root, "add", "README.md")
    _git(root, "commit", "-m", "first")
    _git(root, "push", "origin", "main")
    return root


def _frozen(cut):
    return freeze.freeze(
        CHOSEN,
        cut,
        freeze.nothing_chosen_on(),
        "c" * 40,
        "d" * 40,
        PLAN_HASH,
        "2026-12-03T10:00:00Z",
    )


def test_the_two_parts_are_linked_by_the_chosen_settings_hash():
    frozen = _frozen({"rule": "strictly-above", "value": 0.07})
    assert frozen["chosen_settings_hash"] == canon.hash_of(CHOSEN)
    assert "cut" not in CHOSEN and "chosen_on" not in CHOSEN and "time" not in CHOSEN
    path = freeze.committed_path(frozen)
    assert path.parts[:2] == ("record", "_freezes") and path.parts[-2] == "seed=0"
    assert path.name == frozen["chosen_settings_hash"].removeprefix("sha256:")[:16] + ".json"


def test_a_freeze_must_be_committed_as_it_stands_and_pushed(checkout):
    frozen = _frozen({"rule": "strictly-above", "value": 0.07})
    path = freeze.committed_path(frozen)
    with pytest.raises(freeze.FreezeRefused, match="this checkout holds none at"):
        freeze.require_committed(checkout, CHOSEN)

    (checkout / path).parent.mkdir(parents=True)
    (checkout / path).write_bytes(canon.canonical(frozen))
    with pytest.raises(freeze.FreezeRefused, match="is not committed as it stands"):
        freeze.require_committed(checkout, CHOSEN)
    _git(checkout, "add", str(path))
    with pytest.raises(freeze.FreezeRefused, match="is not committed as it stands"):
        freeze.require_committed(checkout, CHOSEN)
    _git(checkout, "commit", "-m", "freeze")
    with pytest.raises(freeze.FreezeRefused, match="is on no pushed branch"):
        freeze.require_committed(checkout, CHOSEN)
    _git(checkout, "push", "origin", "main")
    assert freeze.require_committed(checkout, CHOSEN) == path

    (checkout / path).write_bytes(canon.canonical(_frozen(None)))
    with pytest.raises(freeze.FreezeRefused, match="is not committed as it stands"):
        freeze.require_committed(checkout, CHOSEN)
    other = {**CHOSEN, "chosen": {"max_len": 2}}
    with pytest.raises(freeze.FreezeRefused, match="this checkout holds none at"):
        freeze.require_committed(checkout, other)


def test_a_committed_freeze_that_names_other_chosen_settings_is_refused(checkout):
    frozen = _frozen(None)
    path = freeze.committed_path(frozen)
    (checkout / path).parent.mkdir(parents=True)
    forged = {**frozen, "chosen_settings": {**CHOSEN, "chosen": {"max_len": 2}}}
    (checkout / path).write_bytes(canon.canonical(forged))
    _git(checkout, "add", str(path))
    _git(checkout, "commit", "-m", "freeze")
    _git(checkout, "push", "origin", "main")
    with pytest.raises(freeze.FreezeRefused, match="does not name the chosen settings"):
        freeze.require_committed(checkout, CHOSEN)
