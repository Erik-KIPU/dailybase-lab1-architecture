from dataclasses import dataclass
from datetime import datetime, timezone
from time import monotonic


class MonotonicClock:
    """Unaffected by corrections to wall-clock time or timezone changes."""

    def now(self) -> float:
        return monotonic()


class SystemWallClock:
    """UTC wall-clock provider injectable for deterministic business-rule tests."""

    def now(self) -> datetime:
        return datetime.now(timezone.utc)


@dataclass(frozen=True)
class FixedWallClock:
    """Deterministic wall clock useful in unit tests."""

    current: datetime

    def now(self) -> datetime:
        return self.current
