# Artist Graph

A Python library for creating graphs of artists and collaborators. Built on
NetworkX, it creates annotated graphs whose nodes are people and works of art.
Examples include:

- Movies and the actors, writers, directors and producers who make them
- Citation graphs of scholars and their academic papers
- Music and the musicians, composers and producers who create it
- Open source software projects and their contributors

## Graph tools

The `cinegraph` package works on any professional graph: a NetworkX graph whose
nodes are `PersonNode`s and `WorkNode`s, with an edge between a person and each
work they took part in. `grapher.add_arc` builds one.

- **`fame`** ranks people by how many works they took part in
  (`fame_by_number_of_works`) or by PageRank (`fame_by_pagerank`), and ranks
  works by PageRank (`works_by_pagerank`). It also has helpers that weight
  edges, for example by a person's position in a work's ordered credits.
- **`random_path`** picks the start and end of a game: two people who are a
  given number of works apart. `PathMaker` restricts the choice to a set of
  candidates, such as the most famous people:

```python
import numpy as np

from art_graph.cinegraph import fame, random_path

ranked, _ = fame.fame_by_pagerank(g)
candidates = [person for person, _ in ranked[:500]]
start, end = random_path.PathMaker(g, candidates).make_game(
    2, r=np.random.RandomState(0)
)
```

`make_game(n)` returns two candidates whose shortest path passes through
exactly `n` works, counting only the candidates and their works. It raises
`GameNotFoundException` if 100 random starting points find no such pair.

## TMDb Integration

The `cinema_data_providers` package provides an async client for the
[TMDb API](https://www.themoviedb.org/documentation/api):

- **`TMDbClient`** -- async HTTP client for searching people, movies, credits
- **`CachedTMDbClient`** -- wraps `TMDbClient` with SQLAlchemy-backed caching
  (person, movie, and credit tables). The caller provides the database engine.
- **`MovieFilter`** -- client-side filtering for movies by language, rating,
  vote count, popularity, and genre

See [docs/tmdb_fields.md](docs/tmdb_fields.md) for field descriptions and
typical value ranges.

### Cache behaviour

Movie casts are essentially immutable once fetched. Actor filmographies grow
over time. The cache records when each movie's cast and each person's
filmography was last fetched in full, and both `get_movie_cast` and
`get_person_movies` accept a `trust_cache` parameter:

- `get_movie_cast(movie_id, trust_cache=True)` -- trusts cache by default
- `get_person_movies(person_id, trust_cache=False)` -- hits API by default

### Cache expiry

Every cached row records when it was fetched. `CachedTMDbClient` requires a
`max_age`, and treats anything older as absent, fetching it from TMDb again:

```python
from datetime import timedelta

client = CachedTMDbClient(config, engine=engine, max_age=timedelta(days=90))
```

The client never deletes expired data. To delete it, call `purge_expired`
when your service chooses, for example at startup or on a schedule:

```python
from art_graph.cinema_data_providers.cache.operations import purge_expired

purge_expired(engine, max_age=timedelta(days=90))  # rows deleted, per table
```

It is safe to run while other processes are writing to the cache. The library
sets no limit of its own: the right `max_age` depends on the data source's
terms. TMDb's API terms, for example, forbid caching its data for longer than
six months.

## Installation

Art Graph is not published on PyPI. Install it from a git tag of this
repository, with Poetry:

```toml
[tool.poetry.dependencies]
art-graph = { git = "https://github.com/newexo/artist-graph.git", tag = "v0.4.2" }
```

Or with pip:

```bash
pip install "art-graph @ git+https://github.com/newexo/artist-graph.git@v0.4.2"
```

Or from a clone of the source:

```bash
poetry install
```

## Development

```bash
poetry install --with dev
```

### Make targets

| Target | Description |
|---|---|
| `make test` | Run the test suite |
| `make lint` | Lint with ruff |
| `make format` | Format with ruff |
| `make check` | Format + lint + test |

### Running tests

```bash
make test
```

## Versioning

Art Graph follows [semantic versioning](https://semver.org), with one reading
made explicit: the **major** version changes only for something radical that
amounts to a new product. A **minor** release signals a breaking change, before
and after 1.0, and a **patch** covers everything else. Releases are git tags
`vX.Y.Z`. Pin the tag you depend on.

### What counts as breaking

The test is whether something you were doing stops working. Not whether
anything is new, and not how big the change is.

**Not breaking** (a patch):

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
- a change to the cache tables that the caller must act on: calling something
  new, holding a lock, or running a migration. A change the library handles
  itself, such as rebuilding a cache that is safe to discard, is not
  breaking, but its release says so;
- dropping support for a Python version, or raising the minimum Python
  version, even within one, such as from 3.11.0 to 3.11.5.

### How releases are made

- **A patch is released by the pull request that makes it.** The pull request
  raises the patch version in `pyproject.toml`, and the merge commit is tagged
  when it lands. The version lives only in `pyproject.toml`.
- **A minor or major release has a release pull request of its own,** which
  gathers the changes, sets the version and adds the release note.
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

Movie and actor data provided by [TMDb](https://www.themoviedb.org). This
product uses the TMDb API but is not endorsed or certified by TMDb.
