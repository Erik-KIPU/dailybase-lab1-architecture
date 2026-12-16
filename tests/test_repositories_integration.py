"""Integration tests for PostgreSQL repositories (plus driver error-mapping unit checks)."""
from datetime import datetime, timedelta, timezone
import os
import time
import uuid

from psycopg_pool import ConnectionPool
import pytest

from backend.app.domain.errors import ErrAlreadyExists, ErrConflict, ErrInvalidInput, ErrNotFound
from backend.app.domain.models import Lesson, Student, Subject, User
from backend.app.repositories.postgres import (
    PostgresLessonRepo,
    PostgresStudentRepo,
    PostgresSubjectRepo,
    PostgresUserRepo,
)
from backend.app.repositories.postgres.db import map_pg_error, normalize_pagination


class _FakeDiag:
    def __init__(self, constraint_name: str) -> None:
        self.constraint_name = constraint_name


class _FakePgError(Exception):
    def __init__(self, sqlstate: str, constraint_name: str = '') -> None:
        super().__init__(f'SQLSTATE {sqlstate}')
        self.sqlstate = sqlstate
        self.diag = _FakeDiag(constraint_name)


def test_map_pg_error_translates_sqlstates():
    assert isinstance(map_pg_error(_FakePgError('23505', 'users_email_key')), ErrAlreadyExists)
    assert isinstance(map_pg_error(_FakePgError('23503', 'lessons_student_id_fkey')), ErrConflict)
    assert isinstance(map_pg_error(_FakePgError('23514')), ErrInvalidInput)
    assert isinstance(map_pg_error(_FakePgError('22P02')), ErrInvalidInput)


def test_normalize_pagination_clamps_bounds():
    assert normalize_pagination(0, -5) == (20, 0)
    assert normalize_pagination(500, 10) == (20, 10)
    assert normalize_pagination(25, 5) == (25, 5)


def _uniq(prefix: str) -> str:
    return f'{prefix}-{time.time_ns()}-{uuid.uuid4().hex[:6]}'


@pytest.fixture
def pg_pool():
    dsn = os.getenv('TEST_DATABASE_URL')
    if not dsn:
        pytest.skip('TEST_DATABASE_URL is not set')
    pool = ConnectionPool(conninfo=dsn, min_size=1, max_size=4, open=True)
    try:
        yield pool
    finally:
        pool.close()


def test_subject_repo_create_get_update_delete(pg_pool):
    repo = PostgresSubjectRepo(pg_pool)
    created = repo.create(Subject(id=None, name=_uniq('Math'), description='Algebra'))
    assert created.id is not None
    assert created.created_at is not None

    fetched = repo.get_by_id(created.id)
    assert fetched.name == created.name

    updated = repo.update(
        Subject(id=created.id, name=created.name + ' Pro', description='Updated', is_active=True)
    )
    assert updated.name.endswith('Pro')

    repo.delete(created.id)
    with pytest.raises(ErrNotFound):
        repo.get_by_id(created.id)


def test_get_by_id_missing_and_invalid_uuid(pg_pool):
    repo = PostgresSubjectRepo(pg_pool)
    with pytest.raises(ErrNotFound):
        repo.get_by_id(str(uuid.uuid4()))
    with pytest.raises(ErrInvalidInput):
        repo.get_by_id('not-a-uuid')


def test_subject_repo_duplicate_name_raises_already_exists(pg_pool):
    repo = PostgresSubjectRepo(pg_pool)
    name = _uniq('Physics')
    first = repo.create(Subject(id=None, name=name))
    try:
        with pytest.raises(ErrAlreadyExists):
            repo.create(Subject(id=None, name=name))
    finally:
        repo.delete(first.id)


def test_subject_repo_pagination_respects_limit(pg_pool):
    repo = PostgresSubjectRepo(pg_pool)
    created_ids = [repo.create(Subject(id=None, name=_uniq(f'Subj{i}'))).id for i in range(3)]
    try:
        page = repo.list(limit=2, offset=0)
        assert len(page) <= 2
    finally:
        for sid in created_ids:
            repo.delete(sid)


def test_user_repo_get_by_email_blocks_sql_injection(pg_pool):
    repo = PostgresUserRepo(pg_pool)
    user = repo.create(
        User(
            id=None,
            email=f"{_uniq('teacher')}@example.com",
            password_hash='bcrypt_hash_placeholder',
            role='teacher',
            full_name='Teacher One',
        )
    )
    try:
        with pytest.raises(ErrNotFound):
            repo.get_by_email("' OR '1'='1")
    finally:
        repo.delete(user.id)


def test_lesson_repo_transactional_overlap_and_restrict_delete(pg_pool):
    user_repo = PostgresUserRepo(pg_pool)
    subj_repo = PostgresSubjectRepo(pg_pool)
    stud_repo = PostgresStudentRepo(pg_pool)
    lesson_repo = PostgresLessonRepo(pg_pool)

    teacher = user_repo.create(
        User(
            id=None,
            email=f"{_uniq('teach')}@example.com",
            password_hash='hash',
            role='teacher',
            full_name='Lesson Teacher',
        )
    )
    subject = subj_repo.create(Subject(id=None, name=_uniq('Chemistry')))
    student = stud_repo.create(Student(id=None, teacher_id=teacher.id, full_name='Student A'))

    starts = datetime.now(timezone.utc) + timedelta(days=1)
    lesson = lesson_repo.create_checked_tx(
        pg_pool,
        Lesson(
            id=None,
            teacher_id=teacher.id,
            student_id=student.id,
            subject_id=subject.id,
            starts_at=starts,
            duration_minutes=60,
        ),
    )
    try:
        with pytest.raises(ErrConflict):
            lesson_repo.create_checked_tx(
                pg_pool,
                Lesson(
                    id=None,
                    teacher_id=teacher.id,
                    student_id=student.id,
                    subject_id=subject.id,
                    starts_at=starts + timedelta(minutes=30),
                    duration_minutes=60,
                ),
            )
        # Adjacent lesson succeeds
        adj = lesson_repo.create_checked_tx(
            pg_pool,
            Lesson(
                id=None,
                teacher_id=teacher.id,
                student_id=student.id,
                subject_id=subject.id,
                starts_at=starts + timedelta(minutes=60),
                duration_minutes=45,
            ),
        )
        try:
            # Deleting student with lessons hits RESTRICT -> ErrConflict
            with pytest.raises(ErrConflict):
                stud_repo.delete(student.id)
        finally:
            lesson_repo.delete(adj.id)
    finally:
        lesson_repo.delete(lesson.id)
        stud_repo.delete(student.id)
        subj_repo.delete(subject.id)
        user_repo.delete(teacher.id)
