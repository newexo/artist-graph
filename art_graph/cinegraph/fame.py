from collections.abc import Callable, Iterable, Mapping
from typing import Any

import networkx as nx
import numpy as np

from .node_types import ProfessionalNode


def get_people(g):
    return [node for node in g.nodes if node.is_person]


def get_works(g):
    return [node for node in g.nodes if not node.is_person]


def sort_by_fame(nodes_fame):
    nodes_fame.sort(key=lambda node_fame: node_fame[1], reverse=True)


def fame_by_number_of_works(g: nx.Graph, people=None):
    if people is None:
        people = get_people(g)
    people_degree = [(person, g.degree(person)) for person in people]
    sort_by_fame(people_degree)
    return people_degree


def fame_by_pagerank(g: nx.Graph, people=None, pagerank=None):
    if people is None:
        people = get_people(g)
    if pagerank is None:
        pagerank = nx.pagerank(g)
    people_pagerank = [(person, pagerank[person]) for person in people]
    sort_by_fame(people_pagerank)
    return people_pagerank, pagerank


def works_by_pagerank(g: nx.Graph, works=None, pagerank=None):
    if works is None:
        works = get_works(g)
    if pagerank is None:
        pagerank = nx.pagerank(g)
    works_pagerank = [(work, pagerank[work]) for work in works]
    sort_by_fame(works_pagerank)
    return works_pagerank, pagerank


def neighbor_features(g: nx.Graph, node, get_feature):
    features = [(neighbor, get_feature(neighbor)) for neighbor in g.neighbors(node)]
    return {neighbor: feature for neighbor, feature in features if feature is not None}


# The rate constant Murdock (1962) fitted to the primacy effect in free recall:
# Murdock, B. B., Jr. (1962). The serial position effect of free recall.
# Journal of Experimental Psychology, 64(5), 482-488.
# https://doi.org/10.1037/h0045106
murdock_exponent = -0.77


def normalized_exponential_decay(
    n: int, exponent: float = murdock_exponent
) -> np.ndarray:
    """Weights for n positions, decaying exponentially from the first and summing to 1."""
    x = np.exp(exponent * np.array(range(n)))
    return x / x.sum()


def weight_zero(g, weight="weight"):
    for edge in g.edges:
        g.edges[edge][weight] = 0


def weight_by_order(
    g: nx.Graph,
    nodes: Iterable[ProfessionalNode],
    sort_nodes: Callable[[list[ProfessionalNode]], None],
    *,
    exponent: float = murdock_exponent,
    weight: str = "weight",
) -> None:
    """Weight each node's edges by normalized exponential decay.

    sort_nodes sorts a node's neighbours in place, first to last; the edge to
    the first neighbour gets the largest weight, and each node's weights sum
    to 1.
    """
    for node in nodes:
        neighbors = list(g.neighbors(node))
        sort_nodes(neighbors)
        x = normalized_exponential_decay(len(neighbors), exponent=exponent)
        for i, neighbor in enumerate(neighbors):
            g.edges[(node, neighbor)][weight] = x[i]


def weight_by_edge_order(
    g: nx.Graph,
    get_order: Callable[[Mapping[str, Any]], float],
    *,
    nodes: Iterable[ProfessionalNode] | None = None,
    exponent: float = murdock_exponent,
    weight: str = "weight",
) -> None:
    """Weight each work's edges by its people's order, such as billing.

    get_order reads a position from an edge's data, lowest first, so the
    first-billed person gets the largest weight. Each source supplies its own
    order: TMDb's cast order, IMDb's ordering, or Wikidata's statement order.
    Ties keep the graph's neighbour order. nodes defaults to every work. An
    edge whose order cannot be read raises rather than being guessed.
    """
    if nodes is None:
        nodes = get_works(g)
    for node in nodes:
        neighbors = sorted(
            g.neighbors(node), key=lambda neighbor: get_order(g.edges[(node, neighbor)])
        )
        x = normalized_exponential_decay(len(neighbors), exponent=exponent)
        for i, neighbor in enumerate(neighbors):
            g.edges[(node, neighbor)][weight] = x[i]


def weight_by_feature_order(g, nodes, get_feature):
    def sort_by_feature(neighbors):
        neighbors.sort(key=get_feature, reverse=True)

    weight_by_order(g, nodes, sort_by_feature)


def person_work(edge):
    if edge[0].is_person:
        p, w = edge
    else:
        w, p = edge
    return p, w


def weight_by_function(g, f, weight="weight"):
    weight_zero(g, weight=weight)
    for edge in g.edges:
        p, w = person_work(edge)
        g.edges[edge][weight] = f(p, w)
