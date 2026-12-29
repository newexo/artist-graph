import json
import os
import stat
import math

import networkx as nx
import numpy as np
import pytest

from ..graph import grapher, graph_io
from ..graph.node_types import PersonNode, WorkNode


def round_trip(g):
    return graph_io.from_lines(list(graph_io.to_lines(g)))


def assert_same_graph(expected, actual):
    assert type(actual) is nx.Graph
    assert list(actual.nodes(data=True)) == list(expected.nodes(data=True))
    assert {frozenset(e) for e in actual.edges} == {
        frozenset(e) for e in expected.edges
    }
    for u, v, data in expected.edges(data=True):
        assert actual.edges[u, v] == data
    assert actual.graph == expected.graph


def header(**overrides):
    return json.dumps({"format": "art-graph", "version": 1, "graph": {}, **overrides})


def test_round_trip_of_a_plain_graph(small_graph):
    assert_same_graph(small_graph, round_trip(small_graph))


def test_round_trip_keeps_node_classes(small_graph):
    g = round_trip(small_graph)
    assert {type(n) for n in g} == {PersonNode, WorkNode}


def test_a_person_and_a_work_may_share_an_id():
    g = nx.Graph()
    g.add_edge(PersonNode(1), WorkNode(1))
    h = round_trip(g)
    assert set(h.nodes) == {PersonNode(1), WorkNode(1)}
    assert h.has_edge(PersonNode(1), WorkNode(1))


def test_ids_keep_their_type():
    g = nx.Graph()
    g.add_edge(PersonNode("Q42"), WorkNode(101))
    h = round_trip(g)
    assert {type(n.id) for n in h} == {str, int}
    assert PersonNode("Q42") in h


def test_attributes_round_trip():
    g = nx.Graph(name="tiny")
    ada, first, second = PersonNode(1), WorkNode(101), WorkNode(102)
    g.add_node(
        ada,
        name="Ada Lark",
        birth=None,
        professions={"actor", "soundtrack"},
        known={first, second},
        weights=[0.5, 1.5],
    )
    g.add_node(first, title="First Film", rating=6.9, adult=False)
    g.add_node(second, title="Second Film")
    g.add_edge(ada, first, ordering=1, contributions={"actor": {"job": None}})
    g.add_edge(ada, second, ordering=2)
    assert_same_graph(g, round_trip(g))


def test_numpy_scalars_become_python_numbers():
    g = nx.Graph()
    g.add_node(WorkNode(1), votes=np.int64(1000), rating=np.float64(6.9))
    attrs = round_trip(g).nodes[WorkNode(1)]
    assert attrs == {"votes": 1000, "rating": 6.9}
    assert type(attrs["votes"]) is int


def test_layout_is_a_header_then_nodes_then_edges():
    g = nx.Graph(name="tiny")
    g.add_node(PersonNode(1), professions={"writer", "actor", "director"})
    g.add_edge(PersonNode(1), WorkNode(7), ordering=1)
    lines = [json.loads(line) for line in graph_io.to_lines(g)]
    assert lines == [
        {"format": "art-graph", "version": 2, "graph": {"name": "tiny"}},
        {
            "node": ["person", 1],
            "attributes": {"professions": {"$set": ["actor", "director", "writer"]}},
        },
        {"node": ["work", 7], "attributes": {}},
        {"edge": [["person", 1], ["work", 7]], "attributes": {"ordering": 1}},
    ]
    assert graph_io.FORMAT_VERSION == 2


def version_1_edge(**attributes):
    return [
        header(version=1),
        json.dumps({"node": ["person", "p1"], "attributes": {}}),
        json.dumps({"node": ["work", "w1"], "attributes": {}}),
        json.dumps(
            {"edge": [["person", "p1"], ["work", "w1"]], "attributes": attributes}
        ),
    ]


def test_version_1_job_sets_load_as_jobs_without_positions():
    g = graph_io.from_lines(version_1_edge(job={"$set": ["actor", "director"]}))
    assert g.edges[PersonNode("p1"), WorkNode("w1")] == {
        "jobs": [
            {"name": "actor", "position": None, "characters": []},
            {"name": "director", "position": None, "characters": []},
        ]
    }


def test_version_1_empty_job_sets_load_as_no_jobs():
    g = graph_io.from_lines(version_1_edge(job={"$set": []}))
    assert g.edges[PersonNode("p1"), WorkNode("w1")] == {"jobs": []}


def test_version_1_edges_without_job_sets_load_as_written():
    g = graph_io.from_lines(version_1_edge(ordering=1))
    assert g.edges[PersonNode("p1"), WorkNode("w1")] == {"ordering": 1}


def test_version_2_edges_load_as_written():
    lines = version_1_edge(job=["kept", "as", "written"])
    lines[0] = header(version=2)
    g = graph_io.from_lines(lines)
    assert g.edges[PersonNode("p1"), WorkNode("w1")] == {
        "job": ["kept", "as", "written"]
    }


def test_credits_round_trip(small_graph):
    g = round_trip(small_graph)
    assert grapher.credit(g, person="a", work="1") == grapher.credit(
        small_graph, person="a", work="1"
    )


def test_each_record_is_one_line(small_graph):
    lines = list(graph_io.to_lines(small_graph))
    assert len(lines) == 1 + len(small_graph) + small_graph.number_of_edges()
    assert all("\n" not in line for line in lines)


