import sqlalchemy


def get_engine(absolute_path) -> sqlalchemy.Engine:
    """A SQLite engine for the database file at ``absolute_path``."""
    return sqlalchemy.create_engine(f"sqlite:////{absolute_path}")
