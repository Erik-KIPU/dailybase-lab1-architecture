"""PostgreSQL repository implementation for lessons (including transactional overlap check)."""
from datetime import datetime, timedelta

import psycopg
from psycopg_pool import ConnectionPool

from backend.app.domain.errors import ErrConflict, ErrNotFound
from backend.app.domain.models import Lesson
from backend.app.repositories.postgres.db import (
    DBTX,
    connection_scope,
    map_pg_error,
    normalize_pagination,
    with_tx,
)


class PostgresLessonRepo:
    def __init__(self, db: DBTX) -> None:
        self._db = db

    @staticmethod
    def _row_to_lesson(row: tuple) -> Lesson:
        return Lesson(
            id=str(row[0]),
            teacher_id=str(row[1]),
            student_id=str(row[2]),
            subject_id=str(row[3]),
            starts_at=row[4],
            duration_minutes=row[5],
            status=row[6],
            teacher_notes=row[7],
            created_at=row[8],
        )

    def _insert_with_conn(self, conn: psycopg.Connection, lesson: Lesson) -> Lesson:
        sql = """
            INSERT INTO lessons (
                teacher_id, student_id, subject_id, starts_at,
                duration_minutes, status, teacher_notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, teacher_id, student_id, subject_id, starts_at,
                      duration_minutes, status, teacher_notes, created_at
        """
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    lesson.teacher_id,
                    lesson.student_id,
                    lesson.subject_id,
                    lesson.starts_at,
                    lesson.duration_minutes,
                    lesson.status,
                    lesson.teacher_notes,
                ),
            )
            row = cur.fetchone()
        assert row is not None
        return self._row_to_lesson(row)

    def create(self, lesson: Lesson) -> Lesson:
        try:
            with connection_scope(self._db) as conn:
                created = self._insert_with_conn(conn, lesson)
                if not isinstance(self._db, psycopg.Connection):
                    conn.commit()
                return created
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc

    def create_checked_tx(self, pool: ConnectionPool, lesson: Lesson) -> Lesson:
        """Atomically lock the teacher row, verify no overlapping lesson exists, and insert."""
        def _tx(tx: psycopg.Connection) -> Lesson:
            try:
                with tx.cursor() as cur:
                    cur.execute('SELECT id FROM users WHERE id = %s FOR UPDATE', (lesson.teacher_id,))
                    if cur.fetchone() is None:
                        raise ErrNotFound(f'teacher {lesson.teacher_id} not found')
                tx_repo = PostgresLessonRepo(tx)
                if tx_repo.has_overlap(lesson.teacher_id, lesson.starts_at, lesson.duration_minutes):
                    raise ErrConflict('teacher already has an overlapping lesson in this time interval')
                return tx_repo._insert_with_conn(tx, lesson)
            except psycopg.Error as exc:
                raise map_pg_error(exc) from exc

        return with_tx(pool, _tx)

    def get_by_id(self, lesson_id: str) -> Lesson:
        sql = """
            SELECT id, teacher_id, student_id, subject_id, starts_at,
                   duration_minutes, status, teacher_notes, created_at
            FROM lessons
            WHERE id = %s
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (lesson_id,))
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound(f'lesson {lesson_id} not found')
        return self._row_to_lesson(row)

    def list(
        self,
        limit: int = 20,
        offset: int = 0,
        *,
        teacher_id: str | None = None,
        student_id: str | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> list[Lesson]:
        safe_limit, safe_offset = normalize_pagination(limit, offset)
        clauses: list[str] = []
        params: list[object] = []
        if teacher_id is not None:
            clauses.append('teacher_id = %s')
            params.append(teacher_id)
        if student_id is not None:
            clauses.append('student_id = %s')
            params.append(student_id)
        if from_dt is not None:
            clauses.append('starts_at >= %s')
            params.append(from_dt)
        if to_dt is not None:
            clauses.append('starts_at < %s')
            params.append(to_dt)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
        sql = f"""
            SELECT id, teacher_id, student_id, subject_id, starts_at,
                   duration_minutes, status, teacher_notes, created_at
            FROM lessons
            {where_sql}
            ORDER BY starts_at ASC, id ASC
            LIMIT %s OFFSET %s
        """
        params.extend([safe_limit, safe_offset])
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, tuple(params))
                    rows = cur.fetchall()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        return [self._row_to_lesson(row) for row in rows]

    def count(
        self,
        *,
        teacher_id: str | None = None,
        student_id: str | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> int:
        clauses: list[str] = []
        params: list[object] = []
        if teacher_id is not None:
            clauses.append('teacher_id = %s')
            params.append(teacher_id)
        if student_id is not None:
            clauses.append('student_id = %s')
            params.append(student_id)
        if from_dt is not None:
            clauses.append('starts_at >= %s')
            params.append(from_dt)
        if to_dt is not None:
            clauses.append('starts_at < %s')
            params.append(to_dt)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
        sql = f'SELECT COUNT(*) FROM lessons {where_sql}'
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, tuple(params))
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        return int(row[0]) if row else 0

    def has_overlap(
        self,
        teacher_id: str,
        starts_at: datetime,
        duration_minutes: int,
        *,
        exclude_lesson_id: str | None = None,
    ) -> bool:
        ends_at = starts_at + timedelta(minutes=duration_minutes)
        clauses = [
            'teacher_id = %s',
            "status <> 'cancelled'",
            'starts_at < %s',
            '(starts_at + make_interval(mins => duration_minutes)) > %s',
        ]
        params: list[object] = [teacher_id, ends_at, starts_at]
        if exclude_lesson_id is not None:
            clauses.append('id <> %s')
            params.append(exclude_lesson_id)
        sql = f"SELECT 1 FROM lessons WHERE {' AND '.join(clauses)} LIMIT 1"
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, tuple(params))
                    return cur.fetchone() is not None
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc

    def update(self, lesson: Lesson) -> Lesson:
        sql = """
            UPDATE lessons
            SET student_id = %s, subject_id = %s, starts_at = %s,
                duration_minutes = %s, status = %s, teacher_notes = %s
            WHERE id = %s
            RETURNING id, teacher_id, student_id, subject_id, starts_at,
                      duration_minutes, status, teacher_notes, created_at
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        sql,
                        (
                            lesson.student_id,
                            lesson.subject_id,
                            lesson.starts_at,
                            lesson.duration_minutes,
                            lesson.status,
                            lesson.teacher_notes,
                            lesson.id,
                        ),
                    )
                    row = cur.fetchone()
                if not isinstance(self._db, psycopg.Connection):
                    conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound(f'lesson {lesson.id} not found')
        return self._row_to_lesson(row)

    def delete(self, lesson_id: str) -> None:
        sql = 'DELETE FROM lessons WHERE id = %s'
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (lesson_id,))
                    affected = cur.rowcount
                if not isinstance(self._db, psycopg.Connection):
                    conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if affected == 0:
            raise ErrNotFound(f'lesson {lesson_id} not found')
