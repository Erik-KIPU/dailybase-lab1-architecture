"""HTTP-level tests for declarative DTO validation, MALFORMED_JSON, X-Request-ID, and 500 hiding."""
from datetime import datetime, timezone
import logging
import uuid

from fastapi.testclient import TestClient

from backend.app.infrastructure.clock import FixedWallClock
from backend.app.main import create_app
from tests.fakes import (
    FakeDbUp,
    InMemoryLessonRepo,
    InMemoryStudentRepo,
    InMemorySubjectRepo,
    auth_header,
    make_test_settings,
)


class _BrokenSubjectRepo(InMemorySubjectRepo):
    def get_by_id(self, subject_id: str):
        raise RuntimeError('relation "subjects" does not exist; internal SQL failure')


def _make_client(*, subject_repo=None, raise_server_exceptions=True):
    wall = FixedWallClock(datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc))
    lessons = InMemoryLessonRepo()
    students = InMemoryStudentRepo(lessons)
    subjects = subject_repo or InMemorySubjectRepo()
    settings = make_test_settings()
    app = create_app(
        settings,
        db_checker=FakeDbUp(),
        wall_clock=wall,
        subject_repo=subjects,
        student_repo=students,
        lesson_repo=lessons,
    )
    headers = auth_header(str(uuid.uuid4()), 'admin', settings=settings, wall_clock=wall)
    return TestClient(app, headers=headers, raise_server_exceptions=raise_server_exceptions)


def test_multi_field_validation_error_returns_details_and_request_id():
    with _make_client() as client:
        res = client.post(
            '/api/v1/lessons',
            json={
                'student_id': 'not-a-uuid',
                'subject_id': 'also-bad',
                'starts_at': '2026-12-20T12:00:00',  # missing timezone offset
                'duration_minutes': 0,
            },
        )
    assert res.status_code == 400
    assert res.headers.get('x-request-id')
    body = res.json()['error']
    assert body['code'] == 'VALIDATION_ERROR'
    assert body['requestId'] == res.headers['x-request-id']
    fields = {item['field'] for item in body['details']}
    assert {'student_id', 'subject_id', 'duration_minutes'}.issubset(fields)


def test_cross_field_query_date_range_rejected_with_400():
    with _make_client() as client:
        res = client.get(
            '/api/v1/lessons',
            params={'from': '2026-12-20T15:00:00Z', 'to': '2026-12-20T10:00:00Z'},
        )
    assert res.status_code == 400
    assert res.json()['error']['code'] == 'VALIDATION_ERROR'


def test_unknown_field_and_malformed_json_return_400_malformed_json():
    with _make_client() as client:
        res_extra = client.post(
            '/api/v1/students',
            json={'full_name': 'Иван', 'role': 'admin'},
        )
        assert res_extra.status_code == 400
        err_extra = res_extra.json()['error']
        assert err_extra['code'] == 'MALFORMED_JSON'
        assert any(d['field'] == 'role' for d in err_extra['details'])

        res_syntax = client.post(
            '/api/v1/subjects',
            content='{"name":',
            headers={'Content-Type': 'application/json'},
        )
        assert res_syntax.status_code == 400
        assert res_syntax.json()['error']['code'] == 'MALFORMED_JSON'


def test_query_limit_and_invalid_path_uuid_return_400():
    with _make_client() as client:
        res_limit = client.get('/api/v1/subjects', params={'limit': 1000})
        assert res_limit.status_code == 400
        err = res_limit.json()['error']
        assert err['code'] == 'VALIDATION_ERROR'
        assert any(d['field'] == 'limit' for d in err['details'])

        res_id = client.get('/api/v1/subjects/abc')
        assert res_id.status_code == 400
        assert res_id.json()['error']['code'] == 'VALIDATION_ERROR'
        assert any(d['field'] == 'id' for d in res_id.json()['error']['details'])


def test_not_found_returns_404_unified_format():
    with _make_client() as client:
        res = client.get(f'/api/v1/subjects/{uuid.uuid4()}')
    assert res.status_code == 404
    err = res.json()['error']
    assert err['code'] == 'NOT_FOUND'
    assert err['requestId'] == res.headers['x-request-id']


def test_internal_error_hides_details_and_correlates_request_id(caplog):
    caplog.set_level(logging.ERROR)
    with _make_client(subject_repo=_BrokenSubjectRepo(), raise_server_exceptions=False) as client:
        res = client.get(f'/api/v1/subjects/{uuid.uuid4()}')
    assert res.status_code == 500
    req_id = res.headers['x-request-id']
    err = res.json()['error']
    assert err['code'] == 'INTERNAL_ERROR'
    assert err['message'] == 'internal server error'
    assert err['requestId'] == req_id
    assert 'relation "subjects"' not in res.text
    assert any(
        getattr(rec, 'request_id', '') == req_id and 'relation "subjects"' in rec.getMessage() or (rec.exc_info and 'relation "subjects"' in str(rec.exc_info[1]))
        for rec in caplog.records
    )
