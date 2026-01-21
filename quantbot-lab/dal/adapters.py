"""Storage port adapters.

This module provides adapters that implement Protocol interfaces
by wrapping repository implementations.
"""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from contracts.ports import ResultsSinkPort, RunsRepositoryPort, ResultsRepositoryPort
from contracts.schemas import RunSpec
from dal.results_repository import ResultsRepository
from dal.runs_repository import RunsRepository

logger = logging.getLogger(__name__)


class RunsRepositoryAdapter(RunsRepositoryPort):
    """Adapter that implements RunsRepositoryPort using RunsRepository."""

    def __init__(self, repository: Optional[RunsRepository] = None):
        """Initialize adapter.

        Args:
            repository: Optional RunsRepository instance (creates new if None)
        """
        self.repository = repository or RunsRepository()
        if not self.repository.is_connected:
            self.repository.connect()

    def save_run(self, run_id: UUID, run_spec: RunSpec, status: str) -> None:
        """Save run metadata.

        Args:
            run_id: Run ID
            run_spec: Run specification
            status: Run status
        """
        import hashlib
        import json

        # Convert RunSpec to dict for storage
        run_spec_dict = run_spec.model_dump() if hasattr(run_spec, "model_dump") else dict(run_spec)
        run_spec_json = json.dumps(run_spec_dict, separators=(",", ":"), default=str)

        # Generate spec hash
        spec_hash = hashlib.sha256(run_spec_json.encode()).hexdigest()[:16]

        self.repository.store_run(
            run_id=str(run_id),
            run_spec=run_spec_dict,
            spec_hash=spec_hash,
            status=status,
        )

    def get_run(self, run_id: UUID) -> Optional[RunSpec]:
        """Get run by ID.

        Args:
            run_id: Run ID

        Returns:
            RunSpec or None if not found
        """
        run_data = self.repository.get_run(str(run_id))
        if not run_data:
            return None

        # Convert dict back to RunSpec
        try:
            return RunSpec(**run_data.get("run_spec", {}))
        except Exception as e:
            logger.error(f"Failed to deserialize RunSpec: {e}")
            return None

    def list_runs(self, filters: Dict[str, Any]) -> List[RunSpec]:
        """List runs with filters.

        Args:
            filters: Filter dictionary (status, limit, offset)

        Returns:
            List of RunSpec instances
        """
        status = filters.get("status")
        limit = filters.get("limit", 100)
        offset = filters.get("offset", 0)

        runs = self.repository.list_runs(status=status, limit=limit, offset=offset)
        results = []

        for run_data in runs:
            try:
                run_spec = RunSpec(**run_data.get("run_spec", {}))
                results.append(run_spec)
            except Exception as e:
                logger.warning(f"Failed to deserialize RunSpec: {e}")
                continue

        return results


class ResultsRepositoryAdapter(ResultsRepositoryPort):
    """Adapter that implements ResultsRepositoryPort using ResultsRepository."""

    def __init__(self, repository: Optional[ResultsRepository] = None):
        """Initialize adapter.

        Args:
            repository: Optional ResultsRepository instance (creates new if None)
        """
        self.repository = repository or ResultsRepository()
        if not self.repository.is_connected:
            self.repository.connect()

    def save_results(self, run_id: UUID, results: Dict[str, Any]) -> None:
        """Save results.

        Args:
            run_id: Run ID
            results: Results dictionary
        """
        # Extract result type and artifact info
        result_type = results.get("type", "default")
        artifact_path = results.get("artifact_path", "")
        artifact_type = results.get("artifact_type", "parquet")

        self.repository.store_result(
            run_id=str(run_id),
            result_type=result_type,
            artifact_path=artifact_path,
            artifact_type=artifact_type,
            fingerprint=results.get("fingerprint"),
            schema_version=results.get("schema_version"),
            row_count=results.get("row_count"),
            min_ts=results.get("min_ts"),
            max_ts=results.get("max_ts"),
            metadata=results.get("metadata"),
        )

    def get_results(self, run_id: UUID) -> Optional[Dict[str, Any]]:
        """Get results for a run.

        Args:
            run_id: Run ID

        Returns:
            Results dictionary or None if not found
        """
        results = self.repository.get_results(str(run_id))
        if not results:
            return None

        # Convert list of results to dictionary
        return {
            "run_id": str(run_id),
            "results": results,
        }


class ResultsSinkAdapter(ResultsSinkPort):
    """Adapter that implements ResultsSinkPort using ResultsRepository."""

    def __init__(self, repository: Optional[ResultsRepository] = None):
        """Initialize adapter.

        Args:
            repository: Optional ResultsRepository instance (creates new if None)
        """
        self.repository = repository or ResultsRepository()
        if not self.repository.is_connected:
            self.repository.connect()

    def store_results(self, run_id: str, results: Dict[str, Any]) -> None:
        """Store simulation results.

        Args:
            run_id: Run identifier
            results: Results dictionary
        """
        # Extract result type and artifact info
        result_type = results.get("type", "default")
        artifact_path = results.get("artifact_path", "")
        artifact_type = results.get("artifact_type", "parquet")

        self.repository.store_result(
            run_id=run_id,
            result_type=result_type,
            artifact_path=artifact_path,
            artifact_type=artifact_type,
            fingerprint=results.get("fingerprint"),
            schema_version=results.get("schema_version"),
            row_count=results.get("row_count"),
            min_ts=results.get("min_ts"),
            max_ts=results.get("max_ts"),
            metadata=results.get("metadata"),
        )

    def get_results(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve simulation results.

        Args:
            run_id: Run identifier

        Returns:
            Results dictionary or None if not found
        """
        results = self.repository.get_results(run_id)
        if not results:
            return None

        return {
            "run_id": run_id,
            "results": results,
        }

