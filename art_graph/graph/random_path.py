"""Random paths between persons, for choosing two persons a given distance apart.

A path alternates persons and works. Its distance is the number of hops: two
steps, person to work to person. The paths made here are shortest paths, so a
path of distance n is the least number of hops between its ends.
"""

from collections.abc import Iterable

import networkx as nx
import numpy as np

from .node_types import PersonNode, ProfessionalNode


class PathNotFoundException(Exception):
    """No path of the requested distance was found."""


def select_random_nodes(
    nodes: Iterable[ProfessionalNode],
    *,
    size: int = 1,
    replace: bool = False,
    rng: np.random.Generator,
) -> list[ProfessionalNode]:
    """Choose ``size`` nodes at random.

    The nodes are sorted first, so the choice depends only on ``rng`` and on
    which nodes are given, not on their order.
    """
    nodes = sorted(nodes, key=repr)
    chosen = rng.choice(len(nodes), size=size, replace=replace)
    return [nodes[i] for i in chosen]


def make_people_subgraph(g: nx.Graph, people: Iterable[PersonNode]) -> nx.Graph:
    """The subgraph of ``people`` and the works any of them is credited on."""
    people = set(people)
    works = [
        node
        for node in g.nodes
        if not node.is_person and not people.isdisjoint(g.neighbors(node))
    ]
    return g.subgraph(people.union(works))


def make_path_from_starting_node(
    g: nx.Graph,
    start: PersonNode,
    candidates: Iterable[PersonNode],
    *,
    distance: int,
    rng: np.random.Generator,
) -> list[ProfessionalNode]:
    """A shortest path from ``start`` to a random candidate ``distance`` hops away.

    Raises:
        PathNotFoundException: if no candidate is exactly ``distance`` hops away.
    """
    outer = nx.ego_graph(g, start, radius=2 * distance)
    inner = nx.ego_graph(outer, start, radius=2 * distance - 1)
    ends = set(candidates) & set(outer.nodes) - set(inner.nodes)
    if not ends:
        raise PathNotFoundException()
    (end,) = select_random_nodes(ends, rng=rng)
    return nx.shortest_path(g, start, end)


def make_path_by_iteration(
    g: nx.Graph,
    candidates: Iterable[PersonNode],
    *,
    distance: int,
    rng: np.random.Generator,
    max_iter: int = 100,
) -> list[ProfessionalNode]:
    """A shortest path between two candidates ``distance`` hops apart.

    Tries up to ``max_iter`` random starting candidates.

    Raises:
        PathNotFoundException: if no starting candidate tried has a candidate
            ``distance`` hops away.
    """
    candidates = list(candidates)
    for _ in range(max_iter):
        (start,) = select_random_nodes(candidates, rng=rng)
        try:
            return make_path_from_starting_node(
                g, start, candidates, distance=distance, rng=rng
            )
        except PathNotFoundException:
            continue
    raise PathNotFoundException()


class PathMaker:
    """Makes shortest paths between candidates, such as the most famous persons.

    Distances are measured among the candidates and the works they are credited
    on, so a path passes through candidates only.
    """

    candidates: set[PersonNode]
    g: nx.Graph

    def __init__(self, g: nx.Graph, candidates: Iterable[PersonNode] | None = None):
        if candidates is None:
            candidates = [node for node in g.nodes if node.is_person]
            self.g = g
        else:
            candidates = list(candidates)
            self.g = make_people_subgraph(g, candidates)
        self.candidates = set(candidates)

    def make_path(
        self, distance: int, *, rng: np.random.Generator, max_iter: int = 100
    ) -> list[ProfessionalNode]:
        """A shortest path between two candidates ``distance`` hops apart.

        Raises:
            PathNotFoundException: if ``max_iter`` random starts find none.
        """
        return make_path_by_iteration(
            self.g, self.candidates, distance=distance, rng=rng, max_iter=max_iter
        )
