"""PostgreSQL repository implementation for students."""
import psycopg

from backend.app.domain.errors import ErrNotFound
from backend.app.domain.models import Student
from backend.app.repositories.postgres.db import DBTX, connection_scope, map_pg_error, normalize_pagination


class PostgresStudentRepo:
    def __init__(self, db: DBTX) -> None:
        self._db = db

    @staticmethod
    def _row_to_student(row: tuple) -> Student:
        return Student(
            id=str(row[0]),
            teacher_id=str(row[1]),
            full_name=row[2],
            birth_date=row[3],
            grade_or_course=row[4],
            contact_info=row[5],
            learning_level=row[6],
            goals=row[7],
            notes=row[8],
            status=row[9],
            created_at=row[10],
        )

    def create(self, student: Student) -> Student:
        sql = """
            INSERT INTO students (
                teacher_id, full_name, birth_date, grade_or_course,
                contact_info, learning_level, goals, notes, status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, teacher_id, full_name, birth_date, grade_or_course,
                      contact_info, learning_level, goals, notes, status, created_at
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        sql,
                        (
                            student.teacher_id,
                            student.full_name,
                            student.birth_date,
                            student.grade_or_course,
                            student.contact_info,
                            student.learning_level,
                            student.goals,
                            student.notes,
                            student.status,
                        ),
                    )
                    row = cur.fetchone()
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        assert row is not None
        return self._row_to_student(row)

    def get_by_id(self, student_id: str) -> Student:
        sql = """
            SELECT id, teacher_id, full_name, birth_date, grade_or_course,
                   contact_info, learning_level, goals, notes, status, created_at
            FROM students
            WHERE id = %s
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (student_id,))
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound(f'student {student_id} not found')
        return self._row_to_student(row)

    def list(
        self,
        limit: int = 20,
        offset: int = 0,
        *,
        teacher_id: str | None = None,
        status: str | None = None,
    ) -> list[Student]:
        safe_limit, safe_offset = normalize_pagination(limit, offset)
        clauses: list[str] = []
        params: list[object] = []
        if teacher_id is not None:
            clauses.append('teacher_id = %s')
            params.append(teacher_id)
        if status is not None:
            clauses.append('status = %s')
            params.append(status)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
        sql = f"""
            SELECT id, teacher_id, full_name, birth_date, grade_or_course,
                   contact_info, learning_level, goals, notes, status, created_at
            FROM students
            {where_sql}
            ORDER BY id ASC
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
        return [self._row_to_student(row) for row in rows]

    def count(
        self,
        *,
        teacher_id: str | None = None,
        status: str | None = None,
    ) -> int:
        clauses: list[str] = []
        params: list[object] = []
        if teacher_id is not None:
            clauses.append('teacher_id = %s')
            params.append(teacher_id)
        if status is not None:
            clauses.append('status = %s')
            params.append(status)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
        sql = f'SELECT COUNT(*) FROM students {where_sql}'
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, tuple(params))
                    row = cur.fetchone()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        return int(row[0]) if row else 0

    def update(self, student: Student) -> Student:
        sql = """
            UPDATE students
            SET full_name = %s, birth_date = %s, grade_or_course = %s,
                contact_info = %s, learning_level = %s, goals = %s,
                notes = %s, status = %s
            WHERE id = %s
            RETURNING id, teacher_id, full_name, birth_date, grade_or_course,
                      contact_info, learning_level, goals, notes, status, created_at
        """
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        sql,
                        (
                            student.full_name,
                            student.birth_date,
                            student.grade_or_course,
                            student.contact_info,
                            student.learning_level,
                            student.goals,
                            student.notes,
                            student.status,
                            student.id,
                        ),
                    )
                    row = cur.fetchone()
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if row is None:
            raise ErrNotFound(f'student {student.id} not found')
        return self._row_to_student(row)

    def delete(self, student_id: str) -> None:
        sql = 'DELETE FROM students WHERE id = %s'
        try:
            with connection_scope(self._db) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (student_id,))
                    affected = cur.rowcount
                conn.commit()
        except psycopg.Error as exc:
            raise map_pg_error(exc) from exc
        if affected == 0:
            raise ErrNotFound(f'student {student_id} not found')
