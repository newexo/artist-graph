from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utcnow() -> datetime:
    """The current time in UTC, without a time zone.

    Fetch timestamps are stored naive, always in UTC, because SQLite does not
    keep a time zone; storing them the same way on every backend keeps
    comparisons in SQL simple.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


# Every cached row records when it was last fetched from TMDb, so that data can
# be expired: readers ignore rows older than their max_age, and purge_expired
# deletes them. A person's filmography and a movie's cast also record when
# they were fetched in full; refreshing the person or movie row on its own (as
# storing someone else's cast or filmography does) does not refresh those.


class PersonRecord(Base):
    __tablename__ = "person"

    tmdb_id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    profile_path = Column(String, nullable=True)
    popularity = Column(Float, default=0.0)
    fetched_at = Column(DateTime, default=utcnow, nullable=False)
    filmography_fetched_at = Column(DateTime, nullable=True)

    credits = relationship("CreditRecord", back_populates="person")


class MovieRecord(Base):
    __tablename__ = "movie"

    tmdb_id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    release_date = Column(Date, nullable=True)
    poster_path = Column(String, nullable=True)
    popularity = Column(Float, default=0.0)
    fetched_at = Column(DateTime, default=utcnow, nullable=False)
    cast_fetched_at = Column(DateTime, nullable=True)

    credits = relationship("CreditRecord", back_populates="movie")


class CreditRecord(Base):
    __tablename__ = "credit"
    # One credit per (person, movie). Concurrent writers rely on this to make
    # their upserts converge instead of both inserting the same credit.
    __table_args__ = (
        UniqueConstraint("person_id", "movie_id", name="uq_credit_person_movie"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    person_id = Column(
        Integer, ForeignKey("person.tmdb_id"), nullable=False, index=True
    )
    movie_id = Column(Integer, ForeignKey("movie.tmdb_id"), nullable=False, index=True)
    character = Column(String, nullable=True)
    credit_order = Column(Integer, nullable=True)
    fetched_at = Column(DateTime, default=utcnow, nullable=False)

    person = relationship("PersonRecord", back_populates="credits")
    movie = relationship("MovieRecord", back_populates="credits")
