"""Workflow context for dependency injection.

This module provides a context object that holds all dependencies
needed for workflow execution, enabling clean dependency injection.
"""

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader
from dal.results_repository import ResultsRepository
from dal.runs_repository import RunsRepository
from dal.trials_repository import TrialsRepository
from materializer.materializer import Materializer
from observability.errors import ErrorTracker
from observability.logging import RunScopedLogger
from observability.metrics import MetricsCollector

logger = logging.getLogger(__name__)


class WorkflowContext:
    """Context object for workflow execution.

    Provides dependency injection for:
    - Data readers (ClickHouse, DuckDB)
    - Repositories (runs, results, trials)
    - Materializer
    - Observability (logging, metrics, errors)
    """

    def __init__(
        self,
        output_dir: Path,
        db_path: Optional[str] = None,
        clickhouse_host: Optional[str] = None,
        run_id: Optional[str] = None,
    ):
        """Initialize workflow context.

        Args:
            output_dir: Output directory for artifacts
            db_path: Optional DuckDB path (uses env var if None)
            clickhouse_host: Optional ClickHouse host (uses env var if None)
            run_id: Optional run ID for scoped logging
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.db_path = db_path
        self.clickhouse_host = clickhouse_host
        self.run_id = run_id

        # Data readers
        self._clickhouse_reader: Optional[ClickHouseReader] = None
        self._duckdb_reader: Optional[DuckDBReader] = None

        # Repositories
        self._runs_repository: Optional[RunsRepository] = None
        self._results_repository: Optional[ResultsRepository] = None
        self._trials_repository: Optional[TrialsRepository] = None

        # Materializer
        self._materializer: Optional[Materializer] = None

        # Observability
        self._logger: Optional[RunScopedLogger] = None
        self._metrics: Optional[MetricsCollector] = None
        self._errors: Optional[ErrorTracker] = None

    @property
    def clickhouse_reader(self) -> ClickHouseReader:
        """Get ClickHouse reader (lazy initialization)."""
        if self._clickhouse_reader is None:
            self._clickhouse_reader = ClickHouseReader(host=self.clickhouse_host)
            self._clickhouse_reader.connect()
        return self._clickhouse_reader

    @property
    def duckdb_reader(self) -> DuckDBReader:
        """Get DuckDB reader (lazy initialization)."""
        if self._duckdb_reader is None:
            self._duckdb_reader = DuckDBReader(database_path=self.db_path)
            self._duckdb_reader.connect()
        return self._duckdb_reader

    @property
    def runs_repository(self) -> RunsRepository:
        """Get runs repository (lazy initialization)."""
        if self._runs_repository is None:
            self._runs_repository = RunsRepository()
            self._runs_repository.connect()
        return self._runs_repository

    @property
    def results_repository(self) -> ResultsRepository:
        """Get results repository (lazy initialization)."""
        if self._results_repository is None:
            self._results_repository = ResultsRepository()
            self._results_repository.connect()
        return self._results_repository

    @property
    def trials_repository(self) -> TrialsRepository:
        """Get trials repository (lazy initialization)."""
        if self._trials_repository is None:
            self._trials_repository = TrialsRepository()
            self._trials_repository.connect()
        return self._trials_repository

    @property
    def materializer(self) -> Materializer:
        """Get materializer (lazy initialization)."""
        if self._materializer is None:
            self._materializer = Materializer(output_dir=self.output_dir)
        return self._materializer

    @property
    def logger(self) -> RunScopedLogger:
        """Get run-scoped logger (lazy initialization)."""
        if self._logger is None:
            from uuid import UUID
            run_uuid = UUID(self.run_id) if self.run_id else None
            self._logger = RunScopedLogger(
                name="workflow",
                run_id=run_uuid,
                run_type="optimization",
            )
        return self._logger

    @property
    def metrics(self) -> MetricsCollector:
        """Get metrics collector (lazy initialization)."""
        if self._metrics is None:
            from observability.metrics import get_metrics_collector
            self._metrics = get_metrics_collector()
        return self._metrics

    @property
    def errors(self) -> ErrorTracker:
        """Get error tracker (lazy initialization)."""
        if self._errors is None:
            from observability.errors import get_error_tracker
            self._errors = get_error_tracker()
        return self._errors

    def close_all(self) -> None:
        """Close all connections."""
        if self._clickhouse_reader:
            self._clickhouse_reader.close()
        if self._duckdb_reader:
            self._duckdb_reader.close()
        if self._runs_repository:
            self._runs_repository.close()
        if self._results_repository:
            self._results_repository.close()
        if self._trials_repository:
            self._trials_repository.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close_all()
        return False

