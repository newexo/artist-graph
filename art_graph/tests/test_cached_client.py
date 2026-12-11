"""Tests for CachedTMDbClient — verifies cache hit/miss behavior.

Uses an in-memory SQLite DB and patches the parent TMDbClient API methods
so no real HTTP calls are made.
"""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
import sqlalchemy
from sqlalchemy.pool import StaticPool

from art_graph.cinema_data_providers.cache.cached_client import CachedTMDbClient
from art_graph.cinema_data_providers.cache.orm_models import (
    Base,
    MovieRecord,
    PersonRecord,
)
from art_graph.cinema_data_providers.tmdb.config import TMDbConfig
from art_graph.cinema_data_providers.tmdb_models import (
    CastMember,
    Movie,
    MovieCreditRole,
    Person,
)


@pytest.fixture
def engine():
    # The client does its database work in worker threads, so every thread must
    # share the one in-memory database.
    eng = sqlalchemy.create_engine(
        "sqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=eng)
    return eng


@pytest.fixture
def config():
    return TMDbConfig(api_key="test-key")


MAX_AGE = timedelta(days=90)


@pytest.fixture
def client(config, engine):
    return CachedTMDbClient(config, engine=engine, max_age=MAX_AGE)


PERSON = Person(id=6193, name="Leonardo DiCaprio", popularity=80.0)
MOVIES = [
    MovieCreditRole(
        id=27205,
        title="Inception",
        release_date=date(2010, 7, 16),
        popularity=90.0,
        character="Cobb",
        order=0,
    ),
    MovieCreditRole(
        id=597,
        title="Titanic",
        release_date=date(1997, 12, 19),
        popularity=85.0,
        character="Jack Dawson",
        order=0,
    ),
]

MOVIE = Movie(
    id=27205, title="Inception", release_date=date(2010, 7, 16), popularity=90.0
)
CAST = [
    CastMember(
        id=6193, name="Leonardo DiCaprio", character="Cobb", order=0, popularity=80.0
    ),
    CastMember(
        id=24045,
        name="Joseph Gordon-Levitt",
        character="Arthur",
        order=1,
        popularity=50.0,
    ),
]


class TestGetPersonMovies:
    @pytest.mark.asyncio
    async def test_cache_miss_calls_api(self, client):
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ) as mock_api,
            patch.object(
                client,
                "get_person_details",
                new_callable=AsyncMock,
                return_value=PERSON,
            ),
        ):
            result = await client.get_person_movies(6193)
            mock_api.assert_called_once_with(6193, limit=20)
            assert len(result) == 2

    @pytest.mark.asyncio
    async def test_cache_hit_skips_api(self, client):
        # Populate cache
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ),
            patch.object(
                client,
                "get_person_details",
                new_callable=AsyncMock,
                return_value=PERSON,
            ),
        ):
            await client.get_person_movies(6193)

        # Second call with trust_cache=True should hit cache
        with patch.object(
            client.__class__.__bases__[0],
            "get_person_movies",
            new_callable=AsyncMock,
        ) as mock_api:
            result = await client.get_person_movies(6193, trust_cache=True)
            mock_api.assert_not_called()
            assert len(result) == 2
            titles = {m.title for m in result}
            assert titles == {"Inception", "Titanic"}

    @pytest.mark.asyncio
    async def test_cached_results_sorted_by_popularity(self, client):
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ),
            patch.object(
                client,
                "get_person_details",
                new_callable=AsyncMock,
                return_value=PERSON,
            ),
        ):
            await client.get_person_movies(6193)

        with patch.object(
            client.__class__.__bases__[0],
            "get_person_movies",
            new_callable=AsyncMock,
        ):
            result = await client.get_person_movies(6193, trust_cache=True)
            assert result[0].title == "Inception"  # popularity 90
            assert result[1].title == "Titanic"  # popularity 85

    @pytest.mark.asyncio
    async def test_default_does_not_trust_cache(self, client):
        """get_person_movies defaults to trust_cache=False, always hitting API."""
        # Populate cache
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ),
            patch.object(
                client,
                "get_person_details",
                new_callable=AsyncMock,
                return_value=PERSON,
            ),
        ):
            await client.get_person_movies(6193)

        # Default call (trust_cache=False) should still hit API
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ) as mock_api,
            patch.object(
                client,
                "get_person_details",
                new_callable=AsyncMock,
                return_value=PERSON,
            ),
        ):
            await client.get_person_movies(6193)
            mock_api.assert_called_once()

    @pytest.mark.asyncio
    async def test_incidental_person_not_trusted(self, client):
        """A person added via store_movie_cast should not be a cache hit."""
        # Store a movie cast — this creates person records incidentally
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ),
            patch.object(
                client,
                "search_movie_by_id",
                new_callable=AsyncMock,
                return_value=MOVIE,
            ),
        ):
            await client.get_movie_cast(27205)

        # Asking for person movies with trust_cache=True should still miss,
        # because the filmography was never fetched
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ) as mock_api,
            patch.object(
                client,
                "get_person_details",
                new_callable=AsyncMock,
                return_value=PERSON,
            ),
        ):
            await client.get_person_movies(6193, trust_cache=True)
            mock_api.assert_called_once()


