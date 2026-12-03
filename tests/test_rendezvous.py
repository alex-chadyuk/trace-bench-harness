"""The rendezvous: files by content hash, crossings announced by pointers, and areas that a
host reaches by the side of the barrier it is on (plan D5b). Both backends are tested: a
folder, and an object store reached through its command-line client, here a stand-in script."""

import stat
import sys

import pytest

from tbharness.transfer import objectstore, rendezvous
from tbharness.transfer.rendezvous import FROM_METHOD, METHOD, RESULTS, TO_METHOD, TRUTH

# A stand-in for the object store's client: `s3 cp` and `s3 ls` over a local folder.
CLIENT = """#!{python}
import shutil, sys
from pathlib import Path

root = Path({root!r})
arguments = sys.argv[1:]
assert arguments[0] == "s3", arguments


def local(name):
    if name.startswith("{scheme}"):
        return root / name[len("{scheme}"):]
    return Path(name)


if arguments[1] == "ls":
    path = local(arguments[2])
    if not path.is_file():
        sys.exit(1)
    print("2026-12-03 10:00:00", path.stat().st_size, path.name)
elif arguments[1] == "cp":
    assert arguments[4:] == ["--no-progress"], arguments
    source, target = local(arguments[2]), local(arguments[3])
    if not source.is_file():
        sys.stderr.write("fatal error: the object does not exist\\n")
        sys.exit(1)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
else:
    sys.exit(2)
"""
LOCATION = objectstore.SCHEME + "a-bucket/a/prefix"


