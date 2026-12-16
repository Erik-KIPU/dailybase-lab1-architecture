from backend.app.domain.health import Clock, DatabaseChecker, HealthSnapshot, WallClock


class HealthService:
    def __init__(
        self,
        app_name: str,
        version: str,
        environment: str,
        clock: Clock,
        wall_clock: WallClock,
        db_checker: DatabaseChecker,
    ) -> None:
        self._app_name = app_name
        self._version = version
        self._environment = environment
        self._clock = clock
        self._wall_clock = wall_clock
        self._db_checker = db_checker
        self._started_at = clock.now()

    def check(self) -> HealthSnapshot:
        db_ok = self._db_checker.ping()
        state = 'UP' if db_ok else 'DOWN'
        return HealthSnapshot(
            status=state,
            db=state,
            app_name=self._app_name,
            version=self._version,
            environment=self._environment,
            uptime_seconds=round(max(0.0, self._clock.now() - self._started_at), 3),
            timestamp=self._wall_clock.now(),
        )
