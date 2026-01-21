"""Base classes and interfaces for data adapters.

This module provides abstract base classes and common utilities
for read-only data adapters.
"""

import logging
import threading
from abc import ABC, abstractmethod
from queue import Queue, Empty
from typing import Any, Callable, Dict, List, Optional, TypeVar

import pandas as pd
from datetime import datetime

from contracts.schemas import CoverageReport

logger = logging.getLogger(__name__)

T = TypeVar('T')


class Reader(ABC):
    """Abstract base class for read-only data adapters."""

    @abstractmethod
    def connect(self) -> None:
        """Establish connection to data source."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Close connection to data source."""
        pass

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


class ConnectionPool:
    """Thread-safe connection pool for managing database connections.
    
    This pool maintains a fixed number of connections and provides
    thread-safe access to them. Connections are reused across requests.
    """

    def __init__(
        self,
        connection_factory: Callable[[], Any],
        pool_size: int = 5,
        max_overflow: int = 10,
        timeout: float = 30.0,
    ):
        """Initialize connection pool.
        
        Args:
            connection_factory: Callable that creates a new connection
            pool_size: Number of connections to maintain in the pool
            max_overflow: Maximum number of additional connections beyond pool_size
            timeout: Timeout in seconds for acquiring a connection
        """
        self._factory = connection_factory
        self._pool_size = pool_size
        self._max_overflow = max_overflow
        self._timeout = timeout
        self._pool: Queue = Queue(maxsize=pool_size + max_overflow)
        self._current_size = 0
        self._lock = threading.Lock()
        self._closed = False
        
        logger.info(f"Initialized connection pool: size={pool_size}, max_overflow={max_overflow}")

    def get_connection(self) -> Any:
        """Get a connection from the pool.
        
        Returns:
            A connection object
            
        Raises:
            RuntimeError: If pool is closed or timeout occurs
        """
        if self._closed:
            raise RuntimeError("Connection pool is closed")
        
        try:
            # Try to get an existing connection from the pool
            return self._pool.get(timeout=self._timeout)
        except Empty:
            # No connections available, try to create a new one
            with self._lock:
                if self._current_size < self._pool_size + self._max_overflow:
                    self._current_size += 1
                    logger.debug(f"Creating new connection (total: {self._current_size})")
                    try:
                        return self._factory()
                    except Exception as e:
                        self._current_size -= 1
                        raise RuntimeError(f"Failed to create connection: {e}") from e
                else:
                    raise RuntimeError(
                        f"Connection pool exhausted (size: {self._current_size}, "
                        f"timeout: {self._timeout}s)"
                    )

    def return_connection(self, conn: Any) -> None:
        """Return a connection to the pool.
        
        Args:
            conn: Connection to return
        """
        if not self._closed:
            try:
                self._pool.put_nowait(conn)
            except Exception:
                # Pool is full, close the connection
                logger.debug("Pool full, closing excess connection")
                with self._lock:
                    self._current_size -= 1
                try:
                    if hasattr(conn, 'close'):
                        conn.close()
                except Exception as e:
                    logger.warning(f"Error closing connection: {e}")

    def close_all(self) -> None:
        """Close all connections in the pool."""
        self._closed = True
        logger.info("Closing connection pool")
        
        # Close all connections in the pool
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                if hasattr(conn, 'close'):
                    conn.close()
            except Empty:
                break
            except Exception as e:
                logger.warning(f"Error closing connection: {e}")
        
        self._current_size = 0

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close_all()


def retry_on_error(max_retries: int = 3, delay: float = 1.0):
    """Decorator for retrying operations on error.

    Args:
        max_retries: Maximum number of retry attempts
        delay: Delay between retries in seconds
    """
    import time
    from functools import wraps

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        time.sleep(delay * (2 ** attempt))  # Exponential backoff
                        logger.debug(
                            f"Retry attempt {attempt + 1}/{max_retries} after error: {e}"
                        )
                    else:
                        logger.error(f"Max retries ({max_retries}) exceeded: {e}")
                        raise last_exception
            return None

        return wrapper

    return decorator


