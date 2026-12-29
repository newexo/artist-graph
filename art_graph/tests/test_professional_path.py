import networkx as nx

from ..cinema import ACTING, DIRECTING, FILM, TV_EPISODE
from ..graph import grapher
from ..graph.node_types import PersonNode, WorkNode
from ..graph.professional_path import scoped
from ..records import Credit, Job, Person, Work

ADA = Person(id="p1", name="Ada")
BO = Person(id="p2", name="Bo")
FEATURE = Work(id="w1", title="Feature", kind=FILM)
EPISODE = Work(id="w2", title="Episode", kind=TV_EPISODE)


def graph(*credits: Credit) -> nx.Graph:
    g = nx.Graph()
    for c in credits:
        grapher.add_credit(g, c)
    return g


def edges(g: nx.Graph) -> set[frozenset]:
    return {frozenset(e) for e in g.edges}


def test_scoped_keeps_credits_with_a_job_in_scope_on_works_of_a_kind_in_scope():
    g = graph(
        Credit(person=ADA, work=FEATURE, jobs=(Job(name=ACTING),)),
        Credit(person=BO, work=FEATURE, jobs=(Job(name=DIRECTING),)),
        Credit(person=ADA, work=EPISODE, jobs=(Job(name=ACTING),)),
    )
    sub = scoped(g, kinds={FILM}, jobs={ACTING})
    assert edges(sub) == {frozenset((PersonNode("p1"), WorkNode("w1")))}
    assert set(sub.nodes) == {PersonNode("p1"), WorkNode("w1")}


def test_scoped_keeps_a_credit_if_any_of_its_jobs_is_in_scope():
    jobs = (Job(name=DIRECTING), Job(name=ACTING))
    g = graph(Credit(person=ADA, work=FEATURE, jobs=jobs))
    assert scoped(g, kinds={FILM}, jobs={ACTING}).number_of_edges() == 1


def test_scoped_keeps_the_node_attributes():
    g = graph(Credit(person=ADA, work=FEATURE, jobs=(Job(name=ACTING),)))
    sub = scoped(g, kinds={FILM}, jobs={ACTING})
    assert sub.nodes[PersonNode("p1")] == {"name": "Ada", "image": None}


def test_scoped_finds_the_work_whichever_way_the_edge_was_added():
    g = nx.Graph()
    g.add_node(WorkNode("w1"), kind=FILM)
    g.add_node(PersonNode("p1"))
    g.add_edge(WorkNode("w1"), PersonNode("p1"), jobs=[{"name": ACTING}])
    assert scoped(g, kinds={FILM}, jobs={ACTING}).number_of_edges() == 1
