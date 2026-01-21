"""Connection pooling and retry logic for database operations.

This module provides connection pooling and automatic retry logic
for database operations to improve reliability and performance.
"""

import logging
import time
from contextlib import contextmanager
from functools import wraps
from typing import Any, Callable, TypeVar

from adapters.duckdb_writer import DuckDBWriter

logger = logging.getLogger(__name__)

T = TypeVar("T")


class ConnectionPool:
    """Simple connection pool for DuckDB connections."""

    def __init__(
        self,
        db_path: str,
        max_connections: int = 5,
        read_only: bool = True,
    ):
        """Initialize connection pool.

        Args:
            db_path: Path to DuckDB database
            max_connections: Maximum number of connections in pool
            read_only: Whether connections should be read-only (DuckDBWriter supports both)
        """
        self.db_path = db_path
        self.max_connections = max_connections
        self.read_only = read_only
        self._pool: list[DuckDBWriter] = []
        self._active: set[DuckDBWriter] = set()
        self._lock = False  # Simple lock flag (could use threading.Lock in multi-threaded env)

    def _create_connection(self) -> DuckDBWriter:
        """Create a new connection.

        Returns:
            DuckDBWriter instance
        """
        if self.read_only:
            # For read-only, we could use DuckDBReader, but for consistency use DuckDBWriter
            # DuckDBWriter extends DuckDBReader so it works fine
            client = DuckDBWriter(database_path=self.db_path)
        else:
            client = DuckDBWriter(database_path=self.db_path)
        client.connect()
        return client

    @contextmanager
    def get_connection(self):
        """Get a connection from the pool (context manager).

        Yields:
            DuckDBReader instance
        """
        # Get connection from pool or create new one
        if self._pool:
            client = self._pool.pop()
        elif len(self._active) < self.max_connections:
            client = self._create_connection()
        else:
            # Pool exhausted, wait and retry
            logger.warning("Connection pool exhausted, creating temporary connection")
            client = self._create_connection()

        self._active.add(client)
        try:
            yield client
        finally:
            self._active.discard(client)
            # Return to pool if under limit
            if len(self._pool) < self.max_connections:
                self._pool.append(client)
            else:
                # Pool full, close connection
                client.close()

    def close_all(self) -> None:
        """Close all connections in pool."""
        for client in self._pool:
            try:
                client.close()
            except Exception as e:
                logger.warning(f"Error closing connection: {e}")
        self._pool.clear()

        for client in list(self._active):
            try:
                client.close()
            except Exception as e:
                logger.warning(f"Error closing active connection: {e}")
        self._active.clear()


def retry_on_failure(
    max_attempts: int = 3,
    initial_delay: float = 0.1,
    backoff_factor: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
):
    """Decorator for retrying operations on failure.

    Args:
        max_attempts: Maximum number of retry attempts
        initial_delay: Initial delay between retries (seconds)
        backoff_factor: Backoff multiplier for delays
        exceptions: Tuple of exception types to catch and retry

    Returns:
        Decorated function
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            delay = initial_delay
            last_exception = None

            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        logger.warning(
                            f"Operation failed (attempt {attempt + 1}/{max_attempts}): {e}. "
                            f"Retrying in {delay:.2f}s..."
                        )
                        time.sleep(delay)
                        delay *= backoff_factor
                    else:
                        logger.error(f"Operation failed after {max_attempts} attempts: {e}")

            # All attempts failed
            if last_exception:
                raise last_exception
            raise RuntimeError("Operation failed but no exception was raised")

        return wrapper
    return decorator


class RetryableConnectionPool(ConnectionPool):
    """Connection pool with automatic retry logic."""

    def __init__(
        self,
        db_path: str,
        max_connections: int = 5,
        read_only: bool = True,
        max_retries: int = 3,
        retry_delay: float = 0.1,
    ):
        """Initialize retryable connection pool.

        Args:
            db_path: Path to DuckDB database
            max_connections: Maximum number of connections in pool
            read_only: Whether connections should be read-only
            max_retries: Maximum retry attempts for operations
            retry_delay: Initial delay between retries
        """
        super().__init__(db_path, max_connections, read_only)
        self.max_retries = max_retries
        self.retry_delay = retry_delay

    @contextmanager
    def get_connection(self):
        """Get a connection with retry logic."""
        attempt = 0
        last_exception = None

        while attempt < self.max_retries:
            try:
                with super().get_connection() as conn:
                    yield conn
                    return
            except Exception as e:
                last_exception = e
                attempt += 1
                if attempt < self.max_retries:
                    logger.warning(
                        f"Connection failed (attempt {attempt}/{self.max_retries}): {e}. "
                        f"Retrying in {self.retry_delay:.2f}s..."
                    )
                    time.sleep(self.retry_delay)
                else:
                    logger.error(f"Connection failed after {self.max_retries} attempts: {e}")

        if last_exception:
            raise last_exception
        raise RuntimeError("Connection failed but no exception was raised")

