"""Coordinates, the path template, and conditions in their written form."""

from pathlib import Path

import pytest

from tbharness import canon, conditions, coords

POINT = coords.Coordinates(
    "structure-population", "floor/bigram/none/frozen", "0.3.0", "xs", "latent", 0, "test"
)
DIGEST = "0123456789abcdef"


def test_the_path_template():
    assert coords.point_folder(POINT, DIGEST) == Path(
        "record/structure-population/0.3.0/xs/latent/floor__bigram__none__frozen/0123456789abcdef"
    )
    assert coords.split_folder(POINT, DIGEST) == Path(
        "record/structure-population/0.3.0/xs/latent/floor__bigram__none__frozen/0123456789abcdef/seed=0/test"
    )


def test_an_entry_file_carries_a_stamp_and_the_start_of_its_hash():
    entry_hash = canon.content_hash(b"an entry")
    name = coords.entry_file(coords.stamp_of("2026-12-02T15:30:00Z"), entry_hash)
    assert name == f"20261202T153000Z-{entry_hash[7:15]}.json"
    assert coords.entry_file(coords.IMPORT_STAMP, entry_hash) == f"v0-{entry_hash[7:15]}.json"
    path = coords.split_folder(POINT, DIGEST) / name
    assert coords.parse(path) == (POINT, DIGEST, "20261202T153000Z", entry_hash[7:15])


def test_a_stamp_holds_no_run_of_twelve_digits():
    """A run of twelve digits reads as an account identifier to the hygiene check."""
    from tbharness import hygiene

    stamp = coords.stamp_of("2026-12-02T15:30:00Z")
    assert hygiene.identifier_offences(f"{stamp}-0123abcd.json") == []


@pytest.mark.parametrize(
    "time", ["2026-12-02 15:30:00", "2026-12-02T15:30:00+00:00", "20261202T153000Z", None]
)
def test_a_time_in_another_form_is_refused(time):
    with pytest.raises(coords.CoordinatesRefused):
        coords.stamp_of(time)


@pytest.mark.parametrize(
    "changed",
    [
        {"scenario": "../x"},
        {"rung": ""},
        {"variant": "a/b"},
        {"entry": "floor//bigram"},
        {"entry": "a__b"},
        {"entry": ".."},
        {"seed": -1},
        {"seed": "0"},
        {"seed": True},
        {"split": "train"},
        {"benchmark": ".."},
    ],
    ids=repr,
)
def test_coordinates_that_cannot_name_a_place_are_refused(changed):
    with pytest.raises(coords.CoordinatesRefused):
        coords.Coordinates.of({**POINT.as_document(), **changed})


def test_coordinates_missing_a_field_are_refused_naming_it():
    document = POINT.as_document()
    assert coords.Coordinates.of(document) == POINT
    del document["variant"]
    with pytest.raises(coords.CoordinatesRefused, match="missing 'variant'"):
        coords.Coordinates.of(document)
    with pytest.raises(coords.CoordinatesRefused, match="unknown field"):
        coords.Coordinates.of({**POINT.as_document(), "study": "x"})


@pytest.mark.parametrize(
    "path",
    [
        "record/structure-population/0.3.0/xs/latent/a/0123456789abcdef/seed=0/test/notes.json",
        "record/structure-population/0.3.0/xs/a/0123456789abcdef/seed=0/test/v0-0123abcd.json",
        "elsewhere/structure-population/0.3.0/xs/latent/a/0123456789abcdef/seed=0/test/v0-0123abcd.json",
        "record/structure-population/0.3.0/xs/latent/a/0123/seed=0/test/v0-0123abcd.json",
    ],
)
def test_a_path_that_is_not_an_entrys_place_is_refused(path):
    with pytest.raises(coords.CoordinatesRefused):
        coords.parse(path)


def test_conditions_are_settings_grain_and_data():
    built = conditions.build({"context": 2}, {"context": "int", "tau": "float"}, "session", "whole")
    assert built == {"settings": {"context": 2}, "grain": "session", "data": "whole"}
    assert conditions.check(built) is built


def test_a_share_of_the_corpus_is_written_in_full():
    share = {"unit": "sequences", "percent": 25, "draw": "lowest-hash", "seed": 3}
    built = conditions.build({}, {}, "request", share)
    assert built["data"] == {"unit": "sequences", "percent": 25.0, "draw": "lowest-hash", "seed": 3}
    assert conditions.digest(built) != conditions.digest(
        conditions.build({}, {}, "request", "whole")
    )


@pytest.mark.parametrize(
    ("settings", "data", "expected"),
    [
        ({"taus": 1}, "whole", "'taus' is not one the adapter declares"),
        ({"tau": "high"}, "whole", "settings.tau"),
        ({}, "half", "neither 'whole' nor a share"),
        ({}, {"unit": "sequences", "percent": 25, "draw": "x"}, "data is missing 'seed'"),
        (
            {},
            {"unit": "sequences", "percent": 100, "draw": "x", "seed": 0},
            "strictly between 0 and 100",
        ),
        (
            {},
            {"unit": "sequences", "percent": 25, "draw": "x", "seed": 0, "of": "train"},
            "unknown field",
        ),
    ],
)
def test_conditions_with_no_written_form_are_refused_naming_the_fault(settings, data, expected):
    with pytest.raises((conditions.ConditionsRefused, canon.CanonRefused), match=expected):
        conditions.build(settings, {"tau": "float"}, "request", data)


def test_conditions_missing_a_part_are_refused_naming_it():
    with pytest.raises(conditions.ConditionsRefused, match="missing 'grain'"):
        conditions.digest({"settings": {}, "data": "whole"})
    with pytest.raises(conditions.ConditionsRefused, match="written form"):
        conditions.digest(
            {
                "settings": {},
                "grain": "request",
                "data": {"unit": "s", "percent": 25, "draw": "x", "seed": 0},
            }
        )
