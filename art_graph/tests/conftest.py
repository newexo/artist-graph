import networkx as nx
import pytest

from ..cinegraph.grapher import add_arc


@pytest.fixture
def small_graph():
    """A professional graph small enough to reason about by hand.

    Works 1 to 3 form one component::

        work 1: people a, b, c
        work 2: people a, b
        work 3: people a, d

    Work 4 and person e form a second component.
    """
    g = nx.Graph()
    for work, people in [(1, "abc"), (2, "ab"), (3, "ad"), (4, "e")]:
        for person in people:
            add_arc(g, work, person)
    return g
