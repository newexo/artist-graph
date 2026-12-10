"""Create the cache tables, upgrading a cache written by an older version.

The cache holds nothing that cannot be fetched from TMDb again, so a stale
schema is replaced rather than migrated.
"""

import logging

from sqlalchemy import Engine, inspect

from .orm_models import Base

logger = logging.getLogger(__name__)

_CREDIT_KEY = {"person_id", "movie_id"}


def _credit_has_unique_pair(engine: Engine) -> bool:
    inspector = inspect(engine)
    unique = list(inspector.get_unique_constraints("credit"))
    unique += [i for i in inspector.get_indexes("credit") if i.get("unique")]
    return any(set(u["column_names"]) == _CREDIT_KEY for u in unique)


def _columns_differ(engine: Engine) -> bool:
    inspector = inspect(engine)
    for name, table in Base.metadata.tables.items():
        if not inspector.has_table(name):
            continue
        existing = {c["name"] for c in inspector.get_columns(name)}
        if existing != set(table.columns.keys()):
            return True
    return False


def _is_stale(engine: Engine) -> bool:
    if not inspect(engine).has_table("credit"):
        return False
    return not _credit_has_unique_pair(engine) or _columns_differ(engine)


def ensure_schema(engine: Engine) -> None:
    """Create the cache tables, recreating them if an older version wrote them.

    create_all never alters an existing table. A credit table made before the
    uniqueness constraint keeps allowing duplicate (person, movie) rows, and
    adding the constraint would fail on the duplicates already stored; a table
    without the fetch timestamps cannot be expired. Either way, drop and
    recreate.

    On Postgres the caller should serialise this across instances (for example
    with an advisory lock); the drop and create are not safe to race.
    """
    if _is_stale(engine):
        logger.warning(
            "TMDb cache tables were written by an older version of art-graph; "
            "dropping and recreating them. Cached data is refetched from TMDb "
            "on demand."
        )
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
