import networkx as nx
import pytest

from ..cinema import ACTING, FILM
from ..graph.grapher import add_credit
from ..records import Credit, Job, Person, Work


@pytest.fixture
def small_graph():
    """A professional graph small enough to reason about by hand.

    Films "1" to "3" form one component, each person acting in order::

        film 1: people a, b, c
        film 2: people a, b
        film 3: people a, d

    Film "4" and person e form a second component.
    """
    g = nx.Graph()
    for work, people in [("1", "abc"), ("2", "ab"), ("3", "ad"), ("4", "e")]:
        film = Work(id=work, title=f"Film {work}", kind=FILM)
        for position, person in enumerate(people, start=1):
            add_credit(
                g,
                Credit(
                    person=Person(id=person, name=f"Person {person}"),
                    work=film,
                    jobs=(Job(name=ACTING, position=position),),
                ),
            )
    return g
