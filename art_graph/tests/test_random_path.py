import os
import subprocess
import sys

import networkx as nx
import numpy as np
import pytest

from ..graph import random_path
from ..graph.node_types import PersonNode, WorkNode


def people(ids):
    return [PersonNode(i) for i in ids]


def test_select_random_nodes_is_repeatable_whatever_the_order():
    nodes = people([0, 1, "asdf", "42", 42])
    shuffled = list(reversed(nodes))
    rng0 = np.random.default_rng(42)
    rng1 = np.random.default_rng(42)
    for _ in range(100):
        a = random_path.select_random_nodes(nodes, size=2, rng=rng0)
        b = random_path.select_random_nodes(shuffled, size=2, rng=rng1)
        assert a == b


def test_select_random_nodes_without_replacement():
    nodes = people("abc")
    rng = np.random.default_rng(0)
    for _ in range(20):
        chosen = random_path.select_random_nodes(nodes, size=3, rng=rng)
        assert set(chosen) == set(nodes)


def test_make_people_subgraph(small_graph):
    sub = random_path.make_people_subgraph(small_graph, people("cd"))
    assert set(sub.nodes) == {*people("cd"), WorkNode("1"), WorkNode("3")}
    assert set(map(frozenset, sub.edges)) == {
        frozenset((PersonNode("c"), WorkNode("1"))),
        frozenset((PersonNode("d"), WorkNode("3"))),
    }


def test_make_path_from_starting_node(small_graph):
    # d is the only person two films away from c, through a.
    path = random_path.make_path_from_starting_node(
        small_graph,
        PersonNode("c"),
        people("abde"),
        distance=2,
        rng=np.random.default_rng(0),
    )
    assert path == [
        PersonNode("c"),
        WorkNode("1"),
        PersonNode("a"),
        WorkNode("3"),
        PersonNode("d"),
    ]


def test_make_path_from_starting_node_one_film_away(small_graph):
    rng = np.random.default_rng(0)
    paths = {
        tuple(
            random_path.make_path_from_starting_node(
                small_graph, PersonNode("c"), people("abde"), distance=1, rng=rng
            )
        )
        for _ in range(50)
    }
    assert paths == {
        (PersonNode("c"), WorkNode("1"), PersonNode("a")),
        (PersonNode("c"), WorkNode("1"), PersonNode("b")),
    }


def test_make_path_from_starting_node_fail(small_graph):
    with pytest.raises(random_path.PathNotFoundException):
        random_path.make_path_from_starting_node(
            small_graph,
            PersonNode("e"),
            people("abcd"),
            distance=1,
            rng=np.random.default_rng(0),
        )


def test_make_path_by_iteration(small_graph):
    rng = np.random.default_rng(0)
    for _ in range(20):
        path = random_path.make_path_by_iteration(
            small_graph, people("cde"), distance=2, rng=rng
        )
        assert {path[0], path[-1]} == set(people("cd"))
        assert len(path) == 5


def test_make_path_by_iteration_fail(small_graph):
    with pytest.raises(random_path.PathNotFoundException):
        random_path.make_path_by_iteration(
            small_graph,
            people("e"),
            distance=1,
            rng=np.random.default_rng(0),
            max_iter=5,
        )


_PATH_IN_A_FRESH_PROCESS = """
import networkx as nx
import numpy as np
from art_graph.graph import random_path
from art_graph.graph.node_types import PersonNode, WorkNode

g = nx.Graph()
for work in range(20):
    for person in range(work, work + 3):
        g.add_edge(WorkNode(f"w{work}"), PersonNode(f"p{person}"))
candidates = {PersonNode(f"p{person}") for person in range(23)}
print(random_path.make_path_by_iteration(
    g, candidates, distance=2, rng=np.random.default_rng(0)
))
"""


def test_make_path_by_iteration_does_not_depend_on_the_hash_seed():
    paths = set()
    for seed in ("0", "1", "2", "3"):
        result = subprocess.run(
            [sys.executable, "-c", _PATH_IN_A_FRESH_PROCESS],
            capture_output=True,
            text=True,
            check=True,
            env={**os.environ, "PYTHONHASHSEED": seed},
        )
        paths.add(result.stdout)
    assert len(paths) == 1


def test_path_maker_with_candidates(small_graph):
    maker = random_path.PathMaker(small_graph, people("acd"))
    assert maker.candidates == set(people("acd"))
    assert PersonNode("b") not in maker.g.nodes
    path = maker.make_path(2, rng=np.random.default_rng(0))
    assert {path[0], path[-1]} == set(people("cd"))
    assert all(node in maker.g for node in path)


def test_path_maker_without_candidates(small_graph):
    maker = random_path.PathMaker(small_graph)
    assert maker.candidates == set(people("abcde"))
    assert maker.g is small_graph
    path = maker.make_path(1, rng=np.random.default_rng(0))
    assert len(path) == 3 and path[0] != path[-1]


def test_path_maker_path_is_a_shortest_path(small_graph):
    maker = random_path.PathMaker(small_graph)
    rng = np.random.default_rng(0)
    for _ in range(20):
        path = maker.make_path(2, rng=rng)
        assert len(path) == 5
        assert nx.shortest_path_length(maker.g, path[0], path[-1]) == 4
        assert all(maker.g.has_edge(u, v) for u, v in nx.utils.pairwise(path))
