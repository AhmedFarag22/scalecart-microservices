import os
from contextlib import contextmanager
from sqlalchemy import create_engine, text

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True, pool_size=5, max_overflow=5)

@contextmanager
def tx():
    with engine.begin() as conn:
        yield conn

def one(conn, sql, **params):
    return conn.execute(text(sql), params).mappings().first()

def all_rows(conn, sql, **params):
    return [dict(row) for row in conn.execute(text(sql), params).mappings()]

def execute(conn, sql, **params):
    return conn.execute(text(sql), params)

def scalar(conn, sql, **params):
    return conn.execute(text(sql), params).scalar()
