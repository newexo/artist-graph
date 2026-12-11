"""Read/write operations for the TMDb cache.

All writes are upserts: if a person, movie or credit already exists it is
updated with the latest data. They are single ``INSERT ... ON CONFLICT DO
UPDATE`` statements, never a read followed by an insert, so two writers caching
the same rows at once converge instead of one failing with a unique violation
or both inserting the same credit. Only the columns a caller supplies are
updated, so storing a cast does not reset ``filmography_fetched_at`` and
storing a filmography does not reset ``cast_fetched_at``.

Every write stamps the rows it touches with ``fetched_at``. Readers can pass
``since`` to ignore rows fetched before it, and ``purge_expired`` deletes them.
Nothing here expires data on its own: when to purge is the caller's decision.

Postgres and SQLite are supported.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import Engine, delete, exists, or_, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session, joinedload

from .orm_models import PersonRecord, MovieRecord, CreditRecord, utcnow
from ..tmdb_models import (
    CastMember,
    MovieCreditRole,
    Person,
    Movie,
)


# -- write helpers ------------------------------------------------------------


def _insert_for(session: Session):
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        return postgresql.insert
    if dialect == "sqlite":
        return sqlite.insert
    raise NotImplementedError(
        f"The TMDb cache needs ON CONFLICT upserts; {dialect!r} is not supported "
        "(use PostgreSQL or SQLite)."
    )


def _bulk_upsert(
    session: Session,
    model,
    rows: Sequence[Dict[str, Any]],
    key: Sequence[str],
    now: Optional[datetime] = None,
) -> None:
    """Upsert rows on the ``key`` columns, stamping each with ``fetched_at``.

    Every row must have the same columns. ``fetched_at`` is ``now``, or the
    current time.

    Repeated keys within ``rows`` collapse to the last one, as TMDb sometimes
    lists a person twice in a cast and Postgres rejects a statement that would
    update the same row twice. Rows go out sorted by key so that concurrent
    writers lock overlapping rows in the same order and cannot deadlock.
    """
    if not rows:
        return
    fetched_at = now or utcnow()
    rows = [{**row, "fetched_at": fetched_at} for row in rows]
    latest = {tuple(row[col] for col in key): row for row in rows}
    ordered = [latest[k] for k in sorted(latest)]
    table = model.__table__
    stmt = _insert_for(session)(table)
    update = {col: stmt.excluded[col] for col in ordered[0] if col not in key}
    if update:
        stmt = stmt.on_conflict_do_update(index_elements=list(key), set_=update)
    else:
        stmt = stmt.on_conflict_do_nothing(index_elements=list(key))
    session.execute(stmt, ordered)


def _reload(session: Session, model, **key):
    """The row as the database now has it.

    The ORM's copy is stale after a Core upsert.
    """
    stmt = select(model).filter_by(**key).execution_options(populate_existing=True)
    return session.execute(stmt).scalar_one()


def upsert_person(session: Session, person_id: int, name: str, **kwargs):
    """Insert or update a person, and return the row. Doesn't commit.

    Only the columns given are updated. ``kwargs`` are other columns of
    ``PersonRecord``.
    """
    _bulk_upsert(
        session,
        PersonRecord,
        [{"tmdb_id": person_id, "name": name, **kwargs}],
        key=["tmdb_id"],
    )
    return _reload(session, PersonRecord, tmdb_id=person_id)


def upsert_movie(session: Session, movie_id: int, title: str, **kwargs):
    """Insert or update a movie, and return the row. Doesn't commit.

    Only the columns given are updated. ``kwargs`` are other columns of
    ``MovieRecord``.
    """
    _bulk_upsert(
        session,
        MovieRecord,
        [{"tmdb_id": movie_id, "title": title, **kwargs}],
        key=["tmdb_id"],
    )
    return _reload(session, MovieRecord, tmdb_id=movie_id)


def upsert_credit(
    session: Session,
    person_id: int,
    movie_id: int,
    character: Optional[str] = None,
    credit_order: Optional[int] = None,
):
    """Insert or update a credit, and return the row. Doesn't commit.

    The person and the movie must already be in the session's transaction or
    the database.
    """
    _bulk_upsert(
        session,
        CreditRecord,
        [
            {
                "person_id": person_id,
                "movie_id": movie_id,
                "character": character,
                "credit_order": credit_order,
            }
        ],
        key=["person_id", "movie_id"],
    )
    return _reload(session, CreditRecord, person_id=person_id, movie_id=movie_id)


# -- store API responses ------------------------------------------------------

# Both store functions write people, then movies, then credits. Keeping the
# table order the same in both, and key order within a table (see
# _bulk_upsert), is what keeps concurrent writers from deadlocking.


def store_person_movies(
    session: Session, person: Person, movies: List[MovieCreditRole]
):
    """Cache a person and their filmography (from get_person_movies), and commit."""
    now = utcnow()
    _bulk_upsert(
        session,
        PersonRecord,
        [
            {
                "tmdb_id": person.id,
                "name": person.name,
                "profile_path": person.profile_path,
                "popularity": person.popularity,
                "filmography_fetched_at": now,
            }
        ],
        key=["tmdb_id"],
        now=now,
    )
    _bulk_upsert(
        session,
        MovieRecord,
        [
            {
                "tmdb_id": m.id,
                "title": m.title,
                "release_date": m.release_date,
                "poster_path": m.poster_path,
                "popularity": m.popularity,
            }
            for m in movies
        ],
        key=["tmdb_id"],
        now=now,
    )
    _bulk_upsert(
        session,
        CreditRecord,
        [
            {
                "person_id": person.id,
                "movie_id": m.id,
                "character": m.character,
                "credit_order": m.order,
            }
            for m in movies
        ],
        key=["person_id", "movie_id"],
        now=now,
    )
    session.commit()


def store_movie_cast(session: Session, movie: Movie, cast: List[CastMember]):
    """Cache a movie and its cast (from get_movie_cast), and commit."""
    now = utcnow()
    _bulk_upsert(
        session,
        PersonRecord,
        [
            {
                "tmdb_id": c.id,
                "name": c.name,
                "profile_path": c.profile_path,
                "popularity": c.popularity,
            }
            for c in cast
        ],
        key=["tmdb_id"],
        now=now,
    )
    _bulk_upsert(
        session,
        MovieRecord,
        [
            {
                "tmdb_id": movie.id,
                "title": movie.title,
                "release_date": movie.release_date,
                "poster_path": movie.poster_path,
                "popularity": movie.popularity,
                "cast_fetched_at": now,
            }
        ],
        key=["tmdb_id"],
        now=now,
    )
    _bulk_upsert(
        session,
        CreditRecord,
        [
            {
                "person_id": c.id,
                "movie_id": movie.id,
                "character": c.character,
                "credit_order": c.order,
            }
            for c in cast
        ],
        key=["person_id", "movie_id"],
        now=now,
    )
    session.commit()


# -- read helpers -------------------------------------------------------------


def get_cached_person_movies(
    session: Session, person_id: int, since: Optional[datetime] = None
) -> Optional[List[CreditRecord]]:
    """Return cached credits for a person, or None if the person isn't cached.

    Each credit's ``movie`` is loaded in the same query.

    Args:
        session: The session to read with.
        person_id: The person's TMDb id.
        since: If given, credits fetched before it are left out.
    """
    if session.get(PersonRecord, person_id) is None:
        return None
    stmt = (
        select(CreditRecord)
        .where(CreditRecord.person_id == person_id)
        .options(joinedload(CreditRecord.movie))
    )
    if since is not None:
        stmt = stmt.where(CreditRecord.fetched_at >= since)
    return list(session.scalars(stmt))


def get_cached_movie_cast(
    session: Session, movie_id: int, since: Optional[datetime] = None
) -> Optional[List[CreditRecord]]:
    """Return cached credits for a movie, or None if the movie isn't cached.

    Each credit's ``person`` is loaded in the same query.

    Args:
        session: The session to read with.
        movie_id: The movie's TMDb id.
        since: If given, credits fetched before it are left out.
    """
    if session.get(MovieRecord, movie_id) is None:
        return None
    stmt = (
        select(CreditRecord)
        .where(CreditRecord.movie_id == movie_id)
        .options(joinedload(CreditRecord.person))
    )
    if since is not None:
        stmt = stmt.where(CreditRecord.fetched_at >= since)
    return list(session.scalars(stmt))


# -- expiry -------------------------------------------------------------------


def _locked_ids(column, *conditions):
    """The ids matching ``conditions``, locked in id order, skipping rows a
    writer holds.

    A row a writer holds is being refreshed, so it is not expired. Skipping it
    matters most for a movie or person: the writer is about to insert credits
    for it that the purge's "no credit refers to it" check cannot yet see, and
    deleting it would fail with a foreign-key violation. Skipping also means a
    purge never waits on a writer, and taking locks in id order keeps a purge's
    own locks in a fixed order. SQLite ignores the locking clause."""
    return (
        select(column)
        .where(*conditions)
        .order_by(column)
        .with_for_update(skip_locked=True)
    )


def purge_expired(engine: Engine, max_age: timedelta) -> Dict[str, int]:
    """Delete cached rows fetched more than ``max_age`` ago.

    art-graph never calls this itself: the service that owns the database
    decides when to run it.

    Credits go first, including a fresh credit whose person or movie has
    expired (it would otherwise keep that row alive), then movies and people
    that no credit still refers to. Each table is purged in its own short
    transaction. It is safe to run while writers are storing.

    Args:
        engine: The cache database.
        max_age: Rows fetched longer ago than this are deleted.

    Returns:
        The number of rows deleted from each table, keyed ``"credit"``,
        ``"movie"`` and ``"person"``.
    """
    if max_age <= timedelta(0):
        raise ValueError(f"max_age must be positive, not {max_age}")
    cutoff = utcnow() - max_age
    deleted = {}

    expired_person = select(PersonRecord.tmdb_id).where(
        PersonRecord.fetched_at < cutoff
    )
    expired_movie = select(MovieRecord.tmdb_id).where(MovieRecord.fetched_at < cutoff)
    with engine.begin() as conn:
        ids = _locked_ids(
            CreditRecord.id,
            or_(
                CreditRecord.fetched_at < cutoff,
                CreditRecord.person_id.in_(expired_person),
                CreditRecord.movie_id.in_(expired_movie),
            ),
        )
        deleted["credit"] = conn.execute(
            delete(CreditRecord).where(CreditRecord.id.in_(ids))
        ).rowcount

    for name, model, fk in (
        ("movie", MovieRecord, CreditRecord.movie_id),
        ("person", PersonRecord, CreditRecord.person_id),
    ):
        with engine.begin() as conn:
            ids = _locked_ids(
                model.tmdb_id,
                model.fetched_at < cutoff,
                ~exists().where(fk == model.tmdb_id),
            )
            deleted[name] = conn.execute(
                delete(model).where(model.tmdb_id.in_(ids))
            ).rowcount
    return deleted
