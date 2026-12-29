"""PageRank of a weight matrix, as the equilibrium of a bored surfer's walk.

At each step the surfer either follows an edge from the current node, with
probability ``damping``, or teleports to any node uniformly at random. An edge
is followed with probability proportional to the current node's score for it,
so each row of the weight matrix is normalized into probabilities here. A node
whose row is all zeros, because it has no neighbours or its rule scored none
of them, is dangling: the surfer always teleports from it. This is
networkx's default treatment of dangling nodes.

Iteration stops when the L1 change between successive rank vectors falls below
``tolerance``. The tolerance is absolute, not scaled by the number of nodes.
"""

import math
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp

from .node_types import ProfessionalNode
from .weighting import WeightMatrix

DAMPING = 0.85
TOLERANCE = 1e-12
MAX_ITERATIONS = 100_000


class NotConverged(Exception):
    """PageRank did not converge within the allowed iterations."""


@dataclass(frozen=True)
class PageRank:
    """Each node's rank, with the iterations taken and the last L1 change."""

    ranks: dict[ProfessionalNode, float]
    iterations: int
    change: float


def pagerank(
    w: WeightMatrix,
    *,
    damping: float = DAMPING,
    tolerance: float = TOLERANCE,
    max_iterations: int = MAX_ITERATIONS,
) -> PageRank:
    """The PageRank of every node of ``w``.

    Raises:
        NotConverged: if the L1 change is still not below ``tolerance`` after
            ``max_iterations`` iterations.
    """
    n = len(w.nodes)
    if n == 0:
        return PageRank({}, 0, 0.0)
    totals = np.asarray(w.matrix.sum(axis=1)).ravel()
    dangling = totals == 0
    inverse = np.divide(1.0, totals, out=np.zeros(n), where=~dangling)
    walk = (sp.diags_array(inverse) @ w.matrix).T.tocsr()
    x = np.full(n, 1.0 / n)
    change = math.inf
    for iteration in range(1, max_iterations + 1):
        following = damping * (walk @ x + x[dangling].sum() / n) + (1.0 - damping) / n
        change = float(np.abs(following - x).sum())
        x = following
        if change < tolerance:
            return PageRank(dict(zip(w.nodes, x.tolist())), iteration, change)
    raise NotConverged(
        f"no convergence after {max_iterations} iterations; change {change:.2e}"
    )
