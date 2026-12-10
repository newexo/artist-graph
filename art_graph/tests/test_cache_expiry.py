"""Expiry of cached TMDb data.

Every cached row records when it was fetched. Reads treat anything older than
the caller's ``max_age`` as absent, and ``purge_expired`` deletes it. Rows are
aged by rewriting their timestamps, so no clock is mocked. Each test runs on
SQLite and, when TEST_DATABASE_URL points at Postgres, on Postgres. The
Postgres runs drop the cache tables, so use a scratch database.
"""

import os
import threading
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.orm import Session

from art_graph.cinema_data_providers.cache.operations import (
    get_cached_movie_cast,
    get_cached_person_movies,
    purge_expired,
    store_movie_cast,
    store_person_movies,
)
from art_graph.cinema_data_providers.cache.orm_models import (
    Base,
    CreditRecord,
    MovieRecord,
    PersonRecord,
)
from art_graph.cinema_data_providers.tmdb_models import (
    CastMember,
    Movie,
    MovieCreditRole,
    Person,
)

MAX_AGE = timedelta(days=90)
OLD = timedelta(days=91)

PERSON = Person(id=6193, name="Leonardo DiCaprio", popularity=80.0)
MOVIE = Movie(id=27205, title="Inception", popularity=90.0)
FILMOGRAPHY = [
    MovieCreditRole(
        id=27205, title="Inception", release_date=date(2010, 7, 16), character="Cobb"
    ),
    MovieCreditRole(id=597, title="Titanic", character="Jack Dawson"),
]
CAST = [
    CastMember(id=6193, name="Leonardo DiCaprio", character="Cobb", order=0),
    CastMember(id=24045, name="Joseph Gordon-Levitt", character="Arthur", order=1),
]


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture(params=["sqlite", "postgres"])
def engine(request, tmp_path):
    if request.param == "sqlite":
        eng = create_engine(
            f"sqlite:///{tmp_path / 'cache.db'}", connect_args={"timeout": 30}
        )
    else:
        url = os.getenv("TEST_DATABASE_URL", "")
        if not url.startswith("postgres"):
            pytest.skip("needs a real Postgres in TEST_DATABASE_URL")
        eng = create_engine(url)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


def age(engine, model, by=OLD, column="fetched_at", **where):
    """Set a timestamp to ``by`` ago, on the rows matching ``where``."""
    stmt = update(model).values({column: utcnow() - by})
    for name, value in where.items():
        stmt = stmt.where(getattr(model, name) == value)
    with engine.begin() as conn:
        conn.execute(stmt)


def count(engine, model):
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(model))


# -- timestamps --------------------------------------------------------------


def test_every_stored_row_records_when_it_was_fetched(engine):
    before = utcnow() - timedelta(seconds=1)
    with Session(engine) as session:
        store_person_movies(session, PERSON, FILMOGRAPHY)
        store_movie_cast(session, MOVIE, CAST)

    with Session(engine) as session:
        for model in (PersonRecord, MovieRecord, CreditRecord):
            stamps = session.scalars(select(model.fetched_at)).all()
            assert stamps and all(s is not None and s >= before for s in stamps)


def test_a_filmography_records_when_it_was_fetched(engine):
    with Session(engine) as session:
        store_person_movies(session, PERSON, FILMOGRAPHY)

    with Session(engine) as session:
        assert session.get(PersonRecord, PERSON.id).filmography_fetched_at is not None
        # the movies came with the filmography, not with their casts
        for m in FILMOGRAPHY:
            assert session.get(MovieRecord, m.id).cast_fetched_at is None


def test_a_cast_records_when_it_was_fetched(engine):
    with Session(engine) as session:
        store_movie_cast(session, MOVIE, CAST)

    with Session(engine) as session:
        assert session.get(MovieRecord, MOVIE.id).cast_fetched_at is not None
        for c in CAST:
            assert session.get(PersonRecord, c.id).filmography_fetched_at is None


def test_storing_a_cast_keeps_a_filmography_timestamp(engine):
    with Session(engine) as session:
        store_person_movies(session, PERSON, FILMOGRAPHY)
    age(engine, PersonRecord, column="filmography_fetched_at", tmdb_id=PERSON.id)
    with Session(engine) as session:
        aged = session.get(PersonRecord, PERSON.id).filmography_fetched_at

    with Session(engine) as session:
        store_movie_cast(session, MOVIE, CAST)

    with Session(engine) as session:
        person = session.get(PersonRecord, PERSON.id)
        assert person.filmography_fetched_at == aged
        assert person.fetched_at > aged


# -- reads -------------------------------------------------------------------


def test_reads_leave_out_expired_credits(engine):
    with Session(engine) as session:
        store_person_movies(session, PERSON, FILMOGRAPHY)
    age(engine, CreditRecord, movie_id=597)

    with Session(engine) as session:
        since = utcnow() - MAX_AGE
        cached = get_cached_person_movies(session, PERSON.id, since=since)
        assert {c.movie_id for c in cached} == {27205}
        # without ``since`` nothing is filtered, as before
        assert len(get_cached_person_movies(session, PERSON.id)) == 2


