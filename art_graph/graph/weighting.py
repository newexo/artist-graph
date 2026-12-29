"""Weightings of a professional graph: where a bored surfer goes next.

A weighting is two outward rules, one for persons and one for works. A rule
looks at one node and its credits, and scores each neighbour the surfer may
step to next: a person's rule scores their works, and a work's rule scores its
persons. Scores are non-negative, and need not sum to 1. ``weight_matrix``
puts every node's scores in that node's row, and PageRank normalizes the rows
into probabilities. A neighbour a rule leaves out scores 0.
"""

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import networkx as nx
import numpy as np
import scipy.sparse as sp

from ..cinema import ACTING
from .node_types import ProfessionalNode

Rule = Callable[[nx.Graph, ProfessionalNode], Mapping[ProfessionalNode, float]]
"""Scores a node's neighbours: ``rule(g, node)`` gives ``{neighbour: score}``."""


@dataclass(frozen=True)
class WeightMatrix:
    """Each node's scores for its neighbours, one row per node.

    ``matrix[i, j]`` is the score node ``nodes[i]`` gives ``nodes[j]``.
    """

    nodes: tuple[ProfessionalNode, ...]
    matrix: sp.csr_array


def uniform(g: nx.Graph, node: ProfessionalNode) -> dict[ProfessionalNode, float]:
    """Score every neighbour the same, so each is equally likely."""
    return {neighbor: 1.0 for neighbor in g[node]}


def _order(node: ProfessionalNode) -> tuple[bool, str, int | str]:
    return node.is_person, type(node.id).__name__, node.id


def weight_matrix(g: nx.Graph, *, persons: Rule, works: Rule) -> WeightMatrix:
    """Score every node's neighbours, with ``persons`` for persons and ``works``
    for works.

    The nodes are works then persons, each sorted by ID, so the matrix does not
    depend on the order in which the graph was built.

    Raises:
        ValueError: if a rule gives a negative score, or scores a node that is
            not a neighbour.
    """
    nodes = tuple(sorted(g.nodes, key=_order))
    position = {node: i for i, node in enumerate(nodes)}
    rows, cols, scores = [], [], []
    for i, node in enumerate(nodes):
        rule = persons if node.is_person else works
        for neighbor, score in rule(g, node).items():
            if score < 0:
                raise ValueError(f"negative score {score} from {node} to {neighbor}")
            if neighbor not in g[node]:
                raise ValueError(f"{neighbor} is not a neighbor of {node}")
            rows.append(i)
            cols.append(position[neighbor])
            scores.append(float(score))
    matrix = sp.csr_array((scores, (rows, cols)), shape=(len(nodes), len(nodes)))
    return WeightMatrix(nodes, matrix)


EdgeScore = Callable[[nx.Graph, ProfessionalNode, ProfessionalNode], float]
"""Scores one step: ``score(g, node, neighbour)``, from ``node`` to ``neighbour``."""


def by_edge(score: EdgeScore) -> Rule:
    """A rule that scores each neighbour on its own, with ``score``.

    ``score`` sees the graph and both ends of the step, so it can read the
    edge's jobs and either node's attributes, and knows which way the step goes.
    """

    def rule(g: nx.Graph, node: ProfessionalNode) -> dict[ProfessionalNode, float]:
        return {neighbor: score(g, node, neighbor) for neighbor in g[node]}

    return rule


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


def billing(*, exponent: float = murdock_exponent) -> Rule:
    """A works' rule for an actor graph: the surfer prefers the top-billed.

    Each person scores ``exp(exponent * (position - 1))`` by their position in
    the work's acting credits, so that, normalized, positions 1 to n get
    ``normalized_exponential_decay(n)``. The default is the rate Murdock (1962)
    fitted to the primacy effect in free recall. A person with no acting job on
    the work, or with no position in it, scores 0; a work none of whose persons
    has a position is dangling.
    """

    def score(g: nx.Graph, work: ProfessionalNode, person: ProfessionalNode) -> float:
        for job in g.edges[work, person]["jobs"]:
            if job["name"] == ACTING and job["position"] is not None:
                return math.exp(exponent * (job["position"] - 1))
        return 0.0

    return by_edge(score)


def by_work(f: Callable[[Mapping[str, Any]], float]) -> Rule:
    """A persons' rule: the surfer at a person prefers works by their attributes.

    Each of the person's works scores ``f(attributes)``, where ``attributes``
    are the work's node attributes, such as ``rating`` and ``votes``. No formula
    is built in: ratings and vote counts mean different things in different
    sources, and a study chooses its own.
    """

    def score(g: nx.Graph, person: ProfessionalNode, work: ProfessionalNode) -> float:
        return f(g.nodes[work])

    return by_edge(score)
