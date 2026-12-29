import numpy as np
import pytest

from ..graph import fame
from ..graph.node_types import PersonNode, WorkNode


def test_normalized_exponential_decay():
    actual = fame.normalized_exponential_decay(4)
    expected = np.array([0.56285534, 0.26060938, 0.12066555, 0.05586973])
    assert np.allclose(expected, actual)


def test_get_people(small_graph):
    assert set(fame.get_people(small_graph)) == {PersonNode(p) for p in "abcde"}


def test_get_works(small_graph):
    assert set(fame.get_works(small_graph)) == {WorkNode(w) for w in "1234"}


def test_fame_by_number_of_works(small_graph):
    people_degree = fame.fame_by_number_of_works(small_graph)
    assert people_degree[:2] == [(PersonNode("a"), 3), (PersonNode("b"), 2)]
    assert set(people_degree[2:]) == {
        (PersonNode("c"), 1),
        (PersonNode("d"), 1),
        (PersonNode("e"), 1),
    }


def test_fame_by_number_of_works_of_chosen_people(small_graph):
    people = [PersonNode("d"), PersonNode("b")]
    actual = fame.fame_by_number_of_works(small_graph, people)
    assert actual == [(PersonNode("b"), 2), (PersonNode("d"), 1)]


def test_fame_by_pagerank(small_graph):
    people_rank, pagerank = fame.fame_by_pagerank(small_graph)
    assert set(pagerank) == set(small_graph.nodes)
    assert sum(pagerank.values()) == pytest.approx(1)
    assert {p for p, _ in people_rank} == set(fame.get_people(small_graph))
    assert people_rank[0][0] == PersonNode("a")
    for person, rank in people_rank:
        assert rank == pagerank[person]
    ranks = [r for _, r in people_rank]
    assert ranks == sorted(ranks, reverse=True)


def test_fame_by_pagerank_uses_given_pagerank(small_graph):
    people = [PersonNode("a"), PersonNode("e")]
    given = {PersonNode("a"): 0.1, PersonNode("e"): 0.7}
    people_rank, pagerank = fame.fame_by_pagerank(small_graph, people, given)
    assert people_rank == [(PersonNode("e"), 0.7), (PersonNode("a"), 0.1)]
    assert pagerank is given


def test_works_by_pagerank(small_graph):
    works_rank, pagerank = fame.works_by_pagerank(small_graph)
    assert {w for w, _ in works_rank} == set(fame.get_works(small_graph))
    assert works_rank[0][0] == WorkNode("1")
    ranks = [r for _, r in works_rank]
    assert ranks == sorted(ranks, reverse=True)


def test_neighbor_features(small_graph):
    features = {PersonNode("a"): 10, PersonNode("b"): None, PersonNode("c"): 30}
    actual = fame.neighbor_features(small_graph, WorkNode("1"), features.get)
    assert actual == {PersonNode("a"): 10, PersonNode("c"): 30}


def test_weight_zero(small_graph):
    fame.weight_zero(small_graph)
    assert all(w == 0 for _, _, w in small_graph.edges(data="weight"))


def test_weight_by_order(small_graph):
    def sort_by_id(nodes):
        nodes.sort(key=lambda node: node.id)

    fame.weight_by_order(small_graph, [WorkNode("1")], sort_by_id)
    expected = fame.normalized_exponential_decay(3)
    actual = [
        small_graph.edges[(WorkNode("1"), PersonNode(p))]["weight"] for p in "abc"
    ]
    assert np.allclose(expected, actual)


def test_weight_by_order_takes_an_exponent_and_a_weight_name(small_graph):
    def sort_by_id(nodes):
        nodes.sort(key=lambda node: node.id)

    fame.weight_by_order(
        small_graph, [WorkNode("1")], sort_by_id, exponent=-1.0, weight="billing"
    )
    expected = fame.normalized_exponential_decay(3, exponent=-1.0)
    edges = [small_graph.edges[(WorkNode("1"), PersonNode(p))] for p in "abc"]
    assert np.allclose(expected, [e["billing"] for e in edges])
    assert all("weight" not in e for e in edges)


def test_weight_by_feature_order(small_graph):
    rank = {PersonNode("a"): 1, PersonNode("b"): 3, PersonNode("c"): 2}
    fame.weight_by_feature_order(small_graph, [WorkNode("1")], rank.get)
    expected = fame.normalized_exponential_decay(3)
    actual = [
        small_graph.edges[(WorkNode("1"), PersonNode(p))]["weight"] for p in "bca"
    ]
    assert np.allclose(expected, actual)


def test_person_work():
    p, w = PersonNode("a"), WorkNode("1")
    assert fame.person_work((p, w)) == (p, w)
    assert fame.person_work((w, p)) == (p, w)


def test_weight_by_function(small_graph):
    fame.weight_by_function(small_graph, lambda p, w: int(w.id) * 10 + ord(p.id))
    for u, v, weight in small_graph.edges(data="weight"):
        p, w = fame.person_work((u, v))
        assert weight == int(w.id) * 10 + ord(p.id)


def billed(g, work, order):
    """Record each person's billing position on their edge to work."""
    for position, person in enumerate(order):
        g.edges[(WorkNode(work), PersonNode(person))]["order"] = position


def by_order(edge):
    return edge["order"]


def test_weight_by_edge_order_follows_billing(small_graph):
    billed(small_graph, "1", "bca")
    fame.weight_by_edge_order(small_graph, by_order, nodes=[WorkNode("1")])
    expected = fame.normalized_exponential_decay(3)
    actual = [
        small_graph.edges[(WorkNode("1"), PersonNode(p))]["weight"] for p in "bca"
    ]
    assert np.allclose(expected, actual)


def test_weight_by_edge_order_weights_every_work_by_default(small_graph):
    for work, order in [("1", "abc"), ("2", "ba"), ("3", "da"), ("4", "e")]:
        billed(small_graph, work, order)
    fame.weight_by_edge_order(small_graph, by_order)
    for work in fame.get_works(small_graph):
        weights = [small_graph.edges[(work, p)]["weight"] for p in small_graph[work]]
        assert sum(weights) == pytest.approx(1.0)
    assert (
        small_graph.edges[(WorkNode("2"), PersonNode("b"))]["weight"]
        > (small_graph.edges[(WorkNode("2"), PersonNode("a"))]["weight"])
    )


def test_weight_by_edge_order_takes_an_exponent_and_a_weight_name(small_graph):
    billed(small_graph, "1", "abc")
    fame.weight_by_edge_order(
        small_graph, by_order, nodes=[WorkNode("1")], exponent=-1.0, weight="billing"
    )
    expected = fame.normalized_exponential_decay(3, exponent=-1.0)
    edges = [small_graph.edges[(WorkNode("1"), PersonNode(p))] for p in "abc"]
    assert np.allclose(expected, [e["billing"] for e in edges])
    assert all("weight" not in e for e in edges)


def test_weight_by_edge_order_refuses_an_edge_without_an_order(small_graph):
    billed(small_graph, "1", "ab")
    with pytest.raises(KeyError):
        fame.weight_by_edge_order(small_graph, by_order, nodes=[WorkNode("1")])
