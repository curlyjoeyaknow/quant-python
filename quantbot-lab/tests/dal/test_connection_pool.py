"""Tests for connection pooling."""

import tempfile
from pathlib import Path

import pytest

from adapters.duckdb_writer import DuckDBWriter
from dal.connection_pool import ConnectionPool, RetryableConnectionPool, retry_on_failure


def test_connection_pool_basic():
    """Test basic connection pool functionality."""
    import tempfile
    import os
    # Create a proper temp file path without creating an empty file
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)  # Close file descriptor but keep path
    os.unlink(db_path)  # Remove the file so DuckDB can create it properly

    try:
        pool = ConnectionPool(db_path=db_path, max_connections=2, read_only=False)

        # Get connection and use it
        with pool.get_connection() as conn:
            conn.execute("CREATE TABLE test (id INTEGER)")
            conn.execute("INSERT INTO test VALUES (1)")

        # Get another connection and verify data
        with pool.get_connection() as conn:
            result = conn.query("SELECT * FROM test")
            assert len(result) == 1
            assert result[0]["id"] == 1

        pool.close_all()

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_connection_pool_max_connections():
    """Test that connection pool respects max connections."""
    import tempfile
    import os
    # Create a proper temp file path without creating an empty file
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)  # Close file descriptor but keep path
    os.unlink(db_path)  # Remove the file so DuckDB can create it properly

    try:
        pool = ConnectionPool(db_path=db_path, max_connections=2, read_only=False)

        # Create connections up to max
        conn1 = None
        conn2 = None
        try:
            conn1 = pool.get_connection().__enter__()
            conn2 = pool.get_connection().__enter__()

            # Pool should be at max capacity
            assert len(pool._active) == 2
            assert len(pool._pool) == 0

        finally:
            if conn1:
                pool.get_connection().__exit__(None, None, None)
            if conn2:
                pool.get_connection().__exit__(None, None, None)

        pool.close_all()

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_retry_decorator():
    """Test retry decorator."""
    call_count = [0]

    @retry_on_failure(max_attempts=3, initial_delay=0.01)
    def failing_function():
        call_count[0] += 1
        if call_count[0] < 3:
            raise ValueError("Test error")
        return "success"

    result = failing_function()
    assert result == "success"
    assert call_count[0] == 3


def test_retry_decorator_max_attempts():
    """Test that retry decorator respects max attempts."""
    call_count = [0]

    @retry_on_failure(max_attempts=2, initial_delay=0.01)
    def always_failing_function():
        call_count[0] += 1
        raise ValueError("Test error")

    with pytest.raises(ValueError, match="Test error"):
        always_failing_function()

    assert call_count[0] == 2

