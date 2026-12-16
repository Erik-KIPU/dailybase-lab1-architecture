"""PostgreSQL repository implementation for subjects."""
import psycopg

from backend.app.domain.errors import ErrNotFound
from backend.app.domain.models import Subject
from backend.app.repositories.postgres.db import DBTX, connection_scope, map_pg_error, normalize_pagination


class PostgresSubjectRepo:
    def __init__(self, db: DBTX) -> None:
        self._db = db

    @staticmethod
    def _row_to_subject(row: tuple) -> Subject:
        return Subject(
            id=str(row[0]),
            name=row[1],
            description=row[2],
            is_active=row[3],
            created_at=row[4],
        )

    def create(self, subject: Subject) -> Subject:
        sql = """
            INSERT INTO subjects (name, description, is_active)
            VALUES (%s, %s, %s)
            RETURNING id, name, description, is_active, created_at
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (subject.name, subject.description, subject.is_active))
                    row = cur.fetchone()
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        assert row is not None
        return self._row_to_subject(row)

    def get_by_id(self, subject_id: str) -> Subject:
        sql = """
            SELECT id, name, description, is_active, created_at
            FROM subjects
            WHERE id = %s
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (subject_id,))
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound(f'subject {subject_id} not found')
        return self._row_to_subject(row)

    def list(self, limit: int = 20, offset: int = 0) -> list[Subject]:
        safe_limit, safe_offset = normalize_pagination(limit, offset)
        sql = """
            SELECT id, name, description, is_active, created_at
            FROM subjects
            ORDER BY id ASC
            LIMIT %s OFFSET %s
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (safe_limit, safe_offset))
                    rows = cur.fetchall()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        return [self._row_to_subject(row) for row in rows]

    def count(self) -> int:
        sql = 'SELECT COUNT(*) FROM subjects'
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        return int(row[0]) if row else 0

    def update(self, subject: Subject) -> Subject:
        sql = """
            UPDATE subjects
            SET name = %s, description = %s, is_active = %s
            WHERE id = %s
            RETURNING id, name, description, is_active, created_at
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        sql,
                        (subject.name, subject.description, subject.is_active, subject.id),
                    )
                    row = cur.fetchone()
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound(f'subject {subject.id} not found')
        return self._row_to_subject(row)

    def delete(self, subject_id: str) -> None:
        sql = 'DELETE FROM subjects WHERE id = %s'
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (subject_id,))
                    affected = cur.rowcount
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if affected == 0:
            raise ErrNotFound(f'subject {subject_id} not found')
