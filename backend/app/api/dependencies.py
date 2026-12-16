from dataclasses import dataclass

from fastapi import Request

from backend.app.services.health import HealthService
from backend.app.services.lesson_service import LessonService
from backend.app.services.student_service import StudentService
from backend.app.services.subject_service import SubjectService


@dataclass(frozen=True)
class Actor:
    user_id: str
    role: str


def get_health_service(request: Request) -> HealthService:
    return request.app.state.health_service


def get_subject_service(request: Request) -> SubjectService:
    return request.app.state.subject_service


def get_student_service(request: Request) -> StudentService:
    return request.app.state.student_service


def get_lesson_service(request: Request) -> LessonService:
    return request.app.state.lesson_service


def get_current_actor(request: Request) -> Actor:
    """Resolve current actor for Lab 7 (replaced by mandatory JWT Bearer guard in Lab 9)."""
    default_actor = getattr(request.app.state, 'default_actor', None)
    if default_actor is not None:
        return default_actor
    user_id = request.headers.get('X-Actor-Id', '00000000-0000-0000-0000-000000000001')
    role = request.headers.get('X-Actor-Role', 'teacher')
    return Actor(user_id=user_id, role=role)
