"""Records of persons, works and credits, as a source gives them.

The terms are those of the professional graph's ubiquitous language. A record
holds what a source records and nothing computed: weights and fame are computed
from a graph, never stored on a record. Kind and job are open vocabularies, so
they are plain strings; ``art_graph.cinema`` publishes well-known values.
"""

from collections.abc import Iterable
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, StringConstraints

SourceId = Annotated[str, StringConstraints(strict=True, min_length=1)]
"""A person's or work's ID within one source."""


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True)


class Person(_Record):
    """A human being credited on a work."""

    id: SourceId
    name: str
    image: str | None = None


class Work(_Record):
    """What persons are credited on. Subclass it to add a domain's properties."""

    id: SourceId
    title: str
    kind: str
    year: int | None = None
    image: str | None = None
    rating: float | None = None
    votes: int | None = None


class Job(_Record):
    """What a person did on a work, with their position among its credits for it.

    position is counted from 1, each person once, or None when the source does
    not rank the job. characters are recorded as the source gives them.
    """

    name: str
    position: int | None = None
    characters: tuple[str, ...] = ()


W = TypeVar("W", bound=Work)


class Credit(_Record, Generic[W]):
    """The edge between a person and a work, with the person's jobs on the work."""

    person: Person
    work: W
    jobs: tuple[Job, ...]


def merge_jobs(jobs: Iterable[Job]) -> tuple[Job, ...]:
    """One job for each name, from a source's several listings of a person's jobs.

    Jobs keep the order in which their names first appear. A merged job keeps
    the lowest of its positions, or None if none was given, and every character,
    once each, in the order first listed.
    """
    merged: dict[str, Job] = {}
    for job in jobs:
        previous = merged.get(job.name)
        if previous is None:
            merged[job.name] = job
            continue
        known = [p for p in (previous.position, job.position) if p is not None]
        merged[job.name] = Job(
            name=job.name,
            position=min(known) if known else None,
            characters=tuple(dict.fromkeys(previous.characters + job.characters)),
        )
    return tuple(merged.values())
