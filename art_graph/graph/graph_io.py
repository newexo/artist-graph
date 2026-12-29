"""Save a professional graph as JSON Lines, and load it back.

A file is UTF-8 text with one JSON object per line: a header, then every node,
then every edge::

    {"format": "art-graph", "version": 2, "graph": {...}}
    {"node": ["person", 1], "attributes": {...}}
    {"node": ["work", 101], "attributes": {...}}
    {"edge": [["person", 1], ["work", 101]], "attributes": {...}}

Writing and reading go one line at a time, so neither holds a second copy of
the graph, and ordinary tools work on a file: ``head -1`` shows the header and
``wc -l`` counts the records.

A node is written as its kind and ID, so a person and a work may share an ID,
and an ID keeps its type, ``int`` or ``str``. Attribute values may be ``None``,
booleans, numbers, strings, lists, dictionaries with string keys, sets, and
nodes. Two values JSON lacks are written as one-key objects: a set as
``{"$set": [...]}``, sorted so the same graph always gives the same lines, and
a node as ``{"$node": [kind, id]}``. A dictionary key may therefore not start
with ``$``. A tuple comes back as a list, and a NumPy scalar as a Python
number. Anything else, NaN and infinity included, raises rather than being
lost.

Version 2 is the version that ``art_graph.graph.grapher.add_credit`` writes,
where an edge's ``jobs`` is a list of jobs. A version 1 file still loads: an
edge's ``job``, a set of job names, becomes ``jobs``, each job with no
position and no characters. Any other attribute loads as it was written.
"""

import json
import os
import secrets
import stat
from collections.abc import Iterable, Iterator
from pathlib import Path

import networkx as nx
import numpy as np

from .node_types import PersonNode, ProfessionalNode, WorkNode

FORMAT = "art-graph"
FORMAT_VERSION = 2

_KINDS = {"person": PersonNode, "work": WorkNode}


def _dumps(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _node_key(node):
    if not isinstance(node, ProfessionalNode):
        raise TypeError(f"not a PersonNode or WorkNode: {node!r}")
    if isinstance(node.id, bool) or not isinstance(node.id, (int, str)):
        raise TypeError(f"a node ID must be an int or a str: {node!r}")
    return ["person" if node.is_person else "work", node.id]


def _node_from_key(key):
    kind, node_id = key
    return _KINDS[kind](node_id)


def _set_order(value) -> str:
    return json.dumps(value, sort_keys=True)


def _encode(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, np.generic):
        return _encode(value.item())
    if isinstance(value, ProfessionalNode):
        return {"$node": _node_key(value)}
    if isinstance(value, (list, tuple)):
        return [_encode(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [_encode(v) for v in value]
        return {"$set": sorted(items, key=_set_order)}
    if isinstance(value, dict):
        return _encode_dict(value)
    raise TypeError(f"cannot write a value of type {type(value).__name__}")


def _encode_dict(d):
    out = {}
    for k, v in d.items():
        if not isinstance(k, str):
            raise TypeError(f"a dictionary key must be a str: {k!r}")
        if k.startswith("$"):
            raise ValueError(f"a dictionary key may not start with '$': {k!r}")
        out[k] = _encode(v)
    return out


def _decode(value):
    if isinstance(value, list):
        return [_decode(v) for v in value]
    if isinstance(value, dict):
        if list(value) == ["$set"]:
            return {_decode(v) for v in value["$set"]}
        if list(value) == ["$node"]:
            return _node_from_key(value["$node"])
        return {k: _decode(v) for k, v in value.items()}
    return value


def to_lines(g: nx.Graph) -> Iterator[str]:
    """Yield ``g`` as lines of JSON, without newlines: header, nodes, edges."""
    if type(g) is not nx.Graph:
        raise TypeError(f"only an undirected nx.Graph can be written, not {type(g)}")
    yield _dumps(
        {"format": FORMAT, "version": FORMAT_VERSION, "graph": _encode_dict(g.graph)}
    )
    for n, attrs in g.nodes(data=True):
        yield _dumps({"node": _node_key(n), "attributes": _encode_dict(attrs)})
    for u, v, attrs in g.edges(data=True):
        yield _dumps(
            {"edge": [_node_key(u), _node_key(v)], "attributes": _encode_dict(attrs)}
        )


def _jobs_from_version_1(attributes: dict) -> dict:
    if "job" not in attributes:
        return attributes
    attributes = dict(attributes)
    names = attributes.pop("job")
    attributes["jobs"] = [
        {"name": name, "position": None, "characters": []}
        for name in sorted(names, key=_set_order)
    ]
    return attributes


def _check_header(record):
    if record.get("format") != FORMAT:
        raise ValueError(f"not an art-graph file: format is {record.get('format')!r}")
    version = record.get("version")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or not 1 <= version <= FORMAT_VERSION
    ):
        raise ValueError(
            f"unsupported art-graph file version {version!r}; "
            f"this release reads up to version {FORMAT_VERSION}"
        )


def from_lines(lines: Iterable[str]) -> nx.Graph:
    """Build a graph from lines written by ``to_lines`` or ``save``.

    Reads the lines once, in order. Blank lines are ignored.
    """
    g = None
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        record = json.loads(line)
        if g is None:
            _check_header(record)
            version = record["version"]
            g = nx.Graph(**_decode(record.get("graph", {})))
        elif "node" in record:
            g.add_node(_node_from_key(record["node"]), **_decode(record["attributes"]))
        elif "edge" in record:
            u, v = (_node_from_key(key) for key in record["edge"])
            if u not in g or v not in g:
                raise ValueError(
                    f"line {number}: edge names a node not listed before it"
                )
            attributes = _decode(record["attributes"])
            if version == 1:
                attributes = _jobs_from_version_1(attributes)
            g.add_edge(u, v, **attributes)
        else:
            raise ValueError(f"line {number}: neither a node nor an edge")
    if g is None:
        raise ValueError("empty input: no art-graph header")
    return g


def _create_temporary(path: Path):
    """Create an empty file beside ``path`` and return its descriptor and path.

    It is created like an ordinary file, so the operating system applies the
    usual umask, where ``tempfile.mkstemp`` would make it readable by its owner
    alone.
    """
    while True:
        tmp = path.with_name(f".{path.name}.{secrets.token_hex(6)}.tmp")
        try:
            return os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666), tmp
        except FileExistsError:
            continue


def save(g: nx.Graph, path) -> None:
    """Write ``g`` to ``path`` as JSON Lines.

    The file is written to a temporary file beside ``path``, which replaces
    ``path`` only once complete: a graph that cannot be written leaves any
    previous file as it was, and nothing else behind. A new file gets the
    usual permissions, and a replaced file keeps its own.
    """
    path = Path(path)
    fd, tmp = _create_temporary(path)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for line in to_lines(g):
                f.write(line + "\n")
        try:
            os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))
        except FileNotFoundError:
            pass
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def load(path) -> nx.Graph:
    """Read a graph written by ``save``, one line at a time."""
    with Path(path).open(encoding="utf-8") as f:
        return from_lines(f)
