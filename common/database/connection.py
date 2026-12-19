"""Database connection and transaction management."""

import os
from contextlib import contextmanager
from sqlalchemy import create_engine

engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5
)


@contextmanager
def tx():
    """Yield a database connection with automatic transaction management."""
    with engine.begin() as conn:
        yield conn