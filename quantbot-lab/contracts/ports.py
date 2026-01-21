"""Port interfaces for QuantBot Backtesting Lab.

This module defines Protocol-based port interfaces following the Ports & Adapters pattern.
Ports define contracts that adapters must implement, enabling dependency inversion
and testability.

All ports use typing.Protocol to define interfaces without requiring inheritance.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Protocol
from uuid import UUID

from contracts.schemas import (
    Alert,
    Candle,
    CoverageReport,
    RunSpec,
    StressLane,
    StressLaneResult,
)


class CandleSlicePort(Protocol):
    """Port for exporting candle slices."""

    def export_slice(
        self,
        tokens: List[str],
        from_time: datetime,
        to_time: datetime,
        interval: str,
        output_path: str,
    ) -> Dict[str, Any]:
        """Export candle slice to Parquet file.

        Args:
            tokens: List of token mint addresses
            from_time: Start timestamp
            to_time: End timestamp
            interval: Candle interval (e.g., '5m', '1h')
            output_path: Path to output Parquet file

        Returns:
            Dictionary with slice metadata (fingerprint, row_count, etc.)
        """
        ...


class FeatureComputePort(Protocol):
    """Port for computing features from candles."""

    def compute_features(
        self,
        candles: List[Candle],
        feature_pipeline: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Compute features from candles using feature pipeline.

        Args:
            candles: List of candles
            feature_pipeline: Ordered list of feature plugin configurations

        Returns:
            List of feature-enhanced candles
        """
        ...


class SimulationPort(Protocol):
    """Port for executing simulations."""

    def run_simulation(
        self,
        run_spec: RunSpec,
        alerts: List[Alert],
        candles: List[Candle],
    ) -> Dict[str, Any]:
        """Run simulation with given RunSpec.

        Args:
            run_spec: Complete backtest specification
            alerts: List of alerts to simulate
            candles: List of candles for simulation

        Returns:
            Simulation results dictionary
        """
        ...


class OptimizationPort(Protocol):
    """Port for optimization workflows."""

    def run_optimization(
        self,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Run optimization workflow.

        Args:
            config: Optimization configuration

        Returns:
            Optimization results dictionary
        """
        ...


class LeaderboardPort(Protocol):
    """Port for ranking simulation runs."""

    def get_leaderboard(
        self,
        metric: str = "total_return",
        limit: int = 100,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Get leaderboard of simulation runs.

        Args:
            metric: Metric to rank by
            limit: Maximum number of results
            filters: Optional filters (caller, date range, etc.)

        Returns:
            List of ranked runs
        """
        ...


class CatalogPort(Protocol):
    """Port for data catalog operations."""

    def put_slice(
        self,
        manifest: Dict[str, Any],
        base_path: str,
    ) -> str:
        """Store slice manifest and files.

        Args:
            manifest: Slice manifest dictionary
            base_path: Base path for catalog

        Returns:
            Slice manifest ID
        """
        ...

    def get_slice(
        self,
        manifest_id: str,
        base_path: str,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve slice by ID.

        Args:
            manifest_id: Slice manifest ID
            base_path: Base path for catalog

        Returns:
            Slice manifest dictionary or None if not found
        """
        ...

    def put_run(
        self,
        run_id: str,
        run_data: Dict[str, Any],
        base_path: str,
    ) -> None:
        """Store run artifacts.

        Args:
            run_id: Run identifier
            run_data: Run data dictionary
            base_path: Base path for catalog
        """
        ...

    def list_runs(
        self,
        base_path: str,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """List runs with optional filters.

        Args:
            base_path: Base path for catalog
            filters: Optional filters (strategy_id, date range, etc.)

        Returns:
            List of run metadata dictionaries
        """
        ...


class CandlesSourcePort(Protocol):
    """Port for retrieving candle data."""

    def get_candles(
        self,
        mint: str,
        from_time: datetime,
        to_time: datetime,
        interval: str,
    ) -> List[Candle]:
        """Get candles for a token in time range.

        Args:
            mint: Token mint address
            from_time: Start timestamp
            to_time: End timestamp
            interval: Candle interval

        Returns:
            List of candles
        """
        ...

    def get_candle_range(
        self,
        mints: List[str],
        from_time: datetime,
        to_time: datetime,
        interval: str,
    ) -> Dict[str, List[Candle]]:
        """Get candles for multiple tokens.

        Args:
            mints: List of token mint addresses
            from_time: Start timestamp
            to_time: End timestamp
            interval: Candle interval

        Returns:
            Dictionary mapping mint to list of candles
        """
        ...

    def check_data_coverage(
        self,
        mints: List[str],
        from_time: datetime,
        to_time: datetime,
        interval: str,
    ) -> CoverageReport:
        """Check data coverage for tokens.

        Args:
            mints: List of token mint addresses
            from_time: Start timestamp
            to_time: End timestamp
            interval: Candle interval

        Returns:
            Coverage report
        """
        ...


class CallsSourcePort(Protocol):
    """Port for retrieving call/alert data."""

    def get_alerts(
        self,
        filters: Dict[str, Any],
    ) -> List[Alert]:
        """Get alerts matching filters.

        Args:
            filters: Filter dictionary (caller, mint, date range, etc.)

        Returns:
            List of alerts
        """
        ...

    def query_alerts(
        self,
        query: str,
    ) -> List[Alert]:
        """Query alerts with custom SQL query.

        Args:
            query: SQL query string

        Returns:
            List of alerts
        """
        ...


class ResultsSinkPort(Protocol):
    """Port for storing simulation results."""

    def store_results(
        self,
        run_id: str,
        results: Dict[str, Any],
    ) -> None:
        """Store simulation results.

        Args:
            run_id: Run identifier
            results: Results dictionary
        """
        ...

    def get_results(
        self,
        run_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve simulation results.

        Args:
            run_id: Run identifier

        Returns:
            Results dictionary or None if not found
        """
        ...


class RunsRepositoryPort(Protocol):
    """Port for run metadata repository operations."""

    def save_run(self, run_id: UUID, run_spec: RunSpec, status: str) -> None:
        """Save run metadata.

        Args:
            run_id: Run ID
            run_spec: Run specification
            status: Run status
        """
        ...

    def get_run(self, run_id: UUID) -> Optional[RunSpec]:
        """Get run by ID.

        Args:
            run_id: Run ID

        Returns:
            RunSpec or None if not found
        """
        ...

    def list_runs(self, filters: Dict[str, Any]) -> List[RunSpec]:
        """List runs with filters.

        Args:
            filters: Filter dictionary (status, limit, offset)

        Returns:
            List of RunSpec instances
        """
        ...


class ResultsRepositoryPort(Protocol):
    """Port for results repository operations."""

    def save_results(self, run_id: UUID, results: Dict[str, Any]) -> None:
        """Save results.

        Args:
            run_id: Run ID
            results: Results dictionary
        """
        ...

    def get_results(self, run_id: UUID) -> Optional[Dict[str, Any]]:
        """Get results for a run.

        Args:
            run_id: Run ID

        Returns:
            Results dictionary or None if not found
        """
        ...


class StressLanePort(Protocol):
    """Port for stress lane validation."""

    def run_stress_lane(
        self,
        champion_params: Dict[str, Any],
        lane: StressLane,
        alerts: List[Alert],
        candles: List[Candle],
    ) -> StressLaneResult:
        """Run backtest with stress lane parameters.

        Args:
            champion_params: Champion parameters
            lane: Stress lane configuration
            alerts: List of alerts
            candles: List of candles

        Returns:
            Stress lane result
        """
        ...

