"""Unit tests for service-layer business rules (isolated from DB and HTTP)."""
from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
import pytest

from backend.app.api.dependencies import Actor
from backend.app.domain.errors import ErrConflict, ErrInvalidInput, ErrNotFound
from backend.app.domain.models import Student, Subject
from backend.app.infrastructure.clock import FixedWallClock
from backend.app.main import create_app
from backend.app.services.lesson_service import LessonService
from backend.app.services.student_service import StudentService
from backend.app.services.subject_service import SubjectService
from tests.fakes import (
    FakeDbUp,
    InMemoryLessonRepo,
    InMemoryStudentRepo,
    InMemorySubjectRepo,
    make_test_settings,
)


def _setup_services(now: datetime | None = None):
    wall = FixedWallClock(now or datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc))
    lessons = InMemoryLessonRepo()
    students = InMemoryStudentRepo(lessons)
    subjects = InMemorySubjectRepo()
    return (
        wall,
        subjects,
        students,
        lessons,
        SubjectService(subjects),
        StudentService(students),
        LessonService(lessons, students, subjects, wall),
    )


def test_lesson_rejects_past_start_time():
    wall, _, _, _, subj_svc, stud_svc, lesson_svc = _setup_services()
    teacher_id = str(uuid.uuid4())
    subj = subj_svc.create('Математика')
    stud = stud_svc.create(teacher_id, full_name='Артём Волков')

    with pytest.raises(ErrInvalidInput):
        lesson_svc.create(
            actor_id=teacher_id,
            actor_role='teacher',
            student_id=stud.id,
            subject_id=subj.id,
            starts_at=wall.now() - timedelta(minutes=15),
            duration_minutes=60,
        )


def test_lesson_rejects_overlap_and_archived_student_and_allows_adjacent():
    wall, _, _, _, subj_svc, stud_svc, lesson_svc = _setup_services()
    teacher_id = str(uuid.uuid4())
    subj = subj_svc.create('Информатика')
    stud = stud_svc.create(teacher_id, full_name='Даниил Ким')

    start = wall.now() + timedelta(hours=2)
    created = lesson_svc.create(
        actor_id=teacher_id,
        actor_role='teacher',
        student_id=stud.id,
        subject_id=subj.id,
        starts_at=start,
        duration_minutes=60,
    )
    assert created.status == 'scheduled'

    # Overlapping interval raises ErrConflict
    with pytest.raises(ErrConflict):
        lesson_svc.create(
            actor_id=teacher_id,
            actor_role='teacher',
            student_id=stud.id,
            subject_id=subj.id,
            starts_at=start + timedelta(minutes=30),
            duration_minutes=60,
        )

    # Adjacent interval [start+60m, start+120m) succeeds
    adjacent = lesson_svc.create(
        actor_id=teacher_id,
        actor_role='teacher',
        student_id=stud.id,
        subject_id=subj.id,
        starts_at=start + timedelta(minutes=60),
        duration_minutes=60,
    )
    assert adjacent.id is not None

    # Archived student cannot receive new lessons
    stud_svc.patch(stud.id, actor_id=teacher_id, actor_role='teacher', status='archived')
    with pytest.raises(ErrConflict):
        lesson_svc.create(
            actor_id=teacher_id,
            actor_role='teacher',
            student_id=stud.id,
            subject_id=subj.id,
            starts_at=start + timedelta(hours=5),
            duration_minutes=60,
        )


def test_lesson_cancel_and_repeat_cancel_conflict():
    wall, _, _, _, subj_svc, stud_svc, lesson_svc = _setup_services()
    teacher_id = str(uuid.uuid4())
    subj = subj_svc.create('Физика')
    stud = stud_svc.create(teacher_id, full_name='Мария Белова')

    lesson = lesson_svc.create(
        actor_id=teacher_id,
        actor_role='teacher',
        student_id=stud.id,
        subject_id=subj.id,
        starts_at=wall.now() + timedelta(days=1),
        duration_minutes=60,
    )
    cancelled = lesson_svc.cancel(lesson.id, actor_id=teacher_id, actor_role='teacher')
    assert cancelled.status == 'cancelled'

    with pytest.raises(ErrConflict):
        lesson_svc.cancel(lesson.id, actor_id=teacher_id, actor_role='teacher')


def test_subject_crud_service_flow():
    _, _, _, _, subj_svc, _, _ = _setup_services()
    created = subj_svc.create('  Физика  ', 'ЕГЭ')
    assert created.name == 'Физика'

    items, total = subj_svc.list(limit=2, offset=0)
    assert total == 1 and len(items) == 1

    replaced = subj_svc.replace(created.id, 'Физика ОГЭ', None)
    assert replaced.name == 'Физика ОГЭ'
    assert replaced.description is None

    subj_svc.delete(created.id)
    with pytest.raises(ErrNotFound):
        subj_svc.get(created.id)


def test_http_crud_subjects_and_lessons_lifecycle():
    wall = FixedWallClock(datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc))
    lessons = InMemoryLessonRepo()
    students = InMemoryStudentRepo(lessons)
    subjects = InMemorySubjectRepo()
    teacher_id = str(uuid.uuid4())

    app = create_app(
        make_test_settings(),
        db_checker=FakeDbUp(),
        wall_clock=wall,
        subject_repo=subjects,
        student_repo=students,
        lesson_repo=lessons,
        default_actor=Actor(user_id=teacher_id, role='admin'),
    )
    with TestClient(app) as client:
        # P1: Create subject -> 201 + Location
        res_subj = client.post('/api/v1/subjects', json={'name': 'Математика', 'description': 'Профиль'})
        assert res_subj.status_code == 201
        subj_id = res_subj.json()['id']
        assert res_subj.headers['location'] == f'/api/v1/subjects/{subj_id}'

        # Create student
        res_stud = client.post('/api/v1/students', json={'full_name': 'София Морозова'})
        assert res_stud.status_code == 201
        stud_id = res_stud.json()['id']

        # P5: Create lesson -> 201 + Location
        start = (wall.now() + timedelta(hours=3)).isoformat()
        res_les = client.post(
            '/api/v1/lessons',
            json={
                'student_id': stud_id,
                'subject_id': subj_id,
                'starts_at': start,
                'duration_minutes': 60,
            },
        )
        assert res_les.status_code == 201
        lesson_id = res_les.json()['id']
        assert res_les.headers['location'] == f'/api/v1/lessons/{lesson_id}'

        # P7: Overlap -> 409
        res_conflict = client.post(
            '/api/v1/lessons',
            json={
                'student_id': stud_id,
                'subject_id': subj_id,
                'starts_at': start,
                'duration_minutes': 60,
            },
        )
        assert res_conflict.status_code == 409

        # P8: Cancel -> 200, repeat -> 409
        assert client.post(f'/api/v1/lessons/{lesson_id}/cancel').status_code == 200
        assert client.post(f'/api/v1/lessons/{lesson_id}/cancel').status_code == 409
