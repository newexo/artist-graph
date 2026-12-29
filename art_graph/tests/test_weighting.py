import math
from collections.abc import Mapping

import networkx as nx
import numpy as np
import pytest

from ..cinema import ACTING, DIRECTING, FILM
from ..graph import weighting
from ..graph.grapher import add_credit
from ..graph.node_types import PersonNode, ProfessionalNode, WorkNode
from ..records import Credit, Job, Person, Work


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


def film_with(*jobs_by_person: tuple[str, tuple[Job, ...]]) -> nx.Graph:
    g = nx.Graph()
    film = Work(id="f", title="Film", kind=FILM)
    for person, jobs in jobs_by_person:
        add_credit(
            g, Credit(person=Person(id=person, name=person), work=film, jobs=jobs)
        )
    return g


def test_billing_decays_by_acting_position():
    g = film_with(
        ("a", (Job(name=ACTING, position=1),)),
        ("b", (Job(name=ACTING, position=2),)),
        ("c", (Job(name=ACTING, position=4),)),
    )
    scores = weighting.billing()(g, WorkNode("f"))
    assert scores[PersonNode("a")] == pytest.approx(1.0)
    assert scores[PersonNode("b")] == pytest.approx(
        math.exp(weighting.murdock_exponent)
    )
    assert scores[PersonNode("c")] == pytest.approx(
        math.exp(3 * weighting.murdock_exponent)
    )


def test_billing_normalized_is_the_murdock_decay():
    g = film_with(
        *((p, (Job(name=ACTING, position=i),)) for i, p in enumerate("abcd", 1))
    )
    scores = weighting.billing()(g, WorkNode("f"))
    total = sum(scores.values())
    shares = [scores[PersonNode(p)] / total for p in "abcd"]
    assert shares == pytest.approx(list(weighting.normalized_exponential_decay(4)))


def test_billing_takes_an_exponent():
    g = film_with(("a", (Job(name=ACTING, position=2),)))
    scores = weighting.billing(exponent=-1.0)(g, WorkNode("f"))
    assert scores[PersonNode("a")] == pytest.approx(math.exp(-1.0))


def test_billing_scores_0_without_an_acting_position():
    g = film_with(
        ("star", (Job(name=ACTING, position=1),)),
        ("director", (Job(name=DIRECTING, position=1),)),
        ("extra", (Job(name=ACTING),)),
    )
    scores = weighting.billing()(g, WorkNode("f"))
    assert scores[PersonNode("director")] == 0.0
    assert scores[PersonNode("extra")] == 0.0


def test_billing_reads_acting_among_other_jobs():
    g = film_with(
        ("auteur", (Job(name=DIRECTING, position=1), Job(name=ACTING, position=3))),
    )
    scores = weighting.billing()(g, WorkNode("f"))
    assert scores[PersonNode("auteur")] == pytest.approx(
        math.exp(2 * weighting.murdock_exponent)
    )


def test_by_work_scores_each_work_by_its_attributes():
    g = nx.Graph()
    for work, rating in [("w1", 8.0), ("w2", 5.5)]:
        add_credit(
            g,
            Credit(
                person=Person(id="p", name="P"),
                work=Work(id=work, title=work, kind=FILM, rating=rating, votes=10),
                jobs=(Job(name=ACTING, position=1),),
            ),
        )
    seen = []

    def by_rating(attributes: Mapping[str, object]) -> float:
        seen.append(attributes)
        return attributes["rating"] / 10

    assert weighting.by_work(by_rating)(g, PersonNode("p")) == {
        WorkNode("w1"): pytest.approx(0.8),
        WorkNode("w2"): pytest.approx(0.55),
    }
    assert {a["title"] for a in seen} == {"w1", "w2"}


def test_normalized_exponential_decay():
    actual = weighting.normalized_exponential_decay(4)
    expected = np.array([0.56285534, 0.26060938, 0.12066555, 0.05586973])
    assert np.allclose(expected, actual)


def test_normalized_exponential_decay_takes_an_exponent():
    actual = weighting.normalized_exponential_decay(3, exponent=-1.0)
    expected = np.exp([0.0, -1.0, -2.0])
    assert np.allclose(expected / expected.sum(), actual)
