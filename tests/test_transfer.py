"""The content-addressed store's folder backend, and the staging check (scenario 36)."""

import pytest

from tbharness import canon
from tbharness.transfer import store as transfer
from tbharness.transfer.local import FolderStore


@pytest.fixture
def kept(tmp_path):
    (tmp_path / "store").mkdir()
    return FolderStore(tmp_path / "store")


def _put(kept, tmp_path, data):
    path = tmp_path / "file"
    path.write_bytes(data)
    return kept.put(path)


def test_a_file_is_kept_under_its_content_hash(kept, tmp_path):
    content_hash, size = _put(kept, tmp_path, b"a prediction file")
    assert (content_hash, size) == (canon.content_hash(b"a prediction file"), 17)
    held = kept.fetch(content_hash)
    assert held.read_bytes() == b"a prediction file"
    digest = content_hash.removeprefix("sha256:")
    assert held.relative_to(kept.root).as_posix() == f"sha256/{digest[:2]}/{digest}"
    assert _put(kept, tmp_path, b"a prediction file") == (content_hash, size)  # again: no change


def test_a_file_that_was_never_put_is_not_there(kept):
    assert kept.fetch(canon.content_hash(b"never put")) is None
    with pytest.raises(transfer.StagingRefused, match="not a content hash"):
        kept.fetch("abc")


def test_a_store_must_be_a_folder(tmp_path):
    with pytest.raises(transfer.StagingRefused, match="is not a folder"):
        FolderStore(tmp_path / "missing")


def test_verify_hashes_the_file_again(kept, tmp_path):
    content_hash, size = _put(kept, tmp_path, b"a prediction file")
    transfer.verify(kept, "predictions.type-level", content_hash, size)
    with pytest.raises(transfer.StagingRefused, match="predictions.type-level: the staged file is"):
        transfer.verify(kept, "predictions.type-level", content_hash, size + 1)
    kept.fetch(content_hash).write_bytes(b"something else")
    with pytest.raises(transfer.StagingRefused, match="predictions.type-level: the staged file's"):
        transfer.verify(kept, "predictions.type-level", content_hash, size)
    with pytest.raises(transfer.StagingRefused, match=r"predictions\.other .* is not staged"):
        transfer.verify(kept, "predictions.other", canon.content_hash(b"absent"), 6)


def test_staging_leaves_the_proposed_entry_as_it_was(kept, tmp_path):
    content_hash, size = _put(kept, tmp_path, b"a prediction file")
    proposed = {
        "predictions": {
            "held": {"hash": content_hash, "bytes": size},
            "not-held": {"held": False, "reason": "not kept"},
            "malformed": {"hash": "abc"},
        }
    }
    staged = transfer.stage(proposed, kept, "2026-12-02T00:00:00Z")
    assert "receipt" not in proposed["predictions"]["held"]
    assert staged["predictions"]["held"]["receipt"] == {"checked": "2026-12-02T00:00:00Z"}
    assert staged["predictions"]["not-held"] == {"held": False, "reason": "not kept"}
    assert staged["predictions"]["malformed"] == {"hash": "abc"}  # left for the format to refuse
    assert transfer.without_receipts(staged) == transfer.without_receipts(proposed)
