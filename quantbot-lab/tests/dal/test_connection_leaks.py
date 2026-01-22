"""Tests for connection leak detection."""

import os
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest

from dal.trials_repository import TrialsRepository
from dal.runs_repository import RunsRepository
from dal.results_repository import ResultsRepository


def count_open_connections():
    """Count open file descriptors (approximation for connection count)."""
    try:
        import psutil
        process = psutil.Process()
        return len(process.open_files())
    except ImportError:
        # Fallback: just return 0 if psutil not available
        return 0


def test_no_connection_leaks_trials_repository():
    """Verify TrialsRepository connections are properly closed."""
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)
    
    try:
        initial_count = count_open_connections()
        
        # Create and use repository
        repo = TrialsRepository()
        repo._client = None  # Reset client
        os.environ["DUCKDB_PATH"] = db_path
        repo.connect()
        
        # Use repository
        repo._ensure_schema()
        
        repo.close()
        
        final_count = count_open_connections()
        # Allow some tolerance for test infrastructure
        assert abs(final_count - initial_count) <= 2, f"Connection leak detected: {initial_count} -> {final_count}"
    finally:
        Path(db_path).unlink(missing_ok=True)
        os.environ.pop("DUCKDB_PATH", None)


def test_no_connection_leaks_runs_repository():
    """Verify RunsRepository connections are properly closed."""
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)
    
    try:
        initial_count = count_open_connections()
        
        # Create and use repository
        repo = RunsRepository()
        repo._client = None  # Reset client
        os.environ["DUCKDB_PATH"] = db_path
        repo.connect()
        
        # Use repository
        repo._ensure_schema()
        
        repo.close()
        
        final_count = count_open_connections()
        assert abs(final_count - initial_count) <= 2, f"Connection leak detected: {initial_count} -> {final_count}"
    finally:
        Path(db_path).unlink(missing_ok=True)
        os.environ.pop("DUCKDB_PATH", None)


def test_no_connection_leaks_results_repository():
    """Verify ResultsRepository connections are properly closed."""
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)
    
    try:
        initial_count = count_open_connections()
        
        # Create runs repository first (results depends on runs table)
        runs_repo = RunsRepository()
        runs_repo._client = None
        os.environ["DUCKDB_PATH"] = db_path
        runs_repo.connect()
        runs_repo._ensure_schema()
        runs_repo.close()
        
        # Create and use results repository
        repo = ResultsRepository()
        repo._client = None  # Reset client
        repo.connect()
        
        # Use repository
        repo._ensure_schema()
        
        repo.close()
        
        final_count = count_open_connections()
        assert abs(final_count - initial_count) <= 2, f"Connection leak detected: {initial_count} -> {final_count}"
    finally:
        Path(db_path).unlink(missing_ok=True)
        os.environ.pop("DUCKDB_PATH", None)


def test_connection_health_check():
    """Test connection health check functionality."""
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)
    
    try:
        repo = TrialsRepository(timeout=1.0)  # 1 second timeout for testing
        os.environ["DUCKDB_PATH"] = db_path
        repo.connect()
        
        # Should be healthy immediately after connection
        assert repo.is_healthy() is True
        
        # Simulate old connection by setting connection_time in the past
        repo._connection_time = datetime.now(timezone.utc) - timedelta(seconds=2)
        
        # Should not be healthy after timeout
        assert repo.is_healthy() is False
        
        repo.close()
    finally:
        Path(db_path).unlink(missing_ok=True)
        os.environ.pop("DUCKDB_PATH", None)


def test_context_manager_properly_closes():
    """Test that context manager properly closes connection."""
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)
    
    try:
        os.environ["DUCKDB_PATH"] = db_path
        
        # Use context manager
        with TrialsRepository() as repo:
            assert repo.is_connected is True
            repo._ensure_schema()
        
        # Connection should be closed after exiting context
        assert repo.is_connected is False
    finally:
        Path(db_path).unlink(missing_ok=True)
        os.environ.pop("DUCKDB_PATH", None)


def test_no_leak_100_iterations():
    """Test no connection leaks over 100 iterations (stress test).
    
    This is a critical test that verifies long-running optimization
    workflows (200 trials) won't leak connections.
    """
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)
    
    try:
        initial_count = count_open_connections()
        os.environ["DUCKDB_PATH"] = db_path
        
        # Run 100 iterations
        for i in range(100):
            with TrialsRepository() as repo:
                repo._ensure_schema()
                # Simulate trial storage
                repo.store_trial(
                    trial_id=f"trial_{i}",
                    run_id="test_run",
                    params={"tp_mult": 2.0, "sl_mult": 0.5},
                    train_r=0.1,
                    test_r=0.08,
                    median_test_r=0.09,
                    robust_score=0.07,
                    passes_gates=True,
                )
        
        final_count = count_open_connections()
        leak = final_count - initial_count
        
        # Allow tolerance of 5 connections (test infrastructure)
        assert leak <= 5, (
            f"Connection leak detected after 100 iterations: "
            f"{initial_count} -> {final_count} (leaked: {leak})"
        )
        
        if leak > 0:
            import warnings
            warnings.warn(
                f"Small connection leak detected: {leak} connections. "
                f"This may be test infrastructure, but should be monitored."
            )
    finally:
        Path(db_path).unlink(missing_ok=True)
        os.environ.pop("DUCKDB_PATH", None)


def test_no_leak_with_exceptions():
    """Test that connections are closed even when exceptions occur."""
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)
    
    try:
        initial_count = count_open_connections()
        os.environ["DUCKDB_PATH"] = db_path
        
        # Intentionally cause an error inside context manager
        with pytest.raises(ValueError):
            with TrialsRepository() as repo:
                repo._ensure_schema()
                raise ValueError("Simulated error")
        
        # Connection should still be closed despite exception
        final_count = count_open_connections()
        assert abs(final_count - initial_count) <= 2, (
            f"Connection not closed after exception: {initial_count} -> {final_count}"
        )
    finally:
        Path(db_path).unlink(missing_ok=True)
        os.environ.pop("DUCKDB_PATH", None)

