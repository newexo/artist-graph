"""Async HTTP client for the TMDb API.

Returns the rich pydantic models defined in ``tmdb_models``. Image paths are
returned as raw TMDb paths; callers can prefix them with ``config.image_base``
or ``config.backdrop_base`` via ``build_image_url``.
"""

from typing import List, Optional

import httpx

from ..tmdb_models import (
    CastMember,
    Movie,
    MovieCreditRole,
    MovieCredits,
    Person,
    PersonMovieCredits,
)
from .config import TMDbConfig


class TMDbClient:
    """Fetches people, movies and credits from the TMDb API.

    Every call makes one HTTP request. Nothing is cached; see
    ``CachedTMDbClient`` for that.
    """

    def __init__(self, config: TMDbConfig):
        self.config = config

    async def _get(self, path: str, params: Optional[dict] = None) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.config.base_url}{path}",
                params={"api_key": self.config.api_key, **(params or {})},
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            return response.json()

    async def search_person(self, name: str) -> Optional[Person]:
        """The best match for ``name``, or None if TMDb finds nobody."""
        data = await self._get("/search/person", {"query": name})
        results = data.get("results", [])
        if not results:
            return None
        return Person(**results[0])

    async def get_person_movies(
        self, person_id: int, limit: int = 20
    ) -> List[MovieCreditRole]:
        """The movies a person acted in, most popular first.

        Args:
            person_id: The person's TMDb id.
            limit: The most movies to return.
        """
        data = await self._get(f"/person/{person_id}/movie_credits")
        credits = PersonMovieCredits(**data)
        credits.cast.sort(key=lambda m: m.popularity, reverse=True)
        return credits.cast[:limit]

    async def search_movie(self, title: str) -> Optional[Movie]:
        """The best match for ``title``, or None if TMDb finds nothing."""
        results = await self.search_movies(title)
        return results[0] if results else None

    async def search_movies(self, title: str) -> List[Movie]:
        """The first page of movies matching ``title``, best match first."""
        data = await self._get("/search/movie", {"query": title})
        return [Movie(**m) for m in data.get("results", [])]

    async def get_movie_cast(self, movie_id: int) -> List[CastMember]:
        """A movie's cast, in billing order."""
        credits = await self.get_movie_credits(movie_id)
        return credits.cast

    async def get_movie_credits(self, movie_id: int) -> MovieCredits:
        """A movie's cast and crew."""
        data = await self._get(f"/movie/{movie_id}/credits")
        return MovieCredits(**data)

    async def get_person_details(self, person_id: int) -> Optional[Person]:
        """A person's details, or None if the request fails for any reason."""
        try:
            data = await self._get(f"/person/{person_id}")
            return Person(**data)
        except Exception:
            return None

    async def get_popular_people(self, page: int = 1) -> List[Person]:
        """One page of TMDb's list of currently popular people."""
        data = await self._get("/person/popular", {"page": page})
        return [Person(**p) for p in data.get("results", [])]
