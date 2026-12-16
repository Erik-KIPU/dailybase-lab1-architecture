"""End-to-end API scenario and structured access logging verification (Lab 10)."""
from datetime import datetime, timedelta, timezone
import json
import logging

from fastapi.testclient import TestClient

from backend.app.domain.models import User
from backend.app.infrastructure.clock import FixedWallClock
from backend.app.infrastructure.security import PasswordHasher
from backend.app.main import create_app
from tests.fakes import (
    FakeDbUp,
    InMemoryLessonRepo,
    InMemoryStudentRepo,
    InMemorySubjectRepo,
    InMemoryUserRepo,
    make_test_settings,
)


def _create_e2e_app():
    wall = FixedWallClock(datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc))
    users = InMemoryUserRepo()
    lessons = InMemoryLessonRepo()
    students = InMemoryStudentRepo(lessons)
    subjects = InMemorySubjectRepo()
    settings = make_test_settings()

    users.create(
        User(
            id=None,
            email='admin@dailybase.edu',
            password_hash=PasswordHasher().hash('AdminSecret123!'),
            role='admin',
            full_name='Platform Admin',
        )
    )
    app = create_app(
        settings,
        db_checker=FakeDbUp(),
        wall_clock=wall,
        user_repo=users,
        subject_repo=subjects,
        student_repo=students,
        lesson_repo=lessons,
    )
    return app, wall


def test_full_end_to_end_teacher_crm_and_lesson_lifecycle(caplog):
    caplog.set_level(logging.INFO, logger='dailybase.access')
    app, wall = _create_e2e_app()
    teacher_password = 'TeacherSuperSecret99!'

    with TestClient(app) as client:
        # 1. Health check -> 200 UP
        health = client.get('/api/v1/health')
        assert health.status_code == 200
        assert health.json()['status'] == 'UP'
        assert health.json()['db'] == 'UP'

        # 2. Register teacher -> 201 Created
        reg = client.post(
            '/api/v1/auth/register',
            json={
                'email': 'elena@dailybase.edu',
                'password': teacher_password,
                'full_name': 'Елена Соколова',
            },
        )
        assert reg.status_code == 201
        teacher_id = reg.json()['id']

        # 3. Login teacher & admin -> 200 OK with JWT
        t_login = client.post(
            '/api/v1/auth/login',
            json={'email': 'elena@dailybase.edu', 'password': teacher_password},
        )
        assert t_login.status_code == 200
        t_token = t_login.json()['access_token']
        t_headers = {'Authorization': f'Bearer {t_token}'}

        a_token = client.post(
            '/api/v1/auth/login',
            json={'email': 'admin@dailybase.edu', 'password': 'AdminSecret123!'},
        ).json()['access_token']
        a_headers = {'Authorization': f'Bearer {a_token}'}

        # 4. Current profile
        me = client.get('/api/v1/users/me', headers=t_headers)
        assert me.status_code == 200
        assert me.json()['id'] == teacher_id

        # 5. Admin creates subject -> 201 + Location
        subj_res = client.post(
            '/api/v1/subjects',
            headers=a_headers,
            json={'name': 'Математика (ЕГЭ профиль)', 'description': 'Алгебра и геометрия'},
        )
        assert subj_res.status_code == 201
        subject_id = subj_res.json()['id']

        # 6. Teacher creates student, reads card & list
        st_res = client.post(
            '/api/v1/students',
            headers=t_headers,
            json={'full_name': 'Артём Волков', 'grade_or_course': '11 класс', 'goals': '85+ баллов'},
        )
        assert st_res.status_code == 201
        student_id = st_res.json()['id']

        assert client.get(f'/api/v1/students/{student_id}', headers=t_headers).status_code == 200
        list_res = client.get('/api/v1/students', headers=t_headers, params={'limit': 10, 'offset': 0})
        assert list_res.status_code == 200
        assert list_res.json()['total'] == 1

        # 7. Schedule lesson -> 201 Created
        starts = (wall.now() + timedelta(days=1)).isoformat()
        les_res = client.post(
            '/api/v1/lessons',
            headers=t_headers,
            json={
                'student_id': student_id,
                'subject_id': subject_id,
                'starts_at': starts,
                'duration_minutes': 60,
            },
        )
        assert les_res.status_code == 201
        lesson_id = les_res.json()['id']

        # 8. Overlapping lesson -> 409 CONFLICT
        conflict = client.post(
            '/api/v1/lessons',
            headers=t_headers,
            json={
                'student_id': student_id,
                'subject_id': subject_id,
                'starts_at': starts,
                'duration_minutes': 60,
            },
        )
        assert conflict.status_code == 409

        # 9. Cancel lesson -> 200 OK, repeat -> 409 CONFLICT
        assert client.post(f'/api/v1/lessons/{lesson_id}/cancel', headers=t_headers).status_code == 200
        assert client.post(f'/api/v1/lessons/{lesson_id}/cancel', headers=t_headers).status_code == 409

        # 10. Create clean second student and delete -> 204, subsequent GET -> 404
        st2_id = client.post(
            '/api/v1/students',
            headers=t_headers,
            json={'full_name': 'Временная карточка'},
        ).json()['id']
        del_res = client.delete(f'/api/v1/students/{st2_id}', headers=t_headers)
        assert del_res.status_code == 204
        assert del_res.content == b''
        assert client.get(f'/api/v1/students/{st2_id}', headers=t_headers).status_code == 404

    # Verify structured access logs and absence of secrets
    access_records = [r for r in caplog.records if r.name == 'dailybase.access']
    assert len(access_records) >= 10

    parsed_logs = [json.loads(r.getMessage()) for r in access_records]
    for entry in parsed_logs:
        assert set(entry) == {'requestId', 'method', 'path', 'status', 'latency_ms', 'userId'}
        assert entry['requestId']
        assert isinstance(entry['latency_ms'], (int, float))

    authed_entries = [e for e in parsed_logs if e['path'] == '/api/v1/students' and e['method'] == 'POST']
    assert authed_entries and authed_entries[0]['userId'] == teacher_id

    raw_logs = '\n'.join(r.getMessage() for r in access_records)
    assert t_token not in raw_logs
    assert a_token not in raw_logs
    assert teacher_password not in raw_logs
    assert 'Bearer' not in raw_logs
