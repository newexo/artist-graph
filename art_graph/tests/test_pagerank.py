import math

import networkx as nx
import pytest

from ..graph import weighting
from ..graph.node_types import PersonNode, ProfessionalNode, WorkNode
from ..graph.pagerank import NotConverged, pagerank


def uniform_matrix(g: nx.Graph) -> weighting.WeightMatrix:
    return weighting.weight_matrix(
        g, persons=weighting.uniform, works=weighting.uniform
    )


def networkx_pagerank(g: nx.Graph, **kwargs) -> dict:
    return nx.pagerank(g, tol=1e-15, max_iter=100_000, **kwargs)


def assert_same_ranks(expected: dict, actual: dict) -> None:
    assert set(actual) == set(expected)
    for node, rank in expected.items():
        assert actual[node] == pytest.approx(rank, abs=1e-10)


@pytest.fixture
def star_beside_a_chain() -> nx.Graph:
    """A work with five persons, beside a chain of works and persons."""
    g = nx.Graph()
    for person in "abcde":
        g.add_edge(WorkNode("star"), PersonNode(person))
    chain = [WorkNode("1"), PersonNode("p"), WorkNode("2"), PersonNode("q")]
    nx.add_path(g, chain + [WorkNode("3"), PersonNode("r")])
    return g


@pytest.mark.parametrize("graph", ["small_graph", "star_beside_a_chain"])
def test_uniform_pagerank_is_networkx_pagerank(request, graph):
    g = request.getfixturevalue(graph)
    result = pagerank(uniform_matrix(g))
    assert_same_ranks(networkx_pagerank(g), result.ranks)


def test_ranks_sum_to_1(small_graph):
    result = pagerank(uniform_matrix(small_graph))
    assert sum(result.ranks.values()) == pytest.approx(1.0, abs=1e-12)


def test_rows_are_normalized_whatever_their_scores(small_graph):
    def by_id(g: nx.Graph, node: ProfessionalNode) -> dict[ProfessionalNode, float]:
        return {n: 1.0 + sum(map(ord, n.id)) for n in g[node]}

    w = weighting.weight_matrix(small_graph, persons=by_id, works=weighting.uniform)
    directed = nx.DiGraph()
    directed.add_nodes_from(w.nodes)
    rows, cols = w.matrix.nonzero()
    for i, j in zip(rows, cols):
        directed.add_edge(w.nodes[i], w.nodes[j], score=w.matrix[i, j])
    expected = networkx_pagerank(directed, weight="score")
    assert_same_ranks(expected, pagerank(w).ranks)


def test_an_isolated_node_is_dangling_as_in_networkx(small_graph):
    small_graph.add_node(PersonNode("alone"))
    result = pagerank(uniform_matrix(small_graph))
    assert_same_ranks(networkx_pagerank(small_graph), result.ranks)


def test_a_node_whose_rule_scores_nothing_is_dangling(small_graph):
    def nothing_from_e(g, node):
        return {} if node == PersonNode("e") else weighting.uniform(g, node)

    w = weighting.weight_matrix(
        small_graph, persons=nothing_from_e, works=weighting.uniform
    )
    directed = nx.DiGraph(small_graph)
    directed.remove_edge(PersonNode("e"), WorkNode("4"))
    assert_same_ranks(networkx_pagerank(directed), pagerank(w).ranks)


def test_damping_is_a_parameter(small_graph):
    result = pagerank(uniform_matrix(small_graph), damping=0.5)
    assert_same_ranks(networkx_pagerank(small_graph, alpha=0.5), result.ranks)


def test_the_result_reports_iterations_and_final_change(small_graph):
    result = pagerank(uniform_matrix(small_graph), tolerance=1e-12)
    assert result.iterations > 1
    assert result.change < 1e-12


def test_not_converging_raises(small_graph):
    with pytest.raises(NotConverged, match="2 iterations"):
        pagerank(uniform_matrix(small_graph), max_iterations=2)


def test_an_empty_graph_has_no_ranks():
    assert pagerank(uniform_matrix(nx.Graph())).ranks == {}


def rating(g: nx.Graph, u: ProfessionalNode, v: ProfessionalNode) -> float:
    """A weight that depends only on the work, like the 2021 rating weight."""
    work = v if u.is_person else u
    return g.nodes[work]["rating"] / 10.0


def billing(g: nx.Graph, u: ProfessionalNode, v: ProfessionalNode) -> float:
    """A weight that depends on the credit, like the 2021 credit order weight."""
    position = g.edges[u, v]["jobs"][0]["position"]
    return math.tanh((1 - position) / 3) + 1


@pytest.mark.parametrize("weight", [rating, billing])
def test_the_same_edge_score_from_both_sides_is_networkx_weighted_pagerank(
    small_graph, weight
):
    for work, value in zip("1234", [8.1, 5.0, 6.6, 9.3]):
        small_graph.nodes[WorkNode(work)]["rating"] = value
    for u, v in small_graph.edges:
        small_graph.edges[u, v]["w"] = weight(small_graph, u, v)
    rule = weighting.by_edge(weight)
    w = weighting.weight_matrix(small_graph, persons=rule, works=rule)
    expected = networkx_pagerank(small_graph, weight="w")
    assert_same_ranks(expected, pagerank(w).ranks)
    assert expected != networkx_pagerank(small_graph)
