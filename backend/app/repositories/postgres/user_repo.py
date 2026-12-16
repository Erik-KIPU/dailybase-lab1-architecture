"""PostgreSQL repository implementation for users."""
import psycopg

from backend.app.domain.errors import ErrNotFound
from backend.app.domain.models import User
from backend.app.repositories.postgres.db import DBTX, connection_scope, map_pg_error, normalize_pagination


class PostgresUserRepo:
    def __init__(self, db: DBTX) -> None:
        self._db = db

    @staticmethod
    def _row_to_user(row: tuple) -> User:
        return User(
            id=str(row[0]),
            email=row[1],
            password_hash=row[2],
            role=row[3],
            full_name=row[4],
            is_active=row[5],
            created_at=row[6],
        )

    def create(self, user: User) -> User:
        sql = """
            INSERT INTO users (email, password_hash, role, full_name, is_active)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, email, password_hash, role, full_name, is_active, created_at
        """
        normalized_email = user.email.strip().lower()
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        sql,
                        (normalized_email, user.password_hash, user.role, user.full_name, user.is_active),
                    )
                    row = cur.fetchone()
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        assert row is not None
        return self._row_to_user(row)

    def get_by_id(self, user_id: str) -> User:
        sql = """
            SELECT id, email, password_hash, role, full_name, is_active, created_at
            FROM users
            WHERE id = %s
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (user_id,))
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound(f'user {user_id} not found')
        return self._row_to_user(row)

    def get_by_email(self, email: str) -> User:
        sql = """
            SELECT id, email, password_hash, role, full_name, is_active, created_at
            FROM users
            WHERE email = %s
        """
        normalized_email = email.strip().lower()
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (normalized_email,))
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound('user not found')
        return self._row_to_user(row)

    def list(self, limit: int = 20, offset: int = 0) -> list[User]:
        safe_limit, safe_offset = normalize_pagination(limit, offset)
        sql = """
            SELECT id, email, password_hash, role, full_name, is_active, created_at
            FROM users
            ORDER BY created_at DESC, id ASC
            LIMIT %s OFFSET %s
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (safe_limit, safe_offset))
                    rows = cur.fetchall()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        return [self._row_to_user(row) for row in rows]

    def delete(self, user_id: str) -> None:
        sql = 'DELETE FROM users WHERE id = %s'
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (user_id,))
                    affected = cur.rowcount
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if affected == 0:
            raise ErrNotFound(f'user {user_id} not found')
