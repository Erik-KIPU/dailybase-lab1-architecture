"""Composition root: wire infrastructure, repositories, services, and HTTP adapters."""
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI

from backend.app.api.auth import auth_router, users_router
from backend.app.api.error_handlers import register_exception_handlers
from backend.app.api.health import router as health_router
from backend.app.api.lessons import router as lessons_router
from backend.app.api.middleware import AccessLogMiddleware, RequestIdMiddleware, configure_logging
from backend.app.api.students import router as students_router
from backend.app.api.subjects import router as subjects_router
from backend.app.config.settings import Settings
from backend.app.domain.health import DatabaseChecker, WallClock
from backend.app.infrastructure.clock import MonotonicClock, SystemWallClock
from backend.app.infrastructure.database import DatabasePool
from backend.app.infrastructure.security import JwtProvider, PasswordHasher
from backend.app.repositories.interfaces import (
    LessonRepository,
    StudentRepository,
    SubjectRepository,
    UserRepository,
)
from backend.app.repositories.postgres import (
    PostgresLessonRepo,
    PostgresStudentRepo,
    PostgresSubjectRepo,
    PostgresUserRepo,
)
from backend.app.services.auth_service import AuthService
from backend.app.services.health import HealthService
from backend.app.services.lesson_service import LessonService
from backend.app.services.student_service import StudentService
from backend.app.services.subject_service import SubjectService

logger = logging.getLogger('dailybase.app')


def create_app(
    settings: Settings | None = None,
    *,
    db_checker: DatabaseChecker | None = None,
    wall_clock: WallClock | None = None,
    user_repo: UserRepository | None = None,
    subject_repo: SubjectRepository | None = None,
    student_repo: StudentRepository | None = None,
    lesson_repo: LessonRepository | None = None,
) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool: DatabasePool | None = None
        checker = db_checker
        if checker is None:
            pool = DatabasePool(
                config.db_dsn(),
                host=config.db_host,
                port=config.db_port,
                max_conns=config.db_max_conns,
                max_attempts=config.db_connect_attempts,
            )
            pool.connect()
            checker = pool

        resolved_wall = wall_clock or SystemWallClock()
        u_repo = user_repo or (PostgresUserRepo(pool.pool) if pool is not None else None)
        subj_repo = subject_repo or (PostgresSubjectRepo(pool.pool) if pool is not None else None)
        stud_repo = student_repo or (PostgresStudentRepo(pool.pool) if pool is not None else None)
        les_repo = lesson_repo or (PostgresLessonRepo(pool.pool) if pool is not None else None)

        jwt_provider = JwtProvider(config.jwt_secret, config.jwt_ttl, resolved_wall)
        password_hasher = PasswordHasher()

        app.state.db_pool = pool
        app.state.jwt_provider = jwt_provider
        app.state.user_repo = u_repo
        app.state.subject_repo = subj_repo
        app.state.student_repo = stud_repo
        app.state.lesson_repo = les_repo

        app.state.health_service = HealthService(
            config.app_name,
            config.app_version,
            config.app_env,
            MonotonicClock(),
            resolved_wall,
            checker,
        )
        if u_repo is not None:
            app.state.auth_service = AuthService(u_repo, password_hasher, jwt_provider)
        if subj_repo is not None:
            app.state.subject_service = SubjectService(subj_repo)
        if stud_repo is not None:
            app.state.student_service = StudentService(stud_repo)
        if les_repo is not None and stud_repo is not None and subj_repo is not None:
            app.state.lesson_service = LessonService(les_repo, stud_repo, subj_repo, resolved_wall)
        try:
            yield
        finally:
            if pool is not None:
                pool.close()

    app = FastAPI(
        title=config.app_name,
        version=config.app_version,
        description='Dailybase Learning Platform API',
        lifespan=lifespan,
    )
    configure_logging()
    # Registered inner-to-outer: RequestIdMiddleware wraps AccessLogMiddleware
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(subjects_router)
    app.include_router(students_router)
    app.include_router(lessons_router)
    return app
