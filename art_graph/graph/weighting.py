"""Weightings of a professional graph: where a bored surfer goes next.

A weighting is two outward rules, one for persons and one for works. A rule
looks at one node and its credits, and scores each neighbour the surfer may
step to next: a person's rule scores their works, and a work's rule scores its
persons. Scores are non-negative, and need not sum to 1. ``weight_matrix``
puts every node's scores in that node's row, and PageRank normalizes the rows
into probabilities. A neighbour a rule leaves out scores 0.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import networkx as nx
import scipy.sparse as sp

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
