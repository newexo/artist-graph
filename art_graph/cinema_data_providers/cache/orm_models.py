"""SQLAlchemy models of the TMDb cache tables."""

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
    """The declarative base for the cache tables."""


class PersonRecord(Base):
    """A cached TMDb person."""

    __tablename__ = "person"

    tmdb_id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    profile_path = Column(String, nullable=True)
    popularity = Column(Float, default=0.0)
    # When this row was last fetched from TMDb. Readers ignore rows older than
    # their max_age, and purge_expired deletes them.
    fetched_at = Column(DateTime, default=utcnow, nullable=False)
    # When the person's whole filmography was last fetched, or null if never.
    # Storing someone else's cast refreshes fetched_at but not this.
    filmography_fetched_at = Column(DateTime, nullable=True)

    credits = relationship("CreditRecord", back_populates="person")


class MovieRecord(Base):
    """A cached TMDb movie."""

    __tablename__ = "movie"

    tmdb_id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    release_date = Column(Date, nullable=True)
    poster_path = Column(String, nullable=True)
    popularity = Column(Float, default=0.0)
    # As on PersonRecord.
    fetched_at = Column(DateTime, default=utcnow, nullable=False)
    # When the movie's whole cast was last fetched, or null if never. Storing
    # someone's filmography refreshes fetched_at but not this.
    cast_fetched_at = Column(DateTime, nullable=True)

    credits = relationship("CreditRecord", back_populates="movie")


class CreditRecord(Base):
    """A cached acting credit: one person in one movie."""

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
    # As on PersonRecord.
    fetched_at = Column(DateTime, default=utcnow, nullable=False)

    person = relationship("PersonRecord", back_populates="credits")
    movie = relationship("MovieRecord", back_populates="credits")
