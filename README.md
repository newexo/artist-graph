# Artist Graph

A Python library for creating graphs of artists and collaborators. Built on
NetworkX, it creates annotated graphs whose nodes are people and works of art.
Examples include:

- Movies and the actors, writers, directors and producers who make them
- Citation graphs of scholars and their academic papers
- Music and the musicians, composers and producers who create it
- Open source software projects and their contributors

## Graph tools

The `art_graph.graph` package works on any professional graph: a NetworkX graph
whose nodes are `PersonNode`s and `WorkNode`s, with an edge between a person and
each work they took part in.

- **`grapher`** builds one from records (`art_graph.records`).
  `add_credit(g, credit)` adds a credit as the edge between its person and
  work, with each record's fields as plain node attributes and the credit's
  jobs as the edge's `jobs`. Adding a credit for a pair already in the graph
  merges the jobs. `credit(g, person=..., work=...)` reads an edge back as a
  `Credit`.
- **`professional_path.scoped(g, kinds=..., jobs=...)`** keeps the credits for
  the given jobs on works of the given kinds, such as films connected by their
  actors.
- **`graph_io`** saves a graph as JSON Lines and loads it back. Version 2 files
  hold each edge's `jobs`; version 1 files, with a set of job names on each
  edge, still load.
- **`weighting`** says where a bored surfer goes next. A rule scores a node's
  neighbours; `weight_matrix(g, persons=rule, works=rule)` puts each node's
  scores in its row of a sparse matrix, using one rule for persons and one for
  works. `uniform` scores every neighbour the same. `by_edge(score)` makes a
  rule that scores each step on its own with `score(g, node, neighbour)`.
  `billing()` is a works' rule for actor graphs: it scores each person by their
  acting position with Murdock's exponential decay, and scores 0 for anyone
  without an acting position. Its default rate, `murdock_exponent` (−0.77), is
  the rate constant Murdock (1962) fitted to the primacy effect in free recall:
  "The serial position effect of free recall", _Journal of Experimental
  Psychology_, 64(5), 482–488, https://doi.org/10.1037/h0045106.
  `normalized_exponential_decay(n)` gives the same decay over n positions,
  summing to 1. `by_work(f)` is a persons' rule that scores
  each of a person's works by `f` of the work's attributes, such as its rating
  and votes; no formula is built in.
- **`pagerank`** computes PageRank from a weight matrix with sparse matrices.
  Each row is normalized into probabilities; a node with no scores is
  dangling, and the surfer teleports from it. `pagerank(w)` iterates until the
  L1 change is below `tolerance` (default 1e-12, not scaled by the number of
  nodes) and reports the iterations taken and the last change, or raises
  `NotConverged`.
- **`random_path`** makes a random shortest path between two people who are a
  given number of hops apart, such as the start, end and a solution of a game.
  `PathMaker` restricts the choice to a set of candidates, such as the most
  famous people:

```python
import numpy as np

from art_graph.graph import random_path
from art_graph.graph.pagerank import pagerank
from art_graph.graph.weighting import uniform, weight_matrix

ranks = pagerank(weight_matrix(g, persons=uniform, works=uniform)).ranks
people = [node for node in ranks if node.is_person]
candidates = sorted(people, key=ranks.get, reverse=True)[:500]
path = random_path.PathMaker(g, candidates).make_path(2, rng=np.random.default_rng(0))
start, end = path[0], path[-1]
```

`make_path(n)` returns a shortest path, alternating persons and works,
between two candidates whose shortest path passes through exactly `n` works,
counting only the candidates and their works. The choice depends only on the
generator and the graph. It raises `PathNotFoundException` if 100 random
starting points find no such pair.

### Saving a graph

**`graph_io`** writes a professional graph to a file and reads it back, so a
graph built once from a large dataset can be reused:

```python
from art_graph.graph import graph_io

graph_io.save(g, "famous.jsonl")
g = graph_io.load("famous.jsonl")
```

