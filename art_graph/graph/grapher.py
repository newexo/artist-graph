"""Build professional graphs: works linked to the people who made them."""

import networkx as nx

from ..records import Credit, Job, Person, Work, merge_jobs
from .node_types import PersonNode, WorkNode


def add_credit(g: nx.Graph, credit: Credit) -> None:
    """Add a credit to a professional graph as the edge between its person and work.

    The person and the work become nodes keyed by their IDs, with the record's
    other fields as plain attributes. The edge's ``jobs`` attribute is a list of
    plain dictionaries, one for each job. Adding a credit for a pair already in
    the graph merges its jobs into the edge's, as ``merge_jobs`` does.
    """
    person = PersonNode(credit.person.id)
    work = WorkNode(credit.work.id)
    g.add_node(person, **credit.person.model_dump(exclude={"id"}))
    g.add_node(work, **credit.work.model_dump(exclude={"id"}))
    jobs = credit.jobs
    if g.has_edge(person, work):
        jobs = _jobs(g.edges[person, work]) + jobs
    g.add_edge(person, work, jobs=[_plain(job) for job in merge_jobs(jobs)])


def credit(g: nx.Graph, *, person: str, work: str) -> Credit:
    """Read the edge between a person and a work back as a credit."""
    p, w = PersonNode(person), WorkNode(work)
    return Credit(
        person=Person(id=person, **g.nodes[p]),
        work=Work(id=work, **g.nodes[w]),
        jobs=_jobs(g.edges[p, w]),
    )


def _plain(job: Job) -> dict:
    return {**job.model_dump(), "characters": list(job.characters)}


def _jobs(edge: dict) -> tuple[Job, ...]:
    return tuple(Job(**job) for job in edge["jobs"])