class TestGetMovieCast:
    @pytest.mark.asyncio
    async def test_cache_miss_calls_api(self, client):
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ) as mock_api,
            patch.object(
                client,
                "search_movie_by_id",
                new_callable=AsyncMock,
                return_value=MOVIE,
            ),
        ):
            result = await client.get_movie_cast(27205)
            mock_api.assert_called_once_with(27205)
            assert len(result) == 2

    @pytest.mark.asyncio
    async def test_cache_hit_skips_api(self, client):
        # Populate cache
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ),
            patch.object(
                client,
                "search_movie_by_id",
                new_callable=AsyncMock,
                return_value=MOVIE,
            ),
        ):
            await client.get_movie_cast(27205)

        # Second call should hit cache
        with patch.object(
            client.__class__.__bases__[0],
            "get_movie_cast",
            new_callable=AsyncMock,
        ) as mock_api:
            result = await client.get_movie_cast(27205)
            mock_api.assert_not_called()
            assert len(result) == 2
            names = {c.name for c in result}
            assert names == {"Leonardo DiCaprio", "Joseph Gordon-Levitt"}

    @pytest.mark.asyncio
    async def test_trust_cache_false_skips_cache(self, client):
        """get_movie_cast with trust_cache=False always hits API."""
        # Populate cache
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ),
            patch.object(
                client,
                "search_movie_by_id",
                new_callable=AsyncMock,
                return_value=MOVIE,
            ),
        ):
            await client.get_movie_cast(27205)

        # Call with trust_cache=False should still hit API
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ) as mock_api,
            patch.object(
                client,
                "search_movie_by_id",
                new_callable=AsyncMock,
                return_value=MOVIE,
            ),
        ):
            await client.get_movie_cast(27205, trust_cache=False)
            mock_api.assert_called_once()

    @pytest.mark.asyncio
    async def test_incidental_movie_not_trusted(self, client):
        """A movie added via store_person_movies should not be a cast cache hit."""
        # Store a person's filmography — this creates movie records incidentally
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ),
            patch.object(
                client,
                "get_person_details",
                new_callable=AsyncMock,
                return_value=PERSON,
            ),
        ):
            await client.get_person_movies(6193)

        # Asking for movie cast should miss — the cast was never fetched
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ) as mock_api,
            patch.object(
                client,
                "search_movie_by_id",
                new_callable=AsyncMock,
                return_value=MOVIE,
            ),
        ):
            await client.get_movie_cast(27205)
            mock_api.assert_called_once()


