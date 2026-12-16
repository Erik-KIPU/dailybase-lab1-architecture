"""PostgreSQL connection pool with bounded size and startup retries."""
from contextlib import contextmanager
import logging
import time
from typing import Callable, Iterator

import psycopg
from psycopg_pool import ConnectionPool

logger = logging.getLogger('dailybase.database')


class DatabasePool:
    """Manages a bounded psycopg ConnectionPool with retry on startup."""

    def __init__(
        self,
        dsn: str,
        *,
        host: str,
        port: int,
        max_conns: int = 10,
        max_attempts: int = 10,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._dsn = dsn
        self._host = host
        self._port = port
        self._max_conns = max_conns
        self._max_attempts = max_attempts
        self._sleep = sleep_fn
        self._pool: ConnectionPool | None = None

    @property
    def pool(self) -> ConnectionPool:
        if self._pool is None:
            raise RuntimeError('DatabasePool is not connected')
        return self._pool

    def connect(self) -> None:
        """Open connection pool with linear backoff retry until PostgreSQL answers SELECT 1."""
        last_err: Exception | None = None
        min_conns = min(2, self._max_conns)

        for attempt in range(1, self._max_attempts + 1):
            candidate = ConnectionPool(
                conninfo=self._dsn,
                min_size=min_conns,
                max_size=self._max_conns,
                max_lifetime=1800.0,
                max_idle=300.0,
                timeout=3.0,
                open=False,
            )
            try:
                candidate.open(wait=True, timeout=3.0)
                with candidate.connection(timeout=3.0) as conn:
                    with conn.cursor() as cur:
                        cur.execute('SELECT 1')
                        cur.fetchone()
                self._pool = candidate
                logger.info(
                    '[DATABASE] Successfully connected to PostgreSQL at %s:%s (max_conns=%s)',
                    self._host,
                    self._port,
                    self._max_conns,
                )
                return
            except Exception as exc:
                last_err = exc
                try:
                    candidate.close()
                except Exception:
                    pass
                if attempt < self._max_attempts:
                    wait_seconds = float(attempt)
                    logger.warning(
                        '[DATABASE] attempt %d/%d failed: %s; retry in %.1fs',
                        attempt,
                        self._max_attempts,
                        type(exc).__name__,
                        wait_seconds,
                    )
                    self._sleep(wait_seconds)

        raise RuntimeError(
            f'database is unavailable after {self._max_attempts} attempts: {last_err}'
        )

    def ping(self) -> bool:
        """Verify live DB connectivity using SELECT 1 with a short timeout."""
        if self._pool is None:
            return False
        try:
            with self._pool.connection(timeout=2.0) as conn:
                with conn.cursor() as cur:
                    cur.execute('SELECT 1')
                    row = cur.fetchone()
                    return row is not None and row[0] == 1
        except (psycopg.Error, TimeoutError, Exception) as exc:
            logger.warning('[DATABASE] health ping failed: %s', exc)
            return False

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        with self.pool.connection() as conn:
            yield conn

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None
