import networkx as nx

from ..cinema import ACTING, DIRECTING, FILM, WRITING
from ..graph import grapher
from ..graph.node_types import PersonNode, ProfessionalNode, WorkNode
from ..records import Credit, Job, Person, Work

SELLERS = Person(id="nm0000634", name="Peter Sellers")
KUBRICK = Person(id="nm0000040", name="Stanley Kubrick", image="kubrick.jpg")
STRANGELOVE = Work(
    id="tt0057012",
    title="Dr. Strangelove",
    kind=FILM,
    year=1964,
    rating=8.4,
    votes=550000,
)


def test_add_credit_adds_the_person_and_the_work_with_their_fields():
    g = nx.Graph()
    grapher.add_credit(g, Credit(person=KUBRICK, work=STRANGELOVE, jobs=()))
    assert g.nodes[PersonNode("nm0000040")] == {
        "name": "Stanley Kubrick",
        "image": "kubrick.jpg",
    }
    assert g.nodes[WorkNode("tt0057012")] == {
        "title": "Dr. Strangelove",
        "kind": FILM,
        "year": 1964,
        "image": None,
        "rating": 8.4,
        "votes": 550000,
    }


def test_add_credit_stores_jobs_as_plain_values():
    g = nx.Graph()
    jobs = (Job(name=ACTING, position=1, characters=("Mandrake", "Muffley")),)
    grapher.add_credit(g, Credit(person=SELLERS, work=STRANGELOVE, jobs=jobs))
    edge = g.edges[PersonNode("nm0000634"), WorkNode("tt0057012")]
    assert edge == {
        "jobs": [{"name": ACTING, "position": 1, "characters": ["Mandrake", "Muffley"]}]
    }


def test_adding_a_credit_twice_merges_its_jobs_on_one_edge():
    g = nx.Graph()
    first = (Job(name=DIRECTING, position=1),)
    second = (Job(name=WRITING, position=2), Job(name=DIRECTING))
    grapher.add_credit(g, Credit(person=KUBRICK, work=STRANGELOVE, jobs=first))
    grapher.add_credit(g, Credit(person=KUBRICK, work=STRANGELOVE, jobs=second))
    assert g.number_of_edges() == 1
    assert grapher.credit(g, person="nm0000040", work="tt0057012").jobs == (
        Job(name=DIRECTING, position=1),
        Job(name=WRITING, position=2),
    )


def test_credit_reads_an_edge_back_as_the_record_added():
    g = nx.Graph()
    added = Credit(
        person=SELLERS,
        work=STRANGELOVE,
        jobs=(Job(name=ACTING, position=1, characters=("Mandrake",)),),
    )
    grapher.add_credit(g, added)
    assert grapher.credit(g, person="nm0000634", work="tt0057012") == added


def test_a_person_and_a_work_may_share_an_id():
    g = nx.Graph()
    grapher.add_credit(
        g,
        Credit(
            person=Person(id="1", name="Ada"),
            work=Work(id="1", title="One", kind=FILM),
            jobs=(Job(name=ACTING),),
        ),
    )
    assert set(g.nodes) == {PersonNode("1"), WorkNode("1")}


def test_professional_node_in_graph():
    g = nx.Graph()
    g.add_node(ProfessionalNode(42, True))
    g.add_node(ProfessionalNode(42, False))
    g.add_node(ProfessionalNode(48, False))
    assert ProfessionalNode(42, True) in g.nodes
    assert ProfessionalNode(42, False) in g.nodes
    assert ProfessionalNode(48, False) in g.nodes
    assert ProfessionalNode(0, True) not in g.nodes
