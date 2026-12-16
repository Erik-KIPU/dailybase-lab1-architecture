"""Composition root: wire infrastructure, services and HTTP adapters."""
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI

from backend.app.api.health import router as health_router
from backend.app.config.settings import Settings
from backend.app.domain.health import DatabaseChecker
from backend.app.infrastructure.clock import MonotonicClock, SystemWallClock
from backend.app.infrastructure.database import DatabasePool
from backend.app.repositories.postgres import (
    PostgresLessonRepo,
    PostgresStudentRepo,
    PostgresSubjectRepo,
    PostgresUserRepo,
)
from backend.app.services.health import HealthService

logger = logging.getLogger('dailybase.app')


def create_app(
    settings: Settings | None = None,
    *,
    db_checker: DatabaseChecker | None = None,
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
            app.state.user_repo = PostgresUserRepo(pool.pool)
            app.state.subject_repo = PostgresSubjectRepo(pool.pool)
            app.state.student_repo = PostgresStudentRepo(pool.pool)
            app.state.lesson_repo = PostgresLessonRepo(pool.pool)

        app.state.db_pool = pool
        app.state.health_service = HealthService(
            config.app_name,
            config.app_version,
            config.app_env,
            MonotonicClock(),
            SystemWallClock(),
            checker,
        )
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
    app.include_router(health_router)
    return app
