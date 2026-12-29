"""Positions: a person's rank among a work's credits for one job."""

from collections.abc import Hashable, Iterable
from typing import TypeVar

K = TypeVar("K", bound=Hashable)


def positions(listing: Iterable[K]) -> dict[K, int]:
    """Each person's position in one job's listing, in the source's order.

    Each person counts once, at their first listing, from 1, however the source
    numbers its rows: from 0, from 1, or across several jobs.
    """
    ranked: dict[K, int] = {}
    for person in listing:
        if person not in ranked:
            ranked[person] = len(ranked) + 1
    return ranked
