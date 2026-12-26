"""Small synchronous MySQL helper layer for API handlers."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from functools import cache
from typing import Any, cast

import pymysql
from pymysql.cursors import DictCursor

from .config import DB_CONFIG


def get_connection() -> pymysql.connections.Connection:
    return pymysql.connect(**DB_CONFIG)


@contextmanager
def db_cursor(dict_cursor: bool = True) -> Iterator[tuple[Any, Any]]:
    conn = get_connection()
    cursor = conn.cursor(DictCursor if dict_cursor else None)
    try:
        yield conn, cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


# Keep all reads of a composite response on one MySQL snapshot. Open lazily,
# and never share connections between FastAPI worker threads or requests.
_reader: ContextVar[Callable[[], Any] | None] = ContextVar("reader", default=None)


@contextmanager
def read_snapshot() -> Iterator[None]:
    with ExitStack() as stack:

        @cache
        def cursor():
            return stack.enter_context(db_cursor())[1]

        token = _reader.set(cursor)
        try:
            yield
        finally:
            _reader.reset(token)


@contextmanager
def _read_cursor() -> Iterator[Any]:
    reader = _reader.get()
    if reader is not None:
        yield reader()
    else:
        with db_cursor() as (_, cursor):
            yield cursor


def fetch_one(sql: str, params: Any | None = None) -> dict[str, Any] | None:
    with _read_cursor() as cursor:
        cursor.execute(sql, params)
        return cast(dict[str, Any] | None, cursor.fetchone())


def fetch_all(sql: str, params: Any | None = None) -> list[dict[str, Any]]:
    with _read_cursor() as cursor:
        cursor.execute(sql, params)
        return cast(list[dict[str, Any]], list(cursor.fetchall()))


def execute(sql: str, params: Any | None = None) -> int:
    with db_cursor() as (_, cursor):
        affected = cursor.execute(sql, params)
        return 0 if affected is None else int(affected)


def executemany(sql: str, params: Iterable[tuple[Any, ...]]) -> int:
    with db_cursor() as (_, cursor):
        affected = cursor.executemany(sql, params)
        return 0 if affected is None else int(affected)
