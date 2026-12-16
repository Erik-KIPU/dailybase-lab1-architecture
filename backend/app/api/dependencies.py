"""FastAPI dependency providers including JWT authentication and RBAC guards."""
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from backend.app.api.middleware import user_id_ctx
from backend.app.domain.errors import ErrForbidden, ErrUnauthorized
from backend.app.infrastructure.security import JwtProvider
from backend.app.services.auth_service import AuthService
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


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


def get_subject_service(request: Request) -> SubjectService:
    return request.app.state.subject_service


def get_student_service(request: Request) -> StudentService:
    return request.app.state.student_service


def get_lesson_service(request: Request) -> LessonService:
    return request.app.state.lesson_service


def get_current_actor(request: Request) -> Actor:
    """Validate Authorization: Bearer <JWT> header and return authenticated actor."""
    auth_header = request.headers.get('Authorization')
    if not auth_header:
        raise ErrUnauthorized('missing authorization header')
    parts = auth_header.split(' ', 1)
    if len(parts) != 2 or parts[0].lower() != 'bearer' or not parts[1].strip():
        raise ErrUnauthorized('invalid authorization header format')

    jwt_provider: JwtProvider = request.app.state.jwt_provider
    claims = jwt_provider.parse_and_validate(parts[1].strip())
    actor = Actor(user_id=claims.user_id, role=claims.role)
    request.state.actor = actor
    user_id_ctx.set(actor.user_id)
    return actor


def require_admin(actor: Annotated[Actor, Depends(get_current_actor)]) -> Actor:
    """Enforce admin role for administrative operations (403 FORBIDDEN otherwise)."""
    if actor.role != 'admin':
        raise ErrForbidden('admin role required')
    return actor