@pytest.fixture(params=["folder", "object store"])
def location(request, tmp_path, monkeypatch):
    """A transfer store's location, for each backend."""
    if request.param == "folder":
        (tmp_path / "store").mkdir()
        return tmp_path / "store"
    client = tmp_path / "bin" / "aws-stand-in"
    client.parent.mkdir()
    client.write_text(
        CLIENT.format(
            python=sys.executable, root=str(tmp_path / "objects"), scheme=objectstore.SCHEME
        )
    )
    client.chmod(client.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(objectstore.ObjectArea, "executable", str(client))
    return LOCATION


def _file(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_a_crossing_is_put_announced_and_fetched_by_hash(location, tmp_path):
    truth = rendezvous.open_store(location, TRUTH, tmp_path / "scratch-s")
    method = rendezvous.open_store(location, METHOD, tmp_path / "scratch-m")
    settings = _file(tmp_path, "chosen-settings.json", b'{"chosen":{}}')
    assert method.pointer(TO_METHOD, "run-1/point/chosen-settings") is None

    item = rendezvous.item("chosen-settings", "chosen-settings.json", settings)
    assert truth.put(TO_METHOD, settings) == (item["hash"], item["bytes"])
    truth.announce(TO_METHOD, "run-1/point/chosen-settings", [item])
    truth.announce(TO_METHOD, "run-1/point/chosen-settings", [item])  # again: nothing changes
    assert method.pointer(TO_METHOD, "run-1/point/chosen-settings") == [item]
    fetched = method.fetch(TO_METHOD, item, tmp_path / "given" / "chosen-settings.json")
    assert fetched.read_bytes() == b'{"chosen":{}}'

    other = rendezvous.item("chosen-settings", "chosen-settings.json", _file(tmp_path, "o", b"{}"))
    with pytest.raises(rendezvous.RendezvousRefused, match="a crossing is announced once"):
        truth.announce(TO_METHOD, "run-1/point/chosen-settings", [other])
    with pytest.raises(
        rendezvous.RendezvousRefused, match="was announced in to-method and is not there"
    ):
        method.fetch(TO_METHOD, other, tmp_path / "given" / "other.json")
    for key in ("../escape", "a//b", "", "a/b.json/"):
        with pytest.raises(rendezvous.RendezvousRefused, match="is not a pointer's key"):
            truth.announce(TO_METHOD, key, [item])
    with pytest.raises(rendezvous.RendezvousRefused, match="does not name a file by content hash"):
        truth.announce(TO_METHOD, "run-1/x", [{"name": "x"}])


def test_a_host_reaches_only_the_areas_of_its_side(location, tmp_path):
    """A method host reads `to-method` and writes `from-method`. The freeze and the scores
    are in an area it is never given."""
    method = rendezvous.open_store(location, METHOD, tmp_path / "scratch-m")
    truth = rendezvous.open_store(location, TRUTH, tmp_path / "scratch-s")
    landing = rendezvous.open_store(location, rendezvous.LANDING, tmp_path / "scratch-l")
    scores = _file(tmp_path, "scores.json", b'{"directed":[]}')
    item = rendezvous.item("prediction", "scores.json", scores)

    method.put(FROM_METHOD, scores)
    method.announce(FROM_METHOD, "run-1/point/validation", [item])
    assert truth.pointer(FROM_METHOD, "run-1/point/validation") == [item]
    truth.put(RESULTS, scores)
    truth.announce(RESULTS, "run-1/point/result", [item])
    assert landing.pointer(RESULTS, "run-1/point/result") == [item]

    for refused in (
        lambda: method.pointer(RESULTS, "run-1/point/result"),
        lambda: method.fetch(RESULTS, item, tmp_path / "stolen.json"),
        lambda: method.put(RESULTS, scores),
        lambda: method.put(TO_METHOD, scores),
        lambda: method.announce(TO_METHOD, "run-1/point/chosen-settings", [item]),
        lambda: truth.put(FROM_METHOD, scores),
        lambda: truth.announce(FROM_METHOD, "run-1/point/test", [item]),
        lambda: landing.put(RESULTS, scores),
        lambda: landing.pointer(FROM_METHOD, "run-1/point/validation"),
    ):
        with pytest.raises(rendezvous.RendezvousRefused, match="host does not (read|write) the"):
            refused()
    assert not (tmp_path / "stolen.json").exists()
    with pytest.raises(rendezvous.RendezvousRefused, match="'owner' is not one of"):
        rendezvous.Rendezvous({}, "owner")


def test_a_file_that_is_not_what_its_pointer_names_is_refused_naming_it(tmp_path):
    (tmp_path / "store").mkdir()
    method = rendezvous.open_store(tmp_path / "store", METHOD, tmp_path / "m")
    truth = rendezvous.open_store(tmp_path / "store", TRUTH, tmp_path / "s")
    scores = _file(tmp_path, "scores.json", b'{"directed":[]}')
    item = rendezvous.item("prediction", "val-predict/scores.json", scores)
    method.put(FROM_METHOD, scores)
    kept = next(p for p in (tmp_path / "store" / FROM_METHOD / "sha256").rglob("*") if p.is_file())
    kept.write_bytes(b'{"directed":[{"src":"a","dst":"b","score":1.0}]}')
    with pytest.raises(rendezvous.RendezvousRefused) as refusal:
        truth.fetch(FROM_METHOD, item, tmp_path / "received.json")
    assert "val-predict/scores.json: the file in from-method has content" in str(refusal.value)
    assert not (tmp_path / "received.json").exists()


def test_a_wait_polls_until_the_pointer_is_there_or_its_cap_has_passed(tmp_path):
    (tmp_path / "store").mkdir()
    method = rendezvous.open_store(tmp_path / "store", METHOD, tmp_path / "m")
    truth = rendezvous.open_store(tmp_path / "store", TRUTH, tmp_path / "s")
    item = rendezvous.item("chosen-settings", "c.json", _file(tmp_path, "c.json", b"{}"))
    now, slept = [0.0], []

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds
        if len(slept) == 3:
            truth.put(TO_METHOD, tmp_path / "c.json")
            truth.announce(TO_METHOD, "run-1/p/chosen-settings", [item])

    found = method.wait(TO_METHOD, "run-1/p/chosen-settings", 60, 5, lambda: now[0], sleep)
    assert found == [item] and slept == [5, 5, 5]

    slept.clear()
    with pytest.raises(rendezvous.WaitEnded) as ended:
        method.wait(TO_METHOD, "run-1/q/chosen-settings", 12, 5, lambda: now[0], sleep)
    assert slept == [5, 5, 2] and ended.value.key == "run-1/q/chosen-settings"
    assert not isinstance(ended.value, rendezvous.Refusal)  # a clean end, not a fault


def test_the_object_store_backend_says_what_failed_without_the_location(tmp_path, monkeypatch):
    monkeypatch.setattr(objectstore.ObjectArea, "executable", "no-such-client-on-this-machine")
    store = rendezvous.open_store(LOCATION, TRUTH, tmp_path / "scratch")
    with pytest.raises(objectstore.StagingRefused, match="was not found on the path") as refusal:
        store.put(RESULTS, _file(tmp_path, "x.json", b"{}"))
    assert "a-bucket" not in str(refusal.value)

    failing = tmp_path / "failing-client"
    failing.write_text(
        f"#!{sys.executable}\nimport sys\nsys.stderr.write('access denied')\nsys.exit(255)\n"
    )
    failing.chmod(0o755)
    monkeypatch.setattr(objectstore.ObjectArea, "executable", str(failing))
    for call in (
        lambda: store.put(RESULTS, tmp_path / "x.json"),
        lambda: store.pointer(RESULTS, "run-1/p/result"),
    ):
        with pytest.raises(
            objectstore.StagingRefused, match="exit status 255.: access denied"
        ) as refusal:
            call()
        assert "a-bucket" not in str(refusal.value)
    assert objectstore.is_location(LOCATION) and not objectstore.is_location(str(tmp_path))
