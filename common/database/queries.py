"""Common database query helpers."""

from sqlalchemy import text


def one(conn, sql, **params):
    """Execute query and return single row as dict, or None."""
    return conn.execute(text(sql), params).mappings().first()


def all_rows(conn, sql, **params):
    """Execute query and return all rows as list of dicts."""
    return [dict(row) for row in conn.execute(text(sql), params).mappings()]


def execute(conn, sql, **params):
    """Execute SQL statement and return result proxy."""
    return conn.execute(text(sql), params)


def scalar(conn, sql, **params):
    """Execute query and return single scalar value."""
    return conn.execute(text(sql), params).scalar()