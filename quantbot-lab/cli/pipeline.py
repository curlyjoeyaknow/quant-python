"""Full pipeline execution for backtesting.

This module implements the complete end-to-end pipeline that:
1. Materializes inputs from adapters
2. Computes features
3. Generates signals
4. Runs simulation
5. Derives trades
6. Computes metrics
7. Generates summary
8. Saves all artifacts
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from contracts.run_folder import create_runspec_json
from contracts.schemas import PluginConfig, RunSpec
from features.executor import FeaturePipelineExecutor
from materializer.artifacts import ArtifactManifest
from metrics.base import MetricPluginRegistry
from metrics.trades import TradeDeriver
from signals.executor import SignalPipelineExecutor
from simulator.events import EventLedger
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.fills.base import FillModelPluginRegistry
from simulator.parallel import ParallelExecutor
from simulator.replay import CandleReplaySimulator

logger = logging.getLogger(__name__)


class PipelineExecutor:
    """Executes the complete backtesting pipeline."""

    def __init__(
        self,
        runspec: RunSpec,
        output_dir: Path,
        console: Optional[Console] = None,
        enable_parallel: bool = True,
        max_workers: Optional[int] = None,
    ):
        """Initialize PipelineExecutor.

        Args:
            runspec: Complete run specification
            output_dir: Output directory for run folder
            console: Optional Rich console for output
            enable_parallel: Enable parallel execution for independent operations
            max_workers: Maximum number of parallel workers (default: CPU count + 4)
        """
        self.runspec = runspec
        self.output_dir = Path(output_dir)
        self.console = console or Console()
        self.enable_parallel = enable_parallel
        
        # Initialize parallel executor if enabled
        self.parallel_executor = ParallelExecutor(max_workers=max_workers) if enable_parallel else None
        
        # Create run folder
        self.run_folder = self.output_dir / f"run_{runspec.run_meta.run_id.hex[:8]}"
        self.run_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize artifact manifest
        self.manifest = ArtifactManifest(
            run_id=str(runspec.run_meta.run_id),
            engine_version=runspec.run_meta.engine_version,
            output_dir=self.run_folder,
        )
        
        logger.info(
            f"Initialized PipelineExecutor: "
            f"run_id={runspec.run_meta.run_id}, "
            f"output={self.run_folder}, "
            f"parallel={enable_parallel}"
        )

    def execute(self) -> dict[str, Any]:
        """Execute the complete pipeline.

        Returns:
            Dictionary with execution results and paths

        Raises:
            Exception: If any pipeline step fails
        """
        self.console.print("\n[bold blue]Executing Backtesting Pipeline[/bold blue]\n")
        
        results = {}
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=self.console,
        ) as progress:
            
            # Step 1: Materialize inputs
            task1 = progress.add_task("[cyan]Step 1/8: Materializing inputs...", total=1)
            try:
                candles_df, alerts_df = self._materialize_inputs()
                results["candles_count"] = len(candles_df)
                results["alerts_count"] = len(alerts_df)
                progress.update(task1, advance=1)
                self.console.print(
                    "[green]✓[/green] Materialized "
                    f"{len(candles_df)} candles, {len(alerts_df)} alerts"
                )
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to materialize inputs: {e}")
                raise
            
            # Step 2: Compute features
            task2 = progress.add_task("[cyan]Step 2/8: Computing features...", total=1)
            try:
                features_df = self._compute_features(candles_df)
                results["feature_count"] = len(features_df.columns) - len(candles_df.columns)
                progress.update(task2, advance=1)
                self.console.print(f"[green]✓[/green] Computed {results['feature_count']} features")
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to compute features: {e}")
                raise
            
            # Step 3: Generate signals
            task3 = progress.add_task("[cyan]Step 3/8: Generating signals...", total=1)
            try:
                signals = self._generate_signals(candles_df, features_df)
                results["signal_count"] = len(signals)
                progress.update(task3, advance=1)
                self.console.print(f"[green]✓[/green] Generated {len(signals)} signals")
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to generate signals: {e}")
                raise
            
            # Step 4: Run simulation
            task4 = progress.add_task("[cyan]Step 4/8: Running simulation...", total=1)
            try:
                ledger = self._run_simulation(candles_df, features_df, signals)
                results["event_count"] = len(ledger.events)
                progress.update(task4, advance=1)
                self.console.print(f"[green]✓[/green] Simulation complete: {len(ledger.events)} events")
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to run simulation: {e}")
                raise
            
            # Step 5: Derive trades
            task5 = progress.add_task("[cyan]Step 5/8: Deriving trades...", total=1)
            try:
                trades_df = self._derive_trades(ledger)
                results["trade_count"] = len(trades_df)
                progress.update(task5, advance=1)
                self.console.print(f"[green]✓[/green] Derived {len(trades_df)} trades")
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to derive trades: {e}")
                raise
            
            # Step 6: Compute metrics
            task6 = progress.add_task("[cyan]Step 6/8: Computing metrics...", total=1)
            try:
                metrics = self._compute_metrics(trades_df, ledger.to_dataframe())
                results["metrics"] = metrics
                progress.update(task6, advance=1)
                self.console.print(f"[green]✓[/green] Computed {len(metrics)} metrics")
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to compute metrics: {e}")
                raise
            
            # Step 7: Generate summary
            task7 = progress.add_task("[cyan]Step 7/8: Generating summary...", total=1)
            try:
                summary_path = self._generate_summary(trades_df, ledger.to_dataframe(), metrics)
                results["summary_path"] = str(summary_path)
                progress.update(task7, advance=1)
                self.console.print("[green]✓[/green] Generated summary report")
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to generate summary: {e}")
                raise
            
            # Step 8: Save artifacts
            task8 = progress.add_task("[cyan]Step 8/8: Saving artifacts...", total=1)
            try:
                self._save_artifacts()
                progress.update(task8, advance=1)
                self.console.print("[green]✓[/green] Saved all artifacts")
            except Exception as e:
                self.console.print(f"[red]✗[/red] Failed to save artifacts: {e}")
                raise
        
        results["run_folder"] = str(self.run_folder)
        
        self.console.print("\n[bold green]✓ Pipeline completed successfully![/bold green]")
        self.console.print(f"[cyan]Run folder:[/cyan] {self.run_folder}")
        
        return results

    def _materialize_inputs(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Materialize inputs from adapters or generate mock data.

        This method attempts to use real adapters (ClickHouse for OHLCV, DuckDB for alerts)
        if connection settings are available. Otherwise, it falls back to mock data generation.

        Mock Mode (default):
        - Generates synthetic OHLCV candles with a linear price trend
        - Creates empty alerts DataFrame
        - Suitable for testing and development

        Production Mode (when adapters are configured):
        - Reads OHLCV data from ClickHouse
        - Reads alerts data from DuckDB
        - Requires environment variables or config for connection strings

        Returns:
            Tuple of (candles_df, alerts_df)

        Note:
            To enable production mode, set environment variables:
            - CLICKHOUSE_HOST (or QUANTBOT_CLICKHOUSE_HOST)
            - CLICKHOUSE_HTTP_PORT (or CLICKHOUSE_PORT, or QUANTBOT_CLICKHOUSE_PORT)
            - CLICKHOUSE_USERNAME (or QUANTBOT_CLICKHOUSE_USERNAME) - optional
            - CLICKHOUSE_PASSWORD (or QUANTBOT_CLICKHOUSE_PASSWORD) - optional
            - DUCKDB_PATH (or QUANTBOT_DUCKDB_PATH) - optional
        """
        import os
        
        logger.info("Materializing inputs...")
        
        # Check for production adapter configuration
        # Support both QUANTBOT_ prefixed and non-prefixed environment variables
        use_real_adapters = (
            os.environ.get("QUANTBOT_CLICKHOUSE_HOST") is not None
            or os.environ.get("CLICKHOUSE_HOST") is not None
        )
        
        if use_real_adapters:
            # Production mode: use real adapters
            candles_df, alerts_df = self._materialize_from_adapters()
        else:
            # Mock mode: generate synthetic data
            logger.info("Using mock data (set CLICKHOUSE_HOST or QUANTBOT_CLICKHOUSE_HOST to use real adapters)")
            candles_df, alerts_df = self._generate_mock_data()
        
        # Save candles
        candles_path = self.run_folder / "inputs" / "candles.parquet"
        candles_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Reset index if timestamp is the index (for Parquet compatibility)
        candles_to_save = candles_df.reset_index() if candles_df.index.name == "timestamp" else candles_df.copy()
        candles_to_save.to_parquet(candles_path)

        # Add to manifest
        self.manifest.add_input_artifact(
            name="candles",
            file_path=candles_path,
            schema_version="1.0.0",
            row_count=len(candles_df),
        )

        # Save alerts if we have any
        if not alerts_df.empty:
            alerts_path = self.run_folder / "inputs" / "alerts.parquet"
            alerts_path.parent.mkdir(parents=True, exist_ok=True)
            alerts_df.to_parquet(alerts_path)
            
            # Add to manifest
            self.manifest.add_input_artifact(
                name="alerts",
                file_path=alerts_path,
                schema_version="1.0.0",
                row_count=len(alerts_df),
            )

        logger.info(f"Materialized {len(candles_df)} candles, {len(alerts_df)} alerts")

        return candles_df, alerts_df

    def _generate_mock_data(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Generate mock OHLCV data for testing.

        Returns:
            Tuple of (candles_df, alerts_df)
        """
        freq = self._normalize_interval(self.runspec.data.candle_interval)
        timestamps = pd.date_range(
            start=self.runspec.time_range.start_ts,
            end=self.runspec.time_range.end_ts,
            freq=freq,
        )
        
        candles_df = pd.DataFrame({
            "timestamp": timestamps,
            "open": 100.0 + pd.Series(range(len(timestamps))) * 0.1,
            "high": 101.0 + pd.Series(range(len(timestamps))) * 0.1,
            "low": 99.0 + pd.Series(range(len(timestamps))) * 0.1,
            "close": 100.5 + pd.Series(range(len(timestamps))) * 0.1,
            "volume": 1000.0,
        })
        candles_df.set_index("timestamp", inplace=True)
        
        alerts_df = pd.DataFrame(columns=["timestamp", "mint", "caller", "alert_type"])
        
        return candles_df, alerts_df

    def _materialize_from_adapters(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Materialize data from real adapters (ClickHouse, DuckDB).

        Uses the unified DataAccessHelper which handles schema discovery
        and provides a single point of access for all data operations.

        Returns:
            Tuple of (candles_df, alerts_df)

        Raises:
            Exception: If adapter connection fails
        """
        from dal import CandlesRepository, AlertsRepository
        
        logger.info("Connecting to Data Access Layer (DAL)...")
        
        candles_repo = CandlesRepository()
        alerts_repo = AlertsRepository()
        
        try:
            # Connect repositories (discovers schemas automatically)
            candles_repo.connect()
            alerts_repo.connect()
            
            # Get tokens from universe
            tokens = self.runspec.universe.mints if self.runspec.universe.mints else []
            
            if not tokens:
                logger.warning("No tokens specified in universe.mints - returning empty candles")
                candles_df = pd.DataFrame(columns=["timestamp", "mint", "open", "high", "low", "close", "volume", "interval"])
            else:
                # Fetch candles using repository (handles schema discovery automatically)
                logger.info(f"Fetching candles for {len(tokens)} tokens...")
                candles_df = candles_repo.get_candles(
                    tokens=tokens,
                    from_time=self.runspec.time_range.start_ts,
                    to_time=self.runspec.time_range.end_ts,
                    interval=self.runspec.data.candle_interval,
                )
            
            # Set timestamp as index for consistency with mock data
            if not candles_df.empty and "timestamp" in candles_df.columns:
                candles_df.set_index("timestamp", inplace=True)
            elif candles_df.empty:
                # Create empty DataFrame with timestamp index
                candles_df = pd.DataFrame(index=pd.DatetimeIndex([], name="timestamp"))
            
            logger.info(f"Fetched {len(candles_df)} candles from ClickHouse")
            
            # Fetch alerts using repository (handles schema discovery automatically)
            alerts_df = alerts_repo.get_alerts(
                from_time=self.runspec.time_range.start_ts,
                to_time=self.runspec.time_range.end_ts,
                caller_names=self.runspec.universe.callers,
                mints=self.runspec.universe.mints,
            )
            
            if not alerts_df.empty:
                logger.info(f"Fetched {len(alerts_df)} alerts from DuckDB")
            else:
                logger.info("No alerts found or DuckDB not configured")
            
            return candles_df, alerts_df
            
        except Exception as e:
            logger.error(f"Failed to materialize from DAL: {e}", exc_info=True)
            raise
        finally:
            # Clean up connections via repositories
            try:
                candles_repo.close()
            except Exception as e:
                logger.warning(f"Error closing candles repository: {e}")
            try:
                alerts_repo.close()
            except Exception as e:
                logger.warning(f"Error closing alerts repository: {e}")

    def _compute_features(self, candles_df: pd.DataFrame) -> pd.DataFrame:
        """Compute features using feature pipeline.

        Args:
            candles_df: Input candles

        Returns:
            DataFrame with candles + features
        """
        logger.info("Computing features...")
        
        # Initialize feature executor
        executor = FeaturePipelineExecutor()
        
        # Load plugins from runspec
        if self.runspec.feature_pipeline:
            executor.load_plugins(self.runspec.feature_pipeline)
        else:
            # Use default plugins
            executor.load_plugins([
                PluginConfig(plugin="SMA", params={"window": 20}),
                PluginConfig(plugin="EMA", params={"window": 20}),
                PluginConfig(plugin="RSI", params={"window": 14}),
            ])
        
        # Execute pipeline
        features_df = executor.execute(candles_df)
        
        # Save features
        features_path = self.run_folder / "derived" / "features.parquet"
        features_path.parent.mkdir(parents=True, exist_ok=True)
        features_df.to_parquet(features_path)
        
        # Add to manifest
        self.manifest.add_output_artifact(
            name="features",
            file_path=features_path,
            schema_version="1.0.0",
            row_count=len(features_df),
        )
        
        logger.info(f"Computed {len(features_df.columns) - len(candles_df.columns)} features")
        
        return features_df

    def _generate_signals(self, candles_df: pd.DataFrame, features_df: pd.DataFrame) -> list[Any]:
        """Generate signals using signal pipeline.

        Args:
            candles_df: Input candles
            features_df: Features DataFrame

        Returns:
            List of signals
        """
        logger.info("Generating signals...")
        
        # Initialize signal executor
        executor = SignalPipelineExecutor()
        
        # Load plugins from runspec
        if self.runspec.signal_pipeline:
            executor.load_plugins(self.runspec.signal_pipeline)
        else:
            # Use default plugins (only CrossAboveVWAP to avoid NaN issues)
            executor.load_plugins([
                PluginConfig(plugin="CrossAboveVWAP", params={}),
            ])
        
        # Execute pipeline
        signals = executor.execute(candles_df, features_df)

        # Save signals
        signals_path = self.run_folder / "derived" / "signals.parquet"
        signals_meta = executor.write_signals(signals, signals_path, schema_version="1.0.0")

        # Add to manifest
        self.manifest.add_output_artifact(
            name="signals",
            file_path=signals_path,
            schema_version="1.0.0",
            row_count=signals_meta["row_count"],
        )
        
        logger.info(f"Generated {len(signals)} signals")
        
        return signals

    def _run_simulation(
        self,
        candles_df: pd.DataFrame,
        features_df: pd.DataFrame,
        signals: list[Any],
    ) -> EventLedger:
        """Run simulation using candle replay.

        Args:
            candles_df: Input candles
            features_df: Features DataFrame
            signals: List of signals

        Returns:
            EventLedger with all events
        """
        logger.info("Running simulation...")
        
        # Initialize signal executor with signals
        from signals.base import SignalPlugin
        
        # Create a mock signal plugin that returns pre-generated signals
        class PrecomputedSignalPlugin(SignalPlugin):
            def __init__(self, signals):
                super().__init__("PrecomputedSignals", "1.0.0", {})
                self.signals = signals
            
            def generate(self, candles_df, features_df=None):
                return self.signals
        
        signal_executor = SignalPipelineExecutor(plugins=[PrecomputedSignalPlugin(signals)])
        
        # Create execution policy plugins
        from simulator.execution.base import ExecutionPolicyPluginRegistry
        
        if self.runspec.execution_policy:
            policy_configs = self.runspec.execution_policy
        else:
            # Use default policies
            policy_configs = [
                PluginConfig(plugin="PositionSizing", params={"risk_per_trade": 0.02}),
                PluginConfig(plugin="TrailingStop", params={"distance": 0.02, "distance_type": "percentage"}),
            ]
        
        # Create plugin instances
        policy_plugins = []
        for config in policy_configs:
            plugin = ExecutionPolicyPluginRegistry.create(
                name=config.plugin,
                version="1.0.0",
                priority=getattr(config, "priority", 100),
                params=config.params,
            )
            policy_plugins.append(plugin)
        
        # Initialize execution executor
        execution_executor = ExecutionPolicyExecutor(plugins=policy_plugins)
        
        # Initialize fill model
        fill_config = self.runspec.fill_model
        fill_model = FillModelPluginRegistry.create(
            name=fill_config.plugin,
            version="1.0.0",
            params=fill_config.params,
        )
        
        # Initialize simulator
        simulator = CandleReplaySimulator(
            candles_df=candles_df,
            features_df=features_df,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
            seed=self.runspec.run_meta.seed,
        )
        
        # Run simulation
        simulator.run()
        
        # Save events
        events_path = self.run_folder / "events" / "events.parquet"
        events_path.parent.mkdir(parents=True, exist_ok=True)
        _ = simulator.ledger.save(events_path)
        
        # Add to manifest
        self.manifest.add_output_artifact(
            name="events",
            file_path=events_path,
            schema_version="1.0.0",
            row_count=len(simulator.ledger.events),
        )
        
        logger.info(f"Simulation complete: {len(simulator.ledger.events)} events")
        
        return simulator.ledger

    def _derive_trades(self, ledger: EventLedger) -> pd.DataFrame:
        """Derive trades from event ledger.

        Args:
            ledger: Event ledger

        Returns:
            DataFrame with trades
        """
        logger.info("Deriving trades...")
        
        # Derive trades
        deriver = TradeDeriver()
        trades_df = deriver.from_ledger(ledger)
        
        # Save trades
        trades_path = self.run_folder / "metrics" / "trades.parquet"
        trades_path.parent.mkdir(parents=True, exist_ok=True)
        _ = deriver.save_trades(trades_df, trades_path)
        
        # Add to manifest
        self.manifest.add_output_artifact(
            name="trades",
            file_path=trades_path,
            schema_version="1.0.0",
            row_count=len(trades_df),
        )
        
        logger.info(f"Derived {len(trades_df)} trades")
        
        return trades_df

    def _compute_metrics(self, trades_df: pd.DataFrame, events_df: pd.DataFrame) -> dict[str, Any]:
        """Compute metrics using metric plugins.

        Args:
            trades_df: Trades DataFrame
            events_df: Events DataFrame

        Returns:
            Dictionary of metrics
        """
        logger.info("Computing metrics...")
        
        # Define metric plugins to use
        metric_configs = [
            PluginConfig(plugin="BasicStats", params={}),
            PluginConfig(plugin="SharpeRatio", params={"risk_free_rate": 0.0}),
            PluginConfig(plugin="SortinoRatio", params={"target_return": 0.0}),
            PluginConfig(plugin="MaxDrawdown", params={}),
            PluginConfig(plugin="CalmarRatio", params={}),
        ]
        
        # Use parallel execution if enabled (metric plugins are independent)
        if self.enable_parallel and self.parallel_executor and len(metric_configs) > 1:
            logger.info(f"Computing {len(metric_configs)} metrics in parallel...")
            
            def metric_factory(name: str, params: dict[str, Any]) -> Any:
                """Factory function for creating metric plugins."""
                return MetricPluginRegistry.create(
                    name=name,
                    version="1.0.0",
                    params=params,
                )
            
            all_metrics = self.parallel_executor.run_parallel_metrics(
                trades_df=trades_df,
                events_df=events_df,
                metric_configs=[{"plugin": c.plugin, "params": c.params} for c in metric_configs],
                metric_factory=metric_factory,
                initial_capital=10000.0,
            )
        else:
            # Sequential computation
            all_metrics = {}
            for config in metric_configs:
                plugin = MetricPluginRegistry.create(
                    name=config.plugin,
                    version="1.0.0",
                    params=config.params,
                )
                metrics = plugin.compute(trades_df, events_df, initial_capital=10000.0)
                all_metrics.update(metrics)
        
        logger.info(f"Computed {len(all_metrics)} metrics")
        
        return all_metrics

    def _generate_summary(
        self,
        trades_df: pd.DataFrame,
        events_df: pd.DataFrame,
        metrics: dict[str, Any],
    ) -> Path:
        """Generate summary report.

        Args:
            trades_df: Trades DataFrame
            events_df: Events DataFrame
            metrics: Computed metrics

        Returns:
            Path to summary.json
        """
        logger.info("Generating summary...")
        
        # Create summary
        summary = {
            "run_metadata": {
                "run_id": str(self.runspec.run_meta.run_id),
                "engine_version": self.runspec.run_meta.engine_version,
                "seed": self.runspec.run_meta.seed,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            "capital": {
                "initial": 10000.0,
                "final": 10000.0 + trades_df["pnl"].sum() if not trades_df.empty else 10000.0,
                "total_pnl": trades_df["pnl"].sum() if not trades_df.empty else 0.0,
            },
            "metrics": metrics,
        }
        
        # Save summary
        summary_path = self.run_folder / "summary.json"
        import json
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2, default=str)
        
        # Add to manifest
        self.manifest.add_output_artifact(
            name="summary",
            file_path=summary_path,
            schema_version="1.0.0",
            row_count=0,
            artifact_type="json",
            additional_metadata={"metric_count": len(metrics)},
        )

        logger.info(f"Generated summary: {summary_path}")
        
        return summary_path

    def _save_artifacts(self) -> None:
        """Save artifacts manifest and runspec."""
        logger.info("Saving artifacts...")
        
        # Save artifacts.json (with manifest fingerprint)
        self.manifest.write(self.run_folder / "artifacts.json")
        
        # Save runspec.json
        runspec_path = self.run_folder / "runspec.json"
        create_runspec_json(self.runspec, runspec_path)
        
        logger.info(f"Saved artifacts to {self.run_folder}")

    @staticmethod
    def _normalize_interval(interval: str) -> str:
        """Normalize interval strings for pandas date_range."""
        interval = interval.strip()
        if interval.endswith("m") and not interval.endswith("min"):
            return f"{interval[:-1]}min"
        return interval

