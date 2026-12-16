from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol


class Clock(Protocol):
    """A monotonic time source, supplied by the outer infrastructure layer."""

    def now(self) -> float: ...


class WallClock(Protocol):
    """A UTC wall-clock source, supplied by the outer infrastructure layer."""

    def now(self) -> datetime: ...


class DatabaseChecker(Protocol):
    """Checks database availability without leaking driver details."""

    def ping(self) -> bool: ...


@dataclass(frozen=True)
class HealthSnapshot:
    status: Literal['UP', 'DOWN']
    db: Literal['UP', 'DOWN']
    app_name: str
    version: str
    environment: str
    uptime_seconds: float
    timestamp: datetime
