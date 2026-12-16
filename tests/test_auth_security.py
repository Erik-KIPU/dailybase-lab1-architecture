"""HTTP security tests for JWT authentication, RBAC, and resource ownership (Lab 9)."""
from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient

from backend.app.domain.models import User
from backend.app.infrastructure.clock import FixedWallClock
from backend.app.infrastructure.security import JwtProvider, PasswordHasher
from backend.app.main import create_app
from tests.fakes import (
    FakeDbUp,
    InMemoryLessonRepo,
    InMemoryStudentRepo,
    InMemorySubjectRepo,
    InMemoryUserRepo,
    make_test_settings,
)


def _build_security_app():
    wall = FixedWallClock(datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc))
    users = InMemoryUserRepo()
    lessons = InMemoryLessonRepo()
    students = InMemoryStudentRepo(lessons)
    subjects = InMemorySubjectRepo()
    settings = make_test_settings()

    # Seed one admin user directly in repository
    admin = users.create(
        User(
            id=None,
            email='admin@dailybase.edu',
            password_hash=PasswordHasher().hash('AdminPass123!'),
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
    return app, settings, wall, admin


def test_register_login_and_duplicate_email():
    app, _, _, _ = _build_security_app()
    with TestClient(app) as client:
        reg = client.post(
            '/api/v1/auth/register',
            json={
                'email': 'Teacher.One@Dailybase.edu',
                'password': 'StrongPassword123',
                'full_name': 'Елена Соколова',
            },
        )
        assert reg.status_code == 201
        reg_json = reg.json()
        assert reg_json['role'] == 'teacher'
        assert reg_json['email'] == 'teacher.one@dailybase.edu'
        assert 'password' not in reg_json
        assert 'password_hash' not in reg_json

        dup = client.post(
            '/api/v1/auth/register',
            json={
                'email': 'teacher.one@dailybase.edu',
                'password': 'StrongPassword123',
                'full_name': 'Duplicate',
            },
        )
        assert dup.status_code == 409
        assert dup.json()['error']['code'] == 'CONFLICT'

        bad_pwd = client.post(
            '/api/v1/auth/login',
            json={'email': 'teacher.one@dailybase.edu', 'password': 'WrongPassword'},
        )
        bad_email = client.post(
            '/api/v1/auth/login',
            json={'email': 'nobody@dailybase.edu', 'password': 'WrongPassword'},
        )
        assert bad_pwd.status_code == 401
        assert bad_email.status_code == 401
        assert bad_pwd.json()['error']['message'] == bad_email.json()['error']['message'] == 'invalid email or password'

        ok_login = client.post(
            '/api/v1/auth/login',
            json={'email': 'teacher.one@dailybase.edu', 'password': 'StrongPassword123'},
        )
        assert ok_login.status_code == 200
        token = ok_login.json()['access_token']
        assert ok_login.json()['token_type'] == 'Bearer'

        me = client.get('/api/v1/users/me', headers={'Authorization': f'Bearer {token}'})
        assert me.status_code == 200
        assert me.json()['email'] == 'teacher.one@dailybase.edu'


def test_missing_invalid_and_expired_token_return_401():
    app, settings, wall, admin = _build_security_app()
    expired_clock = FixedWallClock(wall.now() - timedelta(hours=2))
    expired_token = JwtProvider(settings.jwt_secret, 60, expired_clock).generate_token(
        str(admin.id), 'admin'
    )

    with TestClient(app) as client:
        for path in ('/api/v1/students', '/api/v1/lessons', '/api/v1/subjects', '/api/v1/users/me'):
            res = client.get(path)
            assert res.status_code == 401
            assert res.json()['error']['code'] == 'UNAUTHORIZED'

        bad = client.get('/api/v1/students', headers={'Authorization': 'Bearer invalid.token.here'})
        assert bad.status_code == 401

        exp = client.get('/api/v1/students', headers={'Authorization': f'Bearer {expired_token}'})
        assert exp.status_code == 401


def test_rbac_admin_only_subjects_and_ownership_enforcement():
    app, _, _, _ = _build_security_app()
    with TestClient(app) as client:
        # Register two teachers
        client.post(
            '/api/v1/auth/register',
            json={'email': 't1@dailybase.edu', 'password': 'Password123!', 'full_name': 'T1'},
        )
        client.post(
            '/api/v1/auth/register',
            json={'email': 't2@dailybase.edu', 'password': 'Password123!', 'full_name': 'T2'},
        )

        t1_token = client.post(
            '/api/v1/auth/login',
            json={'email': 't1@dailybase.edu', 'password': 'Password123!'},
        ).json()['access_token']
        t2_token = client.post(
            '/api/v1/auth/login',
            json={'email': 't2@dailybase.edu', 'password': 'Password123!'},
        ).json()['access_token']
        admin_token = client.post(
            '/api/v1/auth/login',
            json={'email': 'admin@dailybase.edu', 'password': 'AdminPass123!'},
        ).json()['access_token']

        # Teacher cannot create subject -> 403 FORBIDDEN
        forbidden = client.post(
            '/api/v1/subjects',
            headers={'Authorization': f'Bearer {t1_token}'},
            json={'name': 'История'},
        )
        assert forbidden.status_code == 403
        assert forbidden.json()['error']['code'] == 'FORBIDDEN'

        # Admin creates subject -> 201 Created
        created_subj = client.post(
            '/api/v1/subjects',
            headers={'Authorization': f'Bearer {admin_token}'},
            json={'name': 'Математика'},
        )
        assert created_subj.status_code == 201

        # Teacher 1 creates student
        st_res = client.post(
            '/api/v1/students',
            headers={'Authorization': f'Bearer {t1_token}'},
            json={'full_name': 'Ученик 1'},
        )
        assert st_res.status_code == 201
        student_id = st_res.json()['id']

        # Teacher 2 tries to view or delete Teacher 1's student -> 403 FORBIDDEN
        other_get = client.get(
            f'/api/v1/students/{student_id}',
            headers={'Authorization': f'Bearer {t2_token}'},
        )
        assert other_get.status_code == 403
        assert other_get.json()['error']['code'] == 'FORBIDDEN'

        other_del = client.delete(
            f'/api/v1/students/{student_id}',
            headers={'Authorization': f'Bearer {t2_token}'},
        )
        assert other_del.status_code == 403

        # Admin can access any student
        admin_get = client.get(
            f'/api/v1/students/{student_id}',
            headers={'Authorization': f'Bearer {admin_token}'},
        )
        assert admin_get.status_code == 200
