"""Tests for storage port adapters."""

import tempfile
from pathlib import Path
from uuid import uuid4

import pytest

from contracts.schemas import RunSpec
from dal.adapters import ResultsRepositoryAdapter, ResultsSinkAdapter, RunsRepositoryAdapter
from dal.results_repository import ResultsRepository
from dal.runs_repository import RunsRepository


def test_runs_repository_adapter():
    """Test RunsRepositoryAdapter."""
    import os
    import tempfile
    # Create a proper temp file path without creating an empty file
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)  # Close file descriptor but keep path
    os.unlink(db_path)  # Remove the file so DuckDB can create it properly

    try:
        from adapters.duckdb_writer import DuckDBWriter
        repository = RunsRepository()
        repository._client = DuckDBWriter(database_path=db_path)
        repository._client.connect()
        repository._ensure_schema()

        adapter = RunsRepositoryAdapter(repository=repository)

        run_id = uuid4()
        run_spec = RunSpec(
            strategy_id="test_strategy",
            start_time="2024-01-01T00:00:00Z",
            end_time="2024-01-02T00:00:00Z",
        )

        # Save run
        adapter.save_run(run_id, run_spec, "pending")

        # Get run
        retrieved = adapter.get_run(run_id)
        assert retrieved is not None
        assert retrieved.strategy_id == "test_strategy"

        # List runs
        runs = adapter.list_runs({"status": "pending"})
        assert len(runs) == 1

        repository.close()

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_results_repository_adapter():
    """Test ResultsRepositoryAdapter."""
    with tempfile.NamedTemporaryFile(suffix=".duckdb", delete=False) as f:
        db_path = f.name

    try:
        repository = ResultsRepository()
        repository._client = ResultsRepository._client.__class__(database_path=db_path, read_only=False)
        repository._client.connect()
        repository._ensure_schema()

        adapter = ResultsRepositoryAdapter(repository=repository)

        run_id = uuid4()
        results = {
            "type": "metrics",
            "artifact_path": "/path/to/results.parquet",
            "artifact_type": "parquet",
            "row_count": 100,
        }

        # Save results
        adapter.save_results(run_id, results)

        # Get results
        retrieved = adapter.get_results(run_id)
        assert retrieved is not None
        assert retrieved["run_id"] == str(run_id)
        assert len(retrieved["results"]) == 1

        repository.close()

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_results_sink_adapter():
    """Test ResultsSinkAdapter."""
    import os
    import tempfile
    # Create a proper temp file path without creating an empty file
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)  # Close file descriptor but keep path
    os.unlink(db_path)  # Remove the file so DuckDB can create it properly

    try:
        from adapters.duckdb_writer import DuckDBWriter
        repository = ResultsRepository()
        repository._client = DuckDBWriter(database_path=db_path)
        repository._client.connect()
        repository._ensure_schema()

        adapter = ResultsSinkAdapter(repository=repository)

        run_id = "test_run_123"
        results = {
            "type": "metrics",
            "artifact_path": "/path/to/results.parquet",
            "artifact_type": "parquet",
        }

        # Store results
        adapter.store_results(run_id, results)

        # Get results
        retrieved = adapter.get_results(run_id)
        assert retrieved is not None
        assert retrieved["run_id"] == run_id

        repository.close()

    finally:
        Path(db_path).unlink(missing_ok=True)