class TestDatabaseWorkIsOffTheEventLoop:
    """The cache's database calls must not run on the caller's event loop."""

    @pytest.mark.asyncio
    async def test_reads_and_writes_run_in_a_worker_thread(self, client, monkeypatch):
        import threading

        from art_graph.cinema_data_providers.cache import cached_client

        loop_thread = threading.get_ident()
        seen = {}

        def spy(name, real):
            def wrapper(*args, **kwargs):
                seen[name] = threading.get_ident()
                return real(*args, **kwargs)

            monkeypatch.setattr(cached_client, name, wrapper)

        for name in (
            "store_person_movies",
            "get_cached_person_movies",
            "store_movie_cast",
            "get_cached_movie_cast",
        ):
            spy(name, getattr(cached_client, name))

        with (
            patch(
                "art_graph.cinema_data_providers.tmdb.client.TMDbClient.get_person_movies",
                new_callable=AsyncMock,
                return_value=MOVIES,
            ),
            patch(
                "art_graph.cinema_data_providers.tmdb.client.TMDbClient.get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ),
            patch.object(client, "search_person_by_id", return_value=PERSON),
            patch.object(client, "search_movie_by_id", return_value=MOVIE),
        ):
            await client.get_person_movies(PERSON.id)
            await client.get_person_movies(PERSON.id, trust_cache=True)
            await client.get_movie_cast(MOVIE.id)
            await client.get_movie_cast(MOVIE.id)

        assert set(seen) == {
            "store_person_movies",
            "get_cached_person_movies",
            "store_movie_cast",
            "get_cached_movie_cast",
        }
        assert all(thread != loop_thread for thread in seen.values()), seen


def _age(engine, model, column, tmdb_id):
    old = datetime.now(timezone.utc).replace(tzinfo=None) - MAX_AGE - timedelta(days=1)
    with engine.begin() as conn:
        conn.execute(
            sqlalchemy.update(model)
            .where(model.tmdb_id == tmdb_id)
            .values({column: old})
        )


def _patched_person_movies(client, mock_api=None):
    return (
        patch.object(
            client.__class__.__bases__[0],
            "get_person_movies",
            new_callable=AsyncMock,
            return_value=MOVIES,
        )
        if mock_api is None
        else mock_api,
        patch.object(
            client, "get_person_details", new_callable=AsyncMock, return_value=PERSON
        ),
    )


class TestMaxAge:
    def test_max_age_is_required(self, config, engine):
        with pytest.raises(TypeError):
            CachedTMDbClient(config, engine=engine)

    @pytest.mark.parametrize("bad", [timedelta(0), timedelta(days=-1)])
    def test_max_age_must_be_positive(self, config, engine, bad):
        with pytest.raises(ValueError):
            CachedTMDbClient(config, engine=engine, max_age=bad)

    def test_a_long_max_age_is_allowed(self, config, engine):
        CachedTMDbClient(config, engine=engine, max_age=timedelta(days=3650))

    @pytest.mark.asyncio
    async def test_an_expired_filmography_is_a_miss(self, client, engine):
        api, details = _patched_person_movies(client)
        with api, details:
            await client.get_person_movies(6193)
        _age(engine, PersonRecord, "filmography_fetched_at", 6193)

        api, details = _patched_person_movies(client)
        with api as mock_api, details:
            await client.get_person_movies(6193, trust_cache=True)
            mock_api.assert_called_once()

    @pytest.mark.asyncio
    async def test_a_refreshed_person_row_does_not_refresh_the_filmography(
        self, client, engine
    ):
        """Fetching a cast rewrites the person row, not their filmography."""
        api, details = _patched_person_movies(client)
        with api, details:
            await client.get_person_movies(6193)
        _age(engine, PersonRecord, "filmography_fetched_at", 6193)
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ),
            patch.object(
                client, "search_movie_by_id", new_callable=AsyncMock, return_value=MOVIE
            ),
        ):
            await client.get_movie_cast(27205)

        api, details = _patched_person_movies(client)
        with api as mock_api, details:
            await client.get_person_movies(6193, trust_cache=True)
            mock_api.assert_called_once()

    @pytest.mark.asyncio
    async def test_an_expired_cast_is_a_miss(self, client, engine):
        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ),
            patch.object(
                client, "search_movie_by_id", new_callable=AsyncMock, return_value=MOVIE
            ),
        ):
            await client.get_movie_cast(27205)
        _age(engine, MovieRecord, "cast_fetched_at", 27205)

        with (
            patch.object(
                client.__class__.__bases__[0],
                "get_movie_cast",
                new_callable=AsyncMock,
                return_value=CAST,
            ) as mock_api,
            patch.object(
                client, "search_movie_by_id", new_callable=AsyncMock, return_value=MOVIE
            ),
        ):
            await client.get_movie_cast(27205)
            mock_api.assert_called_once()
