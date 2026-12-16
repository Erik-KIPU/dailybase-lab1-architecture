"""Shared PostgreSQL DBTX abstraction, error mapping, and transaction helper."""
from contextlib import contextmanager
from typing import Callable, Iterator, TypeVar, Union

import psycopg
from psycopg import errors as pg_errors
from psycopg_pool import ConnectionPool

from backend.app.domain.errors import ErrAlreadyExists, ErrConflict, ErrInvalidInput

DBTX = Union[ConnectionPool, psycopg.Connection]
T = TypeVar('T')


@contextmanager
def connection_scope(db: DBTX) -> Iterator[psycopg.Connection]:
    """Yield a psycopg.Connection from either a ConnectionPool or an active transaction."""
    if isinstance(db, psycopg.Connection):
        yield db
    else:
        with db.connection() as conn:
            yield conn


def normalize_pagination(limit: int, offset: int) -> tuple[int, int]:
    """Clamp pagination parameters deterministically."""
    safe_limit = 20 if limit <= 0 or limit > 100 else limit
    safe_offset = max(0, offset)
    return safe_limit, safe_offset


def map_pg_error(exc: Exception) -> Exception:
    """Translate PostgreSQL SQLSTATE errors into driver-agnostic domain errors."""
    if isinstance(exc, pg_errors.UniqueViolation) or getattr(exc, 'sqlstate', None) == '23505':
        diag = getattr(exc, 'diag', None)
        constraint = getattr(diag, 'constraint_name', None) or 'unique constraint'
        return ErrAlreadyExists(f'duplicate value violates {constraint}')
    if isinstance(exc, pg_errors.ForeignKeyViolation) or getattr(exc, 'sqlstate', None) == '23503':
        diag = getattr(exc, 'diag', None)
        constraint = getattr(diag, 'constraint_name', None) or 'foreign key constraint'
        return ErrConflict(f'reference conflict on {constraint}')
    if isinstance(exc, (pg_errors.CheckViolation, pg_errors.InvalidTextRepresentation)) or getattr(
        exc, 'sqlstate', None
    ) in ('23514', '22P02'):
        return ErrInvalidInput('invalid field format or constraint violation')
    return exc


def with_tx(pool: ConnectionPool, fn: Callable[[psycopg.Connection], T]) -> T:
    """Execute fn inside an ACID transaction: COMMIT on success, ROLLBACK on error."""
    with pool.connection() as conn:
        with conn.transaction():
            return fn(conn)
