import numpy as np
import pytest

from ..cinegraph import random_path
from ..cinegraph.node_types import PersonNode, WorkNode


def people(ids):
    return [PersonNode(i) for i in ids]


def test_select_random_nodes_is_repeatable_whatever_the_order():
    nodes = people([0, 1, "asdf", "42", 42])
    shuffled = list(reversed(nodes))
    r0 = np.random.RandomState(42)
    r1 = np.random.RandomState(42)
    for _ in range(100):
        a = random_path.select_random_nodes(nodes, size=2, r=r0)
        b = random_path.select_random_nodes(shuffled, size=2, r=r1)
        assert list(a) == list(b)


def test_select_random_nodes_without_replacement():
    nodes = people("abc")
    r = np.random.RandomState(0)
    for _ in range(20):
        chosen = random_path.select_random_nodes(nodes, size=3, r=r)
        assert set(chosen) == set(nodes)


def test_make_people_subgraph(small_graph):
    sub = random_path.make_people_subgraph(small_graph, people("cd"))
    assert set(sub.nodes) == {*people("cd"), WorkNode(1), WorkNode(3)}
    assert set(map(frozenset, sub.edges)) == {
        frozenset((PersonNode("c"), WorkNode(1))),
        frozenset((PersonNode("d"), WorkNode(3))),
    }


def test_make_path_from_starting_node(small_graph):
    # d is the only person two films away from c.
    start, end = random_path.make_path_from_starting_node(
        small_graph, PersonNode("c"), people("abde"), 2, np.random.RandomState(0)
    )
    assert (start, end) == (PersonNode("c"), PersonNode("d"))


def test_make_path_from_starting_node_one_film_away(small_graph):
    r = np.random.RandomState(0)
    ends = {
        random_path.make_path_from_starting_node(
            small_graph, PersonNode("c"), people("abde"), 1, r
        )[1]
        for _ in range(50)
    }
    assert ends == set(people("ab"))


def test_make_path_from_starting_node_fail(small_graph):
    with pytest.raises(random_path.CandidateNotFoundException):
        random_path.make_path_from_starting_node(
            small_graph, PersonNode("e"), people("abcd"), 1, np.random.RandomState(0)
        )


def test_make_path_by_iteration(small_graph):
    r = np.random.RandomState(0)
    for _ in range(20):
        start, end = random_path.make_path_by_iteration(
            small_graph, people("cde"), 2, r
        )
        assert {start, end} == set(people("cd"))


def test_make_path_by_iteration_fail(small_graph):
    with pytest.raises(random_path.GameNotFoundException):
        random_path.make_path_by_iteration(
            small_graph, people("e"), 1, np.random.RandomState(0), max_iter=5
        )


def test_path_maker_with_candidates(small_graph):
    maker = random_path.PathMaker(small_graph, people("acd"))
    assert maker.candidates == set(people("acd"))
    assert PersonNode("b") not in maker.g.nodes
    start, end = maker.make_game(2, np.random.RandomState(0))
    assert {start, end} == set(people("cd"))


def test_path_maker_without_candidates(small_graph):
    maker = random_path.PathMaker(small_graph)
    assert maker.candidates == set(people("abcde"))
    assert maker.g is small_graph
    start, end = maker.make_game(1, np.random.RandomState(0))
    assert end in small_graph.nodes and start != end
