"""Checks every entry format shares: coordinates, conditions and their digest."""

from __future__ import annotations

from ... import conditions, coords
from ..schema import EntryRefused


def check_address(document, what):
    """The entry's coordinates are valid, its conditions are in their written form, and the
    digest it states is theirs. Returns the coordinates."""
    coordinates = coords.Coordinates.of(document["coordinates"])
    found = conditions.digest(document["conditions"])
    if found != document["conditions_digest"]:
        raise EntryRefused(
            f"{what}.conditions_digest is {document['conditions_digest']}, but its conditions "
            f"have the digest {found}"
        )
    return coordinates
