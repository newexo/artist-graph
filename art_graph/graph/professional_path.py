"""Subgraphs and paths of a professional graph."""

import networkx as nx


def professional_subgraph(g: nx.Graph, jobs):
    """Keep only the edges where a collaborator did one of the given jobs.

    For example, in a graph of movies and their actors, directors and writers,
    this gives the subgraph connected by actors.

    Args:
        g: A professional graph of works and people.
        jobs: The jobs to keep.

    Returns:
        An edge subgraph of ``g``.
    """
    jobs = set(jobs)
    edges = [edge for edge in g.edges if not jobs.isdisjoint(g.edges[edge]["job"])]
    return g.edge_subgraph(edges)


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