The file is [JSON Lines](https://jsonlines.org): a header naming the format
and its version, then one line per node, then one line per edge.

```
{"format": "art-graph", "version": 2, "graph": {}}
{"node": ["person", "1"], "attributes": {"name": "Ada Lark", "image": null}}
{"node": ["work", "101"], "attributes": {"title": "Night Train", "kind": "film", "year": 1951, "image": null, "rating": null, "votes": null}}
{"edge": [["person", "1"], ["work", "101"]], "attributes": {"jobs": [{"name": "acting", "position": 1, "characters": ["Mrs. Hale"]}]}}
```

- **Saving and loading go one line at a time,** so neither holds a second
  copy of the graph. `save` writes to a temporary file and replaces the target
  only once it is complete.
- **Each node is written with its kind,** so a person and a work may share an
  ID, and IDs keep their type, `int` or `str`.
- **Attributes** may be `None`, booleans, numbers, strings, lists,
  dictionaries with string keys, sets and nodes. Sets are sorted, so the same
  graph always gives the same file. Anything else, NaN included, raises
  instead of being lost.
- **`load` refuses** another format, a version newer than it knows, and an
  edge whose nodes were not listed before it.
- `to_lines` and `from_lines` do the same for lines held in memory. The
  module's docstring describes the format in full.

## Installation

Art Graph is not published on PyPI. Install it from a git tag of this
repository, with Poetry:

```toml
[tool.poetry.dependencies]
art-graph = { git = "https://github.com/newexo/artist-graph.git", tag = "v1.0.2" }
```

Or with pip:

```bash
pip install "art-graph @ git+https://github.com/newexo/artist-graph.git@v1.0.2"
```

Or from a clone of the source:

```bash
poetry install
```

## Development

```bash
poetry install
```

The dev group (pytest, coverage, Ruff, Vulture, deptry) is installed by default.

### Make targets

| Command                  | Description                                                        |
|--------------------------|--------------------------------------------------------------------|
| `make test`              | Run the test suite.                                                |
| `make format`            | Apply safe lint fixes, then format, with Ruff.                     |
| `make format-check`      | Verify formatting without rewriting files. Used by CI.             |
| `make lint`              | Run Ruff lint checks.                                              |
| `make check`             | Formatting check, lint and tests. Does not modify files.           |
| `make coverage`          | Run tests with coverage enforcement.                               |
| `make coverage-html`     | Create an HTML coverage report.                                    |
| `make import-boundaries` | Verify optional dependencies stay isolated behind one module.      |
| `make deps-check`        | Verify imported packages are declared, and in the right group.     |
| `make deadcode`          | Report unused code. Advisory, not a gate.                          |
| `make deadcode-baseline` | Baseline existing dead code so only new dead code surfaces.        |
| `make test-wheel`        | Build a wheel and run the shipped tests against the installed one. |

`make check` deliberately does not reformat. Run `make format` to fix what is
fixable, then `make check` to verify.

### Import conventions

Imports belong at the top of the module. Two situations justify departing from
that, and each has one correct form.

#### Default

All imports at module top, grouped standard library, third-party, first-party.
Ruff enforces placement and ordering; `make format` sorts them.

#### Optional dependencies

A package declared in an optional dependency group may be absent at runtime.
Import it at the top inside a guard and fail at the point of use, naming the
group to install:

```python
try:
    import yaml
except ImportError:
    yaml = None


def load(path):
    if yaml is None:
        raise RuntimeError("pyyaml required: poetry install --with <group>")
```

This keeps every dependency visible in one place at the top of the file.

#### Expensive imports

Defer an import into the function that needs it only when the module is slow to
import and is needed on some code paths but not others. Measure before deciding:

```bash
python -X importtime -c "import mlflow" 2>&1 | tail -1
```

Representative costs, for calibration:

```
pathlib, json        4-5 ms
yaml, dotenv        15-17 ms
bs4                    55 ms
matplotlib            108 ms
pdfplumber            158 ms
seaborn               546 ms
mlflow               1918 ms
```

Below 100 ms, import at the top regardless. At or above 100 ms, defer only if
the code path is conditional, and give the reason inline:

```python
def log_run(metrics):
    import mlflow  # deferred: ~1.9 s import, only used when tracking is on
```

#### Both optional and expensive

Defer, and convert the `ImportError` into a message naming the group:

```python
def convert(path):
    try:
        from docling.document_converter import DocumentConverter
    except ImportError as exc:
        raise RuntimeError("docling required: poetry install --with docling") from exc
```

#### Not acceptable

- Deferring an import to work around a circular import. Fix the cycle instead.
- Deferring standard library or inexpensive imports.
- Suppressing placement warnings rather than using one of the forms above.

#### Isolate optional dependencies behind a boundary

A conditional import is a cost, not a solution. Before writing one, ask whether
the dependency belongs behind an interface.

An optional dependency should be imported by exactly one library module. That
module owns the dependency: it defines the interface the rest of the code
depends on, implements that interface, and exposes a factory. Callers receive an
implementation by injection and never import the dependency themselves.

```python
# providers.py -- the only module that imports any model SDK
class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str: ...


class AnthropicProvider(BaseLLMProvider):
    def _client(self):
        import anthropic  # optional dependency, owned here

        return anthropic.Anthropic(...)


def create_provider(config) -> LLMProvider: ...


# every other module
def summarise(text, provider: LLMProvider):
    return provider.generate(text)
```

`make import-boundaries` enforces this. It checks packages declared optional —
Poetry groups marked `optional = true`, and extras in either the
`[project.optional-dependencies]` or `[tool.poetry.extras]` form. Core
dependencies are deliberately out of scope, since spreading `pandas` across ten
modules is normal while spreading an optional service client across ten modules
is a missing boundary.

A distribution declared in `[project.dependencies]` is excluded even when it
also appears inside an extra. That happens with the forwarding idiom, where a
core dependency is named in an extra only to select the vendor extras beneath
it:

```toml
dependencies = ["reusable-llm-provider"]

[project.optional-dependencies]
anthropic = ["reusable-llm-provider[anthropic]"]
```

The carrier is genuinely core and will always be installed, so watching it could
only ever produce a false leak. Entry points
(`main.py`, `cli.py`, `__main__.py`, `app.py`, and the `scripts/`, `bin/` and
`notebooks/` directories) are exempt, because wiring implementations together is
what an entry point is for.

When a boundary already exists and callers bypass it, route them through it
rather than adding another guarded import.

#### Declaration follows use

If library source imports a package, it must be declared as a runtime dependency
or in an optional group — never as a development dependency. `make deps-check`
verifies this.

### Testing the built package

The wheel ships the test suite, so the installed package can be verified rather
than only the source tree:

```bash
make test-wheel
```

This builds a wheel, installs it into a throwaway virtualenv, and runs
`pytest --pyargs art_graph.tests` from outside the repository. Tests that
assert on repository layout (`base()`, `data()`) detect that they are not running
from a checkout and skip. Continuous integration runs this on every push, which
catches packaging mistakes that a source-tree test run cannot see.

### Dead code and dependency hygiene

```bash
make deadcode     # unused functions, classes, variables, unreachable code
make deps-check   # imported but undeclared, or declared in the wrong group
```

`make deadcode` is advisory rather than a gate. A library's public API is
uncalled by construction, so Vulture reports it as dead; read the output rather
than trusting it.

For a project that already carries dead code, baseline it once:

```bash
make deadcode-baseline
```

Commit the resulting `deadcode-whitelist.py`. `make deadcode` picks it up
automatically once it exists, so existing dead code stops blocking work while
newly dead code still surfaces.

Use the target rather than running Vulture by hand: it tolerates Vulture's exit
code 3, and it formats the output, which otherwise ends with a trailing blank
line that `ruff format --check` rejects.

## Versioning

Art Graph follows [semantic versioning](https://semver.org), with one reading
made explicit: the **major** version changes only for something radical that
amounts to a new product. A **minor** release signals a breaking change or
significant new functionality, before and after 1.0, and a **patch** covers
everything else. Releases are git tags
`vX.Y.Z`. Pin the tag you depend on.

### What counts as breaking

The test is whether something you were doing stops working. Not whether
anything is new, and not how big the change is.

**Not breaking** (a patch, unless it is significant new functionality):

- a new module, function, class or constant;
- a new method on an existing class;
- a new optional parameter, or a new field that is only written when it has
  something to say;
- a bug fix, even one that changes behaviour that was never documented, or
  makes the code do what its documentation already said.

**Breaking** (a minor):

- removing a function, or removing, renaming or reordering its parameters,
  and the same for what a call returns;
- a change in what an existing field or value means;
- dropping support for a Python version, or raising the minimum Python
  version, even within one, such as from 3.11.0 to 3.11.5.

### Significant new functionality

A minor release also marks a new capability that other projects will build
on, or that commits the library to something lasting, such as a file format,
even when nothing breaks. Smaller additions, such as a helper function, are
patches. Version 0.5.0, which added `graph_io`, is the first.

### How releases are made

- **A patch is released by the pull request that makes it.** The pull request
  raises the patch version in `pyproject.toml`, and the merge commit is tagged
  when it lands. The version lives only in `pyproject.toml`.
- **A minor or major release gathers its changes in a release branch,**
  `release/X.Y.0`, made from main. Each change is its own pull request into
  that branch, tested like one into main. A release pull request then merges
  the branch into main, sets the version and adds the release note, and the
  merge commit is tagged. A branch kept apart from main drifts from it, so
  this is for changes that will land in quick succession.
- **A minor release made of a single pull request needs no branch.** That
  pull request sets the version and adds the release note itself.
- **Breaking changes are batched** into one minor release rather than one
  each, so you are asked to adapt as rarely as possible.
- **Deprecate before removing where possible.** A deprecation warning breaks
  nothing, so it ships in a patch; the removal comes in a later minor.
- **A minor release says what to change.** Its release note, in
  `docs/releases/vX.Y.0.md`, tells you what you must do differently, and the
  README and docs are updated in the same release. A patch has no release
  note.
- **Published tags never move.** A release that was numbered wrongly stays as
  it shipped, and the next one is judged right.

## Acknowledgements

This project began with code originally part of the
[Cinema Game](https://github.com/ChiPowers/cinema_game) project, developed by
Chivon Powers and Reuben Brasher.
