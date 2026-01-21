"""Comprehensive tests for TrialsRepository."""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from dal.trials_repository import TrialsRepository


class TestTrialsRepository:
    """Tests for TrialsRepository."""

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
        repo = TrialsRepository()
        repo.connect()
        yield repo
        repo.close()

    def test_initialization(self):
        """Test repository initialization."""
        repo = TrialsRepository()
        assert not repo.is_connected
        assert repo._client is None

    def test_connect(self, db_path, monkeypatch):
        """Test connecting to database."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        repo = TrialsRepository()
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
        repo = TrialsRepository()
        repo.close()  # Should not raise error
        assert not repo.is_connected

    def test_store_optimization_run(self, repo):
        """Test storing optimization run."""
        run_id = "test_run_001"
        config = {"n_trials": 100, "n_clusters": 3}
        
        repo.store_optimization_run(
            run_id=run_id,
            mode="island-gates",
            config=config,
            n_trials=100,
            n_clusters=3,
            stress_lanes_preset="full"
        )

        retrieved = repo.get_optimization_run(run_id)
        assert retrieved is not None
        assert retrieved["run_id"] == run_id
        assert retrieved["mode"] == "island-gates"
        assert retrieved["status"] == "pending"
        assert retrieved["config"] == config
        assert retrieved["n_trials"] == 100
        assert retrieved["n_clusters"] == 3
        assert retrieved["stress_lanes_preset"] == "full"

    def test_store_optimization_run_no_config(self, repo):
        """Test storing optimization run without config."""
        run_id = "test_run_002"
        
        repo.store_optimization_run(run_id=run_id)
        
        retrieved = repo.get_optimization_run(run_id)
        assert retrieved is not None
        assert retrieved["run_id"] == run_id
        assert retrieved["config"] == {}

    def test_get_optimization_run_not_found(self, repo):
        """Test getting non-existent optimization run."""
        result = repo.get_optimization_run("nonexistent")
        assert result is None

    def test_update_run_status(self, repo):
        """Test updating run status."""
        run_id = "test_run_003"
        repo.store_optimization_run(run_id=run_id)
        
        repo.update_run_status(run_id, "running", "discovery")
        
        retrieved = repo.get_optimization_run(run_id)
        assert retrieved["status"] == "running"
        assert retrieved["current_phase"] == "discovery"

    def test_update_run_status_no_phase(self, repo):
        """Test updating run status without phase."""
        run_id = "test_run_004"
        repo.store_optimization_run(run_id=run_id)
        
        repo.update_run_status(run_id, "complete")
        
        retrieved = repo.get_optimization_run(run_id)
        assert retrieved["status"] == "complete"

    def test_store_trial(self, repo):
        """Test storing trial result."""
        run_id = "test_run_005"
        repo.store_optimization_run(run_id=run_id)
        
        trial_id = "trial_001"
        params = {"stop_loss": 0.1, "take_profit": 0.2}
        
        repo.store_trial(
            trial_id=trial_id,
            run_id=run_id,
            params=params,
            train_r=0.5,
            test_r=0.4,
            median_test_r=0.35,
            robust_score=0.3,
            pessimistic_r=0.25,
            ratio=1.2,
            passes_gates=True,
            gate_failures=["gate1"],
            median_dd_pre2x=0.3,
            p75_dd_pre2x=0.4,
            hit2x_pct=0.35
        )

        trials = repo.get_trials(run_id)
        assert len(trials) == 1
        trial = trials[0]
        assert trial["trial_id"] == trial_id
        assert trial["run_id"] == run_id
        assert trial["params"] == params
        assert trial["train_r"] == 0.5
        assert trial["test_r"] == 0.4
        assert trial["median_test_r"] == 0.35
        assert trial["robust_score"] == 0.3
        assert trial["pessimistic_r"] == 0.25
        assert trial["ratio"] == 1.2
        assert trial["passes_gates"] is True
        assert trial["gate_failures"] == ["gate1"]
        assert trial["median_dd_pre2x"] == 0.3
        assert trial["p75_dd_pre2x"] == 0.4
        assert trial["hit2x_pct"] == 0.35

    def test_store_trial_minimal(self, repo):
        """Test storing trial with minimal data."""
        run_id = "test_run_006"
        repo.store_optimization_run(run_id=run_id)
        
        trial_id = "trial_002"
        params = {"stop_loss": 0.1}
        
        repo.store_trial(
            trial_id=trial_id,
            run_id=run_id,
            params=params
        )

        trials = repo.get_trials(run_id)
        assert len(trials) == 1
        trial = trials[0]
        assert trial["trial_id"] == trial_id
        assert trial["params"] == params
        assert trial["passes_gates"] is False
        assert trial["gate_failures"] == []

    def test_get_trials_empty(self, repo):
        """Test getting trials for run with no trials."""
        run_id = "test_run_007"
        repo.store_optimization_run(run_id=run_id)
        
        trials = repo.get_trials(run_id)
        assert trials == []

    def test_get_trials_multiple(self, repo):
        """Test getting multiple trials."""
        run_id = "test_run_008"
        repo.store_optimization_run(run_id=run_id)
        
        for i in range(3):
            repo.store_trial(
                trial_id=f"trial_{i:03d}",
                run_id=run_id,
                params={"index": i}
            )

        trials = repo.get_trials(run_id)
        assert len(trials) == 3
        # Should be ordered by created_at
        assert trials[0]["trial_id"] == "trial_000"
        assert trials[2]["trial_id"] == "trial_002"

    def test_store_phase(self, repo):
        """Test storing phase."""
        run_id = "test_run_009"
        repo.store_optimization_run(run_id=run_id)
        
        phase_id = "phase_001"
        config = {"n_trials": 100}
        input_summary = {"n_trials": 50}
        output_summary = {"n_trials": 50, "n_pass": 20}
        
        repo.store_phase(
            phase_id=phase_id,
            run_id=run_id,
            phase_name="discovery",
            status="running",
            config=config,
            input_summary=input_summary,
            output_summary=output_summary
        )

        phase = repo.get_phase_status(run_id)
        assert phase is not None
        assert phase["phase_id"] == phase_id
        assert phase["phase_name"] == "discovery"
        assert phase["status"] == "running"
        assert phase["config"] == config
        assert phase["input_summary"] == input_summary
        assert phase["output_summary"] == output_summary

    def test_store_phase_minimal(self, repo):
        """Test storing phase with minimal data."""
        run_id = "test_run_010"
        repo.store_optimization_run(run_id=run_id)
        
        phase_id = "phase_002"
        repo.store_phase(
            phase_id=phase_id,
            run_id=run_id,
            phase_name="clustering"
        )

        phase = repo.get_phase_status(run_id)
        assert phase is not None
        assert phase["phase_id"] == phase_id
        assert phase["phase_name"] == "clustering"
        assert phase["status"] == "pending"

    def test_complete_phase(self, repo):
        """Test completing phase."""
        run_id = "test_run_011"
        repo.store_optimization_run(run_id=run_id)
        
        phase_id = "phase_003"
        repo.store_phase(
            phase_id=phase_id,
            run_id=run_id,
            phase_name="discovery",
            status="running"
        )

        output_summary = {"completed": True}
        repo.complete_phase(phase_id, output_summary)

        # Completed phases should not be returned by get_phase_status
        phase = repo.get_phase_status(run_id)
        assert phase is None

    def test_get_phase_status_no_phase(self, repo):
        """Test getting phase status when no active phase."""
        run_id = "test_run_012"
        repo.store_optimization_run(run_id=run_id)
        
        phase = repo.get_phase_status(run_id)
        assert phase is None

    def test_store_trial_not_connected(self):
        """Test storing trial when not connected."""
        repo = TrialsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.store_trial("trial_001", "run_001", {})

    def test_get_optimization_run_not_connected(self):
        """Test getting run when not connected."""
        repo = TrialsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.get_optimization_run("run_001")

    def test_update_run_status_not_connected(self):
        """Test updating status when not connected."""
        repo = TrialsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.update_run_status("run_001", "running")

    def test_get_trials_not_connected(self):
        """Test getting trials when not connected."""
        repo = TrialsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.get_trials("run_001")

    def test_store_phase_not_connected(self):
        """Test storing phase when not connected."""
        repo = TrialsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.store_phase("phase_001", "run_001", "discovery")

    def test_complete_phase_not_connected(self):
        """Test completing phase when not connected."""
        repo = TrialsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.complete_phase("phase_001")

    def test_get_phase_status_not_connected(self):
        """Test getting phase status when not connected."""
        repo = TrialsRepository()
        with pytest.raises(RuntimeError, match="not connected"):
            repo.get_phase_status("run_001")

    def test_context_manager(self, db_path, monkeypatch):
        """Test repository as context manager."""
        monkeypatch.setenv("QUANTBOT_DUCKDB_PATH", db_path)
        with TrialsRepository() as repo:
            assert repo.is_connected
        assert not repo.is_connected

    def test_store_optimization_run_override(self, repo):
        """Test that storing same run_id overrides previous entry."""
        run_id = "test_run_013"
        repo.store_optimization_run(run_id=run_id, mode="island-gates", n_trials=100)
        repo.store_optimization_run(run_id=run_id, mode="island-gates", n_trials=200)
        
        retrieved = repo.get_optimization_run(run_id)
        assert retrieved["n_trials"] == 200

    def test_store_trial_override(self, repo):
        """Test that storing same trial_id overrides previous entry."""
        run_id = "test_run_014"
        repo.store_optimization_run(run_id=run_id)
        
        trial_id = "trial_003"
        repo.store_trial(trial_id, run_id, {"value": 1})
        repo.store_trial(trial_id, run_id, {"value": 2})
        
        trials = repo.get_trials(run_id)
        assert len(trials) == 1
        assert trials[0]["params"]["value"] == 2