def test_same_graph_gives_the_same_lines():
    def build():
        g = nx.Graph()
        g.add_node(PersonNode(2), known={WorkNode(3), WorkNode(1), WorkNode(2)})
        g.add_edge(PersonNode(1), WorkNode(1))
        return g

    assert list(graph_io.to_lines(build())) == list(graph_io.to_lines(build()))


def test_from_lines_reads_a_single_pass_iterator(small_graph):
    lines = (line + "\n" for line in graph_io.to_lines(small_graph))
    assert_same_graph(small_graph, graph_io.from_lines(lines))


def test_from_lines_ignores_blank_lines(small_graph):
    lines = list(graph_io.to_lines(small_graph))
    assert_same_graph(small_graph, graph_io.from_lines(lines + ["", "\n"]))


def test_save_and_load(tmp_path, small_graph):
    path = tmp_path / "graph.jsonl"
    graph_io.save(small_graph, path)
    assert_same_graph(small_graph, graph_io.load(path))


def test_saved_file_is_the_lines(tmp_path, small_graph):
    path = tmp_path / "graph.jsonl"
    graph_io.save(small_graph, path)
    expected = "".join(line + "\n" for line in graph_io.to_lines(small_graph))
    assert path.read_text(encoding="utf-8") == expected


def test_save_of_an_empty_graph(tmp_path):
    path = tmp_path / "graph.jsonl"
    graph_io.save(nx.Graph(), path)
    assert len(graph_io.load(path)) == 0


def test_load_refuses_another_format():
    with pytest.raises(ValueError, match="format"):
        graph_io.from_lines([header(format="something-else")])


def test_load_refuses_a_newer_version():
    with pytest.raises(ValueError, match="version"):
        graph_io.from_lines([header(version=graph_io.FORMAT_VERSION + 1)])


def test_load_refuses_empty_input():
    with pytest.raises(ValueError, match="empty"):
        graph_io.from_lines([])


def test_load_refuses_an_edge_to_an_unlisted_node():
    edge = json.dumps({"edge": [["person", 1], ["work", 1]], "attributes": {}})
    node = json.dumps({"node": ["person", 1], "attributes": {}})
    with pytest.raises(ValueError, match="line 3"):
        graph_io.from_lines([header(), node, edge])


def test_load_refuses_a_line_that_is_neither_node_nor_edge():
    with pytest.raises(ValueError, match="line 2"):
        graph_io.from_lines([header(), json.dumps({"something": 1})])


@pytest.mark.parametrize("graph_class", [nx.DiGraph, nx.MultiGraph])
def test_only_undirected_simple_graphs(graph_class):
    with pytest.raises(TypeError):
        list(graph_io.to_lines(graph_class()))


def test_nodes_must_be_professional_nodes():
    with pytest.raises(TypeError):
        list(graph_io.to_lines(nx.path_graph(2)))


@pytest.mark.parametrize("node_id", [1.5, True, (1, 2)])
def test_ids_must_be_int_or_str(node_id):
    g = nx.Graph()
    g.add_node(PersonNode(node_id))
    with pytest.raises(TypeError):
        list(graph_io.to_lines(g))


@pytest.mark.parametrize(
    "value", [object(), {1: "x"}, {"$set": [1]}, b"bytes", complex(1, 1)]
)
def test_unsupported_attribute_values_raise(value):
    g = nx.Graph()
    g.add_node(PersonNode(1), value=value)
    with pytest.raises((TypeError, ValueError)):
        list(graph_io.to_lines(g))


@pytest.mark.parametrize("value", [math.nan, math.inf])
def test_nan_and_infinity_raise(value):
    g = nx.Graph()
    g.add_node(WorkNode(1), rating=value)
    with pytest.raises(ValueError):
        list(graph_io.to_lines(g))


def test_a_failed_save_leaves_no_file(tmp_path):
    g = nx.Graph()
    g.add_node(WorkNode(1), rating=math.nan)
    with pytest.raises(ValueError):
        graph_io.save(g, tmp_path / "graph.jsonl")
    assert list(tmp_path.iterdir()) == []


def test_a_failed_save_keeps_the_previous_file(tmp_path, small_graph):
    path = tmp_path / "graph.jsonl"
    graph_io.save(small_graph, path)
    previous = path.read_bytes()
    g = nx.Graph()
    g.add_node(WorkNode(1), rating=math.inf)
    with pytest.raises(ValueError):
        graph_io.save(g, path)
    assert path.read_bytes() == previous
    assert list(tmp_path.iterdir()) == [path]


@pytest.fixture
def umask():
    """Set the process umask for a test, and restore it afterwards."""
    previous = os.umask(0o022)
    yield os.umask
    os.umask(previous)


@pytest.mark.parametrize("mask, mode", [(0o022, 0o644), (0o077, 0o600), (0o002, 0o664)])
def test_a_new_file_gets_the_usual_permissions(
    tmp_path, small_graph, umask, mask, mode
):
    umask(mask)
    path = tmp_path / "graph.jsonl"
    graph_io.save(small_graph, path)
    assert stat.S_IMODE(path.stat().st_mode) == mode


def test_replacing_a_file_keeps_its_permissions(tmp_path, small_graph, umask):
    umask(0o022)
    path = tmp_path / "graph.jsonl"
    path.write_text("old")
    path.chmod(0o640)
    graph_io.save(small_graph, path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o640
    assert_same_graph(small_graph, graph_io.load(path))
