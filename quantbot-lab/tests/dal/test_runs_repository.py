"""Comprehensive tests for RunsRepository."""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from dal.runs_repository import RunsRepository


class TestRunsRepository:
    """Tests for RunsRepository."""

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
    def repo(self, db_path, monkeypatch):
        """Create repository instance with temporary database."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        repo = RunsRepository()
        repo.connect()
        yield repo
        repo.close()

    def test_initialization(self):
        """Test repository initialization."""
        repo = RunsRepository()
        assert not repo.is_connected
        assert repo._client is None

    def test_connect(self, db_path, monkeypatch):
        """Test connecting to database."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        repo = RunsRepository()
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
        repo = RunsRepository()
        repo.close()  # Should not raise error
        assert not repo.is_connected

    def test_store_run(self, repo):
        """Test storing backtest run."""
        run_id = "run_001"
        run_spec = {
            "strategy_id": "test_strategy",
            "start_time": "2024-01-01T00:00:00Z",
            "end_time": "2024-01-02T00:00:00Z"
        }
        spec_hash = "abc123"

        repo.store_run(run_id, run_spec, spec_hash, "pending")

        retrieved = repo.get_run(run_id)
        assert retrieved is not None
        assert retrieved["run_id"] == run_id
        assert retrieved["run_spec"] == run_spec
        assert retrieved["spec_hash"] == spec_hash
        assert retrieved["status"] == "pending"

    def test_store_run_default_status(self, repo):
        """Test storing run with default status."""
        run_id = "run_002"
        run_spec = {"strategy_id": "test"}
        spec_hash = "def456"

        repo.store_run(run_id, run_spec, spec_hash)

        retrieved = repo.get_run(run_id)
        assert retrieved["status"] == "pending"

    def test_get_run_not_found(self, repo):
        """Test getting non-existent run."""
        result = repo.get_run("nonexistent")
        assert result is None

    def test_update_run_status_running(self, repo):
        """Test updating run status to running."""
        run_id = "run_003"
        repo.store_run(run_id, {"test": "data"}, "hash123")

        repo.update_run_status(run_id, "running")

        retrieved = repo.get_run(run_id)
        assert retrieved["status"] == "running"
        assert retrieved["started_at"] is not None

    def test_update_run_status_complete(self, repo):
        """Test updating run status to complete."""
        run_id = "run_004"
        repo.store_run(run_id, {"test": "data"}, "hash456")

        summary = {"total_trades": 100, "profit": 1000.0}
        repo.update_run_status(run_id, "complete", summary=summary)

        retrieved = repo.get_run(run_id)
        assert retrieved["status"] == "complete"
        assert retrieved["completed_at"] is not None
        assert retrieved["summary"] == summary

    def test_update_run_status_failed(self, repo):
        """Test updating run status to failed."""
        run_id = "run_005"
        repo.store_run(run_id, {"test": "data"}, "hash789")

        error_message = "Test error"
        repo.update_run_status(run_id, "failed", error_message=error_message)

        retrieved = repo.get_run(run_id)
        assert retrieved["status"] == "failed"
        assert retrieved["failed_at"] is not None
        assert retrieved["error_message"] == error_message

    def test_update_run_status_other(self, repo):
        """Test updating run status to other status."""
        run_id = "run_006"
        repo.store_run(run_id, {"test": "data"}, "hash000")

        repo.update_run_status(run_id, "cancelled")

        retrieved = repo.get_run(run_id)
        assert retrieved["status"] == "cancelled"

    def test_list_runs_empty(self, repo):
        """Test listing runs when none exist."""
        runs = repo.list_runs()
        assert runs == []

    def test_list_runs_all(self, repo):
        """Test listing all runs."""
        # Create multiple runs
        for i in range(5):
            run_id = f"run_{i:03d}"
            repo.store_run(run_id, {"index": i}, f"hash{i}")

        runs = repo.list_runs()
        assert len(runs) == 5
        # Should be ordered by created_at DESC
        assert runs[0]["run_id"] == "run_004"

    def test_list_runs_with_status_filter(self, repo):
        """Test listing runs with status filter."""
        # Create runs with different statuses
        repo.store_run("run_pending", {"test": 1}, "hash1", "pending")
        repo.store_run("run_running", {"test": 2}, "hash2", "running")
        repo.store_run("run_complete", {"test": 3}, "hash3", "complete")

        pending_runs = repo.list_runs(status="pending")
        assert len(pending_runs) == 1
        assert pending_runs[0]["run_id"] == "run_pending"

        complete_runs = repo.list_runs(status="complete")
        assert len(complete_runs) == 1
        assert complete_runs[0]["run_id"] == "run_complete"

    def test_list_runs_with_limit(self, repo):
        """Test listing runs with limit."""
        # Create multiple runs
        for i in range(10):
            run_id = f"run_{i:03d}"
            repo.store_run(run_id, {"index": i}, f"hash{i}")

        runs = repo.list_runs(limit=5)
        assert len(runs) == 5

    def test_list_runs_with_offset(self, repo):
        """Test listing runs with offset."""
        # Create multiple runs
        for i in range(10):
            run_id = f"run_{i:03d}"
            repo.store_run(run_id, {"index": i}, f"hash{i}")

        runs = repo.list_runs(limit=5, offset=5)
        assert len(runs) == 5
        # Should skip first 5
        assert runs[0]["run_id"] == "run_004"

    def test_list_runs_with_status_limit_offset(self, repo):
        """Test listing runs with status, limit, and offset."""
        # Create runs with different statuses
        for i in range(5):
            status = "pending" if i < 3 else "complete"
            repo.store_run(f"run_{i:03d}", {"index": i}, f"hash{i}", status)

        pending_runs = repo.list_runs(status="pending", limit=2, offset=0)
        assert len(pending_runs) == 2

        pending_runs_offset = repo.list_runs(status="pending", limit=2, offset=2)
        assert len(pending_runs_offset) == 1

    def test_store_run_not_connected(self):
        """Test storing run when not connected."""
        repo = RunsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.store_run("run_001", {}, "hash")

    def test_get_run_not_connected(self):
        """Test getting run when not connected."""
        repo = RunsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.get_run("run_001")

    def test_update_run_status_not_connected(self):
        """Test updating status when not connected."""
        repo = RunsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.update_run_status("run_001", "running")

    def test_list_runs_not_connected(self):
        """Test listing runs when not connected."""
        repo = RunsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.list_runs()

    def test_context_manager(self, db_path, monkeypatch):
        """Test repository as context manager."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        with RunsRepository() as repo:
            assert repo.is_connected
        assert not repo.is_connected

    def test_store_run_override(self, repo):
        """Test that storing same run_id overrides previous entry."""
        run_id = "run_007"
        repo.store_run(run_id, {"old": "data"}, "old_hash", "pending")
        repo.store_run(run_id, {"new": "data"}, "new_hash", "running")

        retrieved = repo.get_run(run_id)
        assert retrieved["run_spec"] == {"new": "data"}
        assert retrieved["spec_hash"] == "new_hash"
        assert retrieved["status"] == "running"

    def test_run_spec_json_roundtrip(self, repo):
        """Test that run_spec JSON serialization works correctly."""
        run_id = "run_008"
        run_spec = {
            "strategy_id": "test",
            "nested": {"key": "value"},
            "array": [1, 2, 3],
            "null_value": None
        }
        spec_hash = "hash123"

        repo.store_run(run_id, run_spec, spec_hash)
        retrieved = repo.get_run(run_id)

        assert retrieved["run_spec"] == run_spec
        # Verify JSON roundtrip preserves structure
        assert retrieved["run_spec"]["nested"]["key"] == "value"
        assert retrieved["run_spec"]["array"] == [1, 2, 3]

