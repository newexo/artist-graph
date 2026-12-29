from ..graph import fame
from ..graph.node_types import PersonNode, WorkNode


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
