"""Subgraphs and paths of a professional graph."""

from collections.abc import Collection

import networkx as nx

from .node_types import ProfessionalNode


def scoped(g: nx.Graph, *, kinds: Collection[str], jobs: Collection[str]) -> nx.Graph:
    """Keep the credits for one of the given jobs, on works of one of the given kinds.

    A credit is kept if any of its jobs is in ``jobs``. For example, in a graph
    of films and series with their actors, directors and writers, kinds
    ``{FILM}`` and jobs ``{ACTING}`` give the films connected by their actors.

    Returns:
        An edge subgraph of ``g``: a view that shares its nodes' attributes.
    """
    kinds, jobs = set(kinds), set(jobs)

    def in_scope(u: ProfessionalNode, v: ProfessionalNode, attributes: dict) -> bool:
        work = v if u.is_person else u
        return g.nodes[work].get("kind") in kinds and any(
            job["name"] in jobs for job in attributes["jobs"]
        )

    return g.edge_subgraph(
        (u, v) for u, v, attributes in g.edges(data=True) if in_scope(u, v, attributes)
    )


def path_details(path, get_person, get_work):
    """Look up the person or work behind each node of a path.

    Args:
        path: A sequence of nodes.
        get_person: Looks up a person by id.
        get_work: Looks up a work by id.
    """
    details = []
    for node in path:
        if node.is_person:
            details.append(get_person(node.id))
        else:
            details.append(get_work(node.id))
    return details
