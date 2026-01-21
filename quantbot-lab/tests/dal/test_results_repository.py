"""Comprehensive tests for ResultsRepository."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from dal.results_repository import ResultsRepository


class TestResultsRepository:
    """Tests for ResultsRepository."""

    @pytest.fixture
    def db_path(self):
        """Create temporary database file."""
        import os
        fd, db_path = tempfile.mkstemp(suffix=".duckdb")
        os.close(fd)
        os.unlink(db_path)  # Remove file so DuckDB can create it fresh
        yield db_path
        Path(db_path).unlink(missing_ok=True)

    @pytest.fixture
    def run_id(self):
        """Create a run ID for testing."""
        return "test_run_001"

    @pytest.fixture
    def repo(self, db_path, monkeypatch, run_id):
        """Create repository instance with temporary database."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        # First create runs repository to ensure backtest.runs table exists
        from dal.runs_repository import RunsRepository
        runs_repo = RunsRepository()
        runs_repo.connect()
        # Create a run record for foreign key constraint
        runs_repo.store_run(run_id, {"test": "data"}, "hash123", "pending")
        runs_repo.close()
        
        repo = ResultsRepository()
        repo.connect()
        yield repo
        repo.close()

    def test_initialization(self):
        """Test repository initialization."""
        repo = ResultsRepository()
        assert not repo.is_connected
        assert repo._client is None

    def test_connect(self, db_path, monkeypatch):
        """Test connecting to database."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        # Create runs repository first to ensure backtest.runs table exists
        from dal.runs_repository import RunsRepository
        runs_repo = RunsRepository()
        runs_repo.connect()
        runs_repo.close()
        
        repo = ResultsRepository()
        repo.connect()
        assert repo.is_connected
        assert repo._client is not None
        repo.close()

    def test_connect_already_connected(self, repo):
        """Test connecting when already connected."""
        assert repo.is_connected
        repo.connect()  # Should not raise error
        assert repo.is_connected

    def test_close(self, repo):
        """Test closing connection."""
        assert repo.is_connected
        repo.close()
        assert not repo.is_connected
        assert repo._client is None

    def test_close_not_connected(self):
        """Test closing when not connected."""
        repo = ResultsRepository()
        repo.close()  # Should not raise error
        assert not repo.is_connected

    def test_store_result(self, repo, run_id):
        """Test storing result artifact."""
        result_id = repo.store_result(
            run_id=run_id,
            result_type="metrics",
            artifact_path="/path/to/metrics.parquet",
            artifact_type="parquet",
            fingerprint="abc123",
            schema_version="1.0",
            row_count=100,
            min_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            max_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),
            metadata={"key": "value"}
        )

        assert result_id == f"{run_id}_metrics"

        retrieved = repo.get_result(run_id, "metrics")
        assert retrieved is not None
        assert retrieved["result_id"] == result_id
        assert retrieved["run_id"] == run_id
        assert retrieved["result_type"] == "metrics"
        assert retrieved["artifact_path"] == "/path/to/metrics.parquet"
        assert retrieved["artifact_type"] == "parquet"
        assert retrieved["fingerprint"] == "abc123"
        assert retrieved["schema_version"] == "1.0"
        assert retrieved["row_count"] == 100
        assert retrieved["metadata"] == {"key": "value"}

    def test_store_result_minimal(self, repo, run_id):
        """Test storing result with minimal data."""
        result_id = repo.store_result(
            run_id=run_id,
            result_type="events",
            artifact_path="/path/to/events.parquet",
            artifact_type="parquet"
        )

        retrieved = repo.get_result(run_id, "events")
        assert retrieved is not None
        assert retrieved["result_type"] == "events"
        assert retrieved["fingerprint"] is None
        assert retrieved["schema_version"] is None
        assert retrieved["row_count"] is None

    def test_store_result_with_datetime(self, repo, run_id):
        """Test storing result with datetime timestamps."""
        min_ts = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        max_ts = datetime(2024, 1, 2, 12, 0, 0, tzinfo=timezone.utc)

        repo.store_result(
            run_id=run_id,
            result_type="test",
            artifact_path="/path/to/test.parquet",
            artifact_type="parquet",
            min_ts=min_ts,
            max_ts=max_ts
        )

        retrieved = repo.get_result(run_id, "test")
        # Timestamps are stored as ISO format strings in DB
        # The getter returns them as-is from the DB
        assert retrieved["min_ts"] is not None
        assert retrieved["max_ts"] is not None

    def test_store_result_with_none_datetime(self, repo, run_id):
        """Test storing result with None datetime timestamps."""
        import pandas as pd
        
        repo.store_result(
            run_id=run_id,
            result_type="test",
            artifact_path="/path/to/test.parquet",
            artifact_type="parquet",
            min_ts=None,
            max_ts=None
        )

        retrieved = repo.get_result(run_id, "test")
        # DuckDB returns NaT for NULL timestamps, so check for both None and NaT
        assert retrieved["min_ts"] is None or pd.isna(retrieved["min_ts"])
        assert retrieved["max_ts"] is None or pd.isna(retrieved["max_ts"])

    def test_get_result_not_found(self, repo, run_id):
        """Test getting non-existent result."""
        result = repo.get_result(run_id, "nonexistent")
        assert result is None

    def test_get_results_empty(self, repo, run_id):
        """Test getting results for run with no results."""
        results = repo.get_results(run_id)
        assert results == []

    def test_get_results_multiple(self, repo, run_id):
        """Test getting multiple results for a run."""
        # Store multiple results
        repo.store_result(
            run_id=run_id,
            result_type="metrics",
            artifact_path="/path/to/metrics.parquet",
            artifact_type="parquet"
        )
        repo.store_result(
            run_id=run_id,
            result_type="events",
            artifact_path="/path/to/events.parquet",
            artifact_type="parquet"
        )
        repo.store_result(
            run_id=run_id,
            result_type="trades",
            artifact_path="/path/to/trades.parquet",
            artifact_type="parquet"
        )

        results = repo.get_results(run_id)
        assert len(results) == 3

        # Get specific result
        metrics = repo.get_result(run_id, "metrics")
        assert metrics is not None
        assert metrics["result_type"] == "metrics"

    def test_get_results_ordered(self, repo, run_id):
        """Test that results are ordered by created_at."""
        # Store results with slight delay to ensure different timestamps
        import time
        repo.store_result(
            run_id=run_id,
            result_type="first",
            artifact_path="/path/to/first.parquet",
            artifact_type="parquet"
        )
        time.sleep(0.01)  # Small delay
        repo.store_result(
            run_id=run_id,
            result_type="second",
            artifact_path="/path/to/second.parquet",
            artifact_type="parquet"
        )

        results = repo.get_results(run_id)
        assert len(results) == 2
        assert results[0]["result_type"] == "first"
        assert results[1]["result_type"] == "second"

    def test_store_result_override(self, repo, run_id):
        """Test that storing same result_id overrides previous entry."""
        # Store initial result
        repo.store_result(
            run_id=run_id,
            result_type="metrics",
            artifact_path="/old/path.parquet",
            artifact_type="parquet",
            row_count=100
        )

        # Store again with different data
        repo.store_result(
            run_id=run_id,
            result_type="metrics",
            artifact_path="/new/path.parquet",
            artifact_type="parquet",
            row_count=200
        )

        retrieved = repo.get_result(run_id, "metrics")
        assert retrieved["artifact_path"] == "/new/path.parquet"
        assert retrieved["row_count"] == 200

    def test_store_result_different_runs(self, repo, db_path, monkeypatch):
        """Test storing results for different runs."""
        from dal.runs_repository import RunsRepository
        
        run_id_1 = "run_001"
        run_id_2 = "run_002"

        # Create runs for foreign key constraint
        runs_repo = RunsRepository()
        runs_repo.connect()
        runs_repo.store_run(run_id_1, {"test": 1}, "hash1", "pending")
        runs_repo.store_run(run_id_2, {"test": 2}, "hash2", "pending")
        runs_repo.close()

        repo.store_result(
            run_id=run_id_1,
            result_type="metrics",
            artifact_path="/run1/metrics.parquet",
            artifact_type="parquet"
        )
        repo.store_result(
            run_id=run_id_2,
            result_type="metrics",
            artifact_path="/run2/metrics.parquet",
            artifact_type="parquet"
        )

        results_1 = repo.get_results(run_id_1)
        results_2 = repo.get_results(run_id_2)

        assert len(results_1) == 1
        assert len(results_2) == 1
        assert results_1[0]["run_id"] == run_id_1
        assert results_2[0]["run_id"] == run_id_2

    def test_store_result_not_connected(self, run_id):
        """Test storing result when not connected."""
        repo = ResultsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.store_result(
                run_id=run_id,
                result_type="metrics",
                artifact_path="/path/to/metrics.parquet",
                artifact_type="parquet"
            )

    def test_get_result_not_connected(self, run_id):
        """Test getting result when not connected."""
        repo = ResultsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.get_result(run_id, "metrics")

    def test_get_results_not_connected(self, run_id):
        """Test getting results when not connected."""
        repo = ResultsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.get_results(run_id)

    def test_context_manager(self, db_path, monkeypatch):
        """Test repository as context manager."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        # Create runs repository first to ensure backtest.runs table exists
        from dal.runs_repository import RunsRepository
        runs_repo = RunsRepository()
        runs_repo.connect()
        runs_repo.close()
        
        with ResultsRepository() as repo:
            assert repo.is_connected
        assert not repo.is_connected

    def test_result_id_format(self, repo, run_id):
        """Test that result_id is formatted correctly."""
        result_id = repo.store_result(
            run_id=run_id,
            result_type="test_type",
            artifact_path="/path/to/test.parquet",
            artifact_type="parquet"
        )

        assert result_id == f"{run_id}_test_type"

    def test_metadata_json_roundtrip(self, repo, run_id):
        """Test that metadata JSON serialization works correctly."""
        metadata = {
            "nested": {"key": "value"},
            "array": [1, 2, 3],
            "null_value": None,
            "boolean": True,
            "number": 42.5
        }

        repo.store_result(
            run_id=run_id,
            result_type="test",
            artifact_path="/path/to/test.parquet",
            artifact_type="parquet",
            metadata=metadata
        )

        retrieved = repo.get_result(run_id, "test")
        assert retrieved["metadata"] == metadata
        assert retrieved["metadata"]["nested"]["key"] == "value"
        assert retrieved["metadata"]["array"] == [1, 2, 3]
        assert retrieved["metadata"]["boolean"] is True
        assert retrieved["metadata"]["number"] == 42.5