def test_cast_reads_leave_out_expired_credits(engine):
    with Session(engine) as session:
        store_movie_cast(session, MOVIE, CAST)
    age(engine, CreditRecord, person_id=24045)

    with Session(engine) as session:
        since = utcnow() - MAX_AGE
        cached = get_cached_movie_cast(session, MOVIE.id, since=since)
        assert {c.person_id for c in cached} == {6193}


# -- purge -------------------------------------------------------------------


def test_purge_deletes_expired_rows_and_keeps_fresh_ones(engine):
    with Session(engine) as session:
        store_person_movies(session, PERSON, FILMOGRAPHY)
        store_movie_cast(session, Movie(id=1, title="Fresh"), [CAST[1]])
    for model in (PersonRecord, MovieRecord, CreditRecord):
        age(engine, model)
    with Session(engine) as session:
        store_movie_cast(session, Movie(id=2, title="Also fresh"), [CAST[1]])

    deleted = purge_expired(engine, MAX_AGE)

    assert deleted == {"credit": 3, "movie": 3, "person": 1}
    with Session(engine) as session:
        assert session.scalars(select(MovieRecord.tmdb_id)).all() == [2]
        assert session.scalars(select(PersonRecord.tmdb_id)).all() == [24045]
        assert count(engine, CreditRecord) == 1


def test_purge_deletes_a_fresh_credit_whose_movie_expired(engine):
    """Otherwise the credit would keep its expired movie alive."""
    with Session(engine) as session:
        store_movie_cast(session, MOVIE, CAST)
    age(engine, MovieRecord)

    purge_expired(engine, MAX_AGE)

    assert count(engine, MovieRecord) == 0
    assert count(engine, CreditRecord) == 0
    assert count(engine, PersonRecord) == 2


def test_purge_of_a_fresh_cache_deletes_nothing(engine):
    with Session(engine) as session:
        store_person_movies(session, PERSON, FILMOGRAPHY)

    assert purge_expired(engine, MAX_AGE) == {"credit": 0, "movie": 0, "person": 0}


@pytest.mark.parametrize("bad", [timedelta(0), timedelta(days=-1)])
def test_purge_rejects_a_max_age_that_is_not_positive(engine, bad):
    with pytest.raises(ValueError):
        purge_expired(engine, bad)


def test_purge_alongside_writers(engine):
    """A purge running while writers store the same rows neither fails nor
    deletes what the writers have just refreshed."""
    if engine.dialect.name == "sqlite":
        pytest.skip("SQLite serialises writers; the race is a Postgres one")

    movies = [MovieCreditRole(id=1000 + i, title=f"Movie {i}") for i in range(50)]
    people = [Person(id=10 + i, name=f"Person {i}") for i in range(8)]
    with Session(engine) as session:
        for p in people:
            store_person_movies(session, p, movies)
    for model in (PersonRecord, MovieRecord, CreditRecord):
        age(engine, model)

    errors = []
    start = threading.Barrier(len(people) + 1)

    def writer(p):
        try:
            start.wait()
            with Session(engine) as session:
                store_person_movies(session, p, movies)
        except Exception as exc:  # pragma: no cover - reported below
            errors.append(exc)

    def purger():
        try:
            start.wait()
            purge_expired(engine, MAX_AGE)
        except Exception as exc:  # pragma: no cover - reported below
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(p,)) for p in people]
    threads.append(threading.Thread(target=purger))
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    # Every writer committed, so its rows are fresh whether the purge ran
    # before or after it: nothing a writer stored is missing.
    with Session(engine) as session:
        for p in people:
            assert len(get_cached_person_movies(session, p.id)) == len(movies)


def test_purge_skips_rows_a_writer_is_refreshing(engine):
    """A writer refreshing an expired movie is about to insert credits for it.
    The purge's check that no credit refers to the movie cannot see those
    uncommitted credits, so a purge that deleted the movie anyway would fail
    with a foreign-key violation. Repeated rounds over many rows make the
    overlap all but certain."""
    if engine.dialect.name == "sqlite":
        pytest.skip("SQLite serialises writers; the race is a Postgres one")

    person = Person(id=10, name="Prolific")
    movies = [MovieCreditRole(id=1000 + i, title=f"Movie {i}") for i in range(400)]
    with Session(engine) as session:
        for m in reversed(movies):
            store_person_movies(session, person, [m])

    errors = []
    for _ in range(10):
        for model in (PersonRecord, MovieRecord, CreditRecord):
            age(engine, model)
        start = threading.Barrier(3)

        def write():
            try:
                start.wait()
                with Session(engine) as session:
                    store_person_movies(session, person, movies)
            except Exception as exc:  # pragma: no cover - reported below
                errors.append(exc)

        def purge():
            try:
                start.wait()
                purge_expired(engine, MAX_AGE)
            except Exception as exc:  # pragma: no cover - reported below
                errors.append(exc)

        threads = [threading.Thread(target=f) for f in (write, write, purge)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    assert errors == []
