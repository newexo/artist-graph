import networkx as nx
import pytest

from ..graph import weighting
from ..graph.node_types import PersonNode, ProfessionalNode, WorkNode


def constant(value: float) -> weighting.Rule:
    def rule(g: nx.Graph, node: ProfessionalNode) -> dict[ProfessionalNode, float]:
        return {neighbor: value for neighbor in g[node]}

    return rule


def entry(w: weighting.WeightMatrix, u: ProfessionalNode, v: ProfessionalNode):
    return w.matrix[w.nodes.index(u), w.nodes.index(v)]


def test_uniform_scores_each_neighbor_1(small_graph):
    assert weighting.uniform(small_graph, WorkNode("1")) == {
        PersonNode("a"): 1.0,
        PersonNode("b"): 1.0,
        PersonNode("c"): 1.0,
    }


def test_nodes_are_works_then_persons_sorted_by_id():
    g = nx.Graph()
    g.add_edge(PersonNode("b"), WorkNode("2"))
    g.add_edge(PersonNode("a"), WorkNode("1"))
    w = weighting.weight_matrix(g, persons=weighting.uniform, works=weighting.uniform)
    assert w.nodes == (WorkNode("1"), WorkNode("2"), PersonNode("a"), PersonNode("b"))


def test_the_matrix_holds_each_rule_score_in_its_node_row(small_graph):
    w = weighting.weight_matrix(small_graph, persons=constant(2.0), works=constant(3.0))
    assert w.matrix.shape == (len(small_graph), len(small_graph))
    assert entry(w, PersonNode("a"), WorkNode("1")) == 2.0
    assert entry(w, WorkNode("1"), PersonNode("a")) == 3.0
    assert w.matrix.nnz == 2 * small_graph.number_of_edges()


def test_a_rule_need_not_score_every_neighbor(small_graph):
    def first_only(g, node):
        return {min(g[node], key=lambda n: n.id): 1.0}

    w = weighting.weight_matrix(small_graph, persons=first_only, works=constant(1.0))
    assert entry(w, PersonNode("a"), WorkNode("1")) == 1.0
    assert entry(w, PersonNode("a"), WorkNode("2")) == 0.0


def test_an_isolated_node_has_an_empty_row():
    g = nx.Graph()
    g.add_node(PersonNode("alone"))
    w = weighting.weight_matrix(g, persons=weighting.uniform, works=weighting.uniform)
    assert w.nodes == (PersonNode("alone"),)
    assert w.matrix.nnz == 0


def test_a_negative_score_is_refused(small_graph):
    with pytest.raises(ValueError, match="negative"):
        weighting.weight_matrix(
            small_graph, persons=constant(-1.0), works=constant(1.0)
        )


def test_a_score_for_a_node_that_is_not_a_neighbor_is_refused(small_graph):
    def elsewhere(g, node):
        return {PersonNode("e"): 1.0}

    with pytest.raises(ValueError, match="not a neighbor"):
        weighting.weight_matrix(small_graph, persons=constant(1.0), works=elsewhere)


def test_by_edge_scores_each_neighbor_with_the_function(small_graph):
    def score(g: nx.Graph, node: ProfessionalNode, neighbor: ProfessionalNode):
        return float(len(g[neighbor]))

    rule = weighting.by_edge(score)
    assert rule(small_graph, PersonNode("a")) == {
        WorkNode("1"): 3.0,
        WorkNode("2"): 2.0,
        WorkNode("3"): 2.0,
    }


def test_by_edge_tells_the_function_which_way_the_step_goes(small_graph):
    steps = []

    def score(g: nx.Graph, node: ProfessionalNode, neighbor: ProfessionalNode):
        steps.append((node, neighbor))
        return 1.0

    weighting.by_edge(score)(small_graph, WorkNode("4"))
    assert steps == [(WorkNode("4"), PersonNode("e"))]
