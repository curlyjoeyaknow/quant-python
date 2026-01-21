"""Policy Layer backtesting orchestrator.

This module provides the orchestrator for running policy-based backtests,
which apply trading policies (execution policies) to historical data via
candle replay. This is the "Policy Layer" of the three-layer backtesting architecture.

The Policy Layer:
- Takes alerts and candles
- Applies execution policies (stop-loss, trailing stops, etc.) via candle replay
- Generates events.parquet with trade events
- Returns policy execution results

This layer answers: "What would have happened if we applied these policies?"
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from contracts.schemas import Alert
from materializer.fingerprints import calculate_parquet_fingerprint
from signals.executor import SignalPipelineExecutor
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.execution.base import ExecutionPolicyPlugin
from simulator.fills.base import FillModelPlugin
from simulator.replay import CandleReplaySimulator
from simulator.state import PositionState, PositionStateType

logger = logging.getLogger(__name__)


class PolicyBacktest:
    """Orchestrator for policy-based backtesting (Policy Layer).
    
    This class coordinates the execution of trading policies on historical data.
    It applies execution policies (stop-loss, trailing stops, ladder exits, etc.)
    via candle replay to generate trade events.
    
    The Policy Layer:
    - Takes alerts and candles
    - For each alert, creates a simulator instance
    - Applies execution policies during candle replay
    - Generates events.parquet with all trade events
    - Returns policy execution results
    
    This answers: "What would have happened if we applied these policies?"
    """

    def __init__(
        self,
        execution_policies: List[ExecutionPolicyPlugin],
        fill_model: FillModelPlugin,
        initial_capital: float = 10000.0,
        seed: Optional[int] = None,
        apply_costs: bool = True,
    ):
        """Initialize PolicyBacktest.
        
        Args:
            execution_policies: List of execution policy plugins (sorted by priority)
            fill_model: Fill model plugin for order execution
            initial_capital: Initial capital for each position
            seed: Random seed for determinism
            apply_costs: Whether to apply trading costs (fees, slippage)
        """
        self.execution_policies = sorted(execution_policies)  # Sort by priority
        self.fill_model = fill_model
        self.initial_capital = initial_capital
        self.seed = seed
        self.apply_costs = apply_costs
        
        logger.info(
            f"Initialized PolicyBacktest: "
            f"{len(self.execution_policies)} policies, "
            f"capital={initial_capital}, "
            f"seed={seed}, "
            f"apply_costs={apply_costs}"
        )

    def run(
        self,
        alerts: List[Alert],
        candles_df: pd.DataFrame,
        features_df: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """Run policy backtest for all alerts.
        
        Args:
            alerts: List of Alert objects to backtest
            candles_df: DataFrame with OHLCV candles (must have 'timestamp', 'mint', 'open', 'high', 'low', 'close', 'volume')
            features_df: Optional DataFrame with precomputed features (if None, creates empty features)
        
        Returns:
            Dictionary with:
            - events_df: DataFrame with all trade events
            - num_events: Number of events generated
            - num_alerts_processed: Number of alerts processed
            - alerts_with_events: Number of alerts that generated events
        """
        logger.info(f"Running policy backtest for {len(alerts)} alerts")
        
        # Create empty features DataFrame if not provided
        if features_df is None:
            features_df = pd.DataFrame(index=candles_df.index)
        
        # Group candles by mint for efficient lookup
        candles_by_mint = {
            mint: group_df.sort_index()
            for mint, group_df in candles_df.groupby("mint")
        }
        
        # Create signal executor (empty - no signals in policy-only mode)
        signal_executor = SignalPipelineExecutor(plugins=[])
        
        # Create execution policy executor
        execution_executor = ExecutionPolicyExecutor(plugins=self.execution_policies)
        
        all_events = []
        alerts_processed = 0
        alerts_with_events = 0
        
        # Process each alert
        for alert in alerts:
            try:
                alert_events = self._process_alert(
                    alert=alert,
                    candles_by_mint=candles_by_mint,
                    candles_df=candles_df,
                    features_df=features_df,
                    signal_executor=signal_executor,
                    execution_executor=execution_executor,
                )
                
                if alert_events:
                    all_events.extend(alert_events)
                    alerts_with_events += 1
                
                alerts_processed += 1
                
            except Exception as e:
                logger.error(f"Error processing alert {alert.id}: {e}", exc_info=True)
                continue
        
        # Convert events to DataFrame
        if all_events:
            events_df = pd.DataFrame(all_events)
        else:
            # Create empty DataFrame with expected columns
            events_df = pd.DataFrame(columns=[
                "event_type", "timestamp", "price", "quantity", "side",
                "alert_id", "mint", "caller_name"
            ])
        
        logger.info(
            f"Policy backtest complete: "
            f"{alerts_processed} alerts processed, "
            f"{alerts_with_events} generated events, "
            f"{len(events_df)} total events"
        )
        
        return {
            "events_df": events_df,
            "num_events": len(events_df),
            "num_alerts_processed": alerts_processed,
            "alerts_with_events": alerts_with_events,
        }

    def _process_alert(
        self,
        alert: Alert,
        candles_by_mint: Dict[str, pd.DataFrame],
        candles_df: pd.DataFrame,
        features_df: pd.DataFrame,
        signal_executor: SignalPipelineExecutor,
        execution_executor: ExecutionPolicyExecutor,
    ) -> List[Dict[str, Any]]:
        """Process a single alert through policy backtest.
        
        Args:
            alert: Alert object
            candles_by_mint: Dictionary of candles grouped by mint
            candles_df: Full candles DataFrame
            features_df: Features DataFrame
            signal_executor: Signal pipeline executor
            execution_executor: Execution policy executor
        
        Returns:
            List of event dictionaries for this alert
        """
        # Get candles for this token
        token_candles = candles_by_mint.get(alert.mint)
        if token_candles is None or token_candles.empty:
            logger.warning(f"No candles found for mint {alert.mint}, alert {alert.id}")
            return []
        
        # Filter candles to those at or after alert time
        alert_time = pd.to_datetime(alert.alert_timestamp)
        future_candles = token_candles[token_candles.index >= alert_time].copy()
        
        if future_candles.empty:
            logger.warning(f"No future candles for alert {alert.id} at {alert_time}")
            return []
        
        # Get corresponding features
        future_features = features_df[features_df.index.isin(future_candles.index)].copy()
        if future_features.empty:
            # Create empty features DataFrame with same index
            future_features = pd.DataFrame(index=future_candles.index)
        
        # Create simulator for this alert
        simulator = CandleReplaySimulator(
            candles_df=future_candles,
            features_df=future_features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=self.fill_model,
            initial_capital=self.initial_capital,
            seed=self.seed,
            apply_costs=self.apply_costs,
        )
        
        # Enter position at alert time (simulate entry signal)
        entry_price = future_candles.iloc[0]["close"]
        entry_size = self._calculate_position_size(entry_price)
        
        # Manually enter position in simulator state
        simulator.state.enter_position(
            size=entry_size if alert.side == "buy" else -entry_size,
            entry_price=entry_price,
            entry_timestamp=alert_time,
        )
        
        # Run simulation
        results = simulator.run()
        
        # Get events from event ledger
        events_df = simulator.get_events_df()
        
        # Add alert context to events
        alert_events = []
        for idx, event_row in events_df.iterrows():
            event_dict = event_row.to_dict()
            event_dict["alert_id"] = alert.id
            event_dict["mint"] = alert.mint
            event_dict["caller_name"] = alert.caller_name
            alert_events.append(event_dict)
        
        return alert_events

    def _calculate_position_size(self, entry_price: float) -> float:
        """Calculate position size based on initial capital.
        
        Args:
            entry_price: Entry price
        
        Returns:
            Position size
        """
        # Use 25% of capital by default
        position_value = self.initial_capital * 0.25
        return position_value / entry_price if entry_price > 0 else 0.0

    def run_from_files(
        self,
        alerts_file: Path,
        candles_file: Path,
        features_file: Optional[Path] = None,
        output_file: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Run policy backtest from Parquet files.
        
        Args:
            alerts_file: Path to alerts.parquet
            candles_file: Path to ohlcv.parquet (or candles.parquet)
            features_file: Optional path to features.parquet
            output_file: Optional path to output events.parquet.
                If None, returns DataFrame without writing.
        
        Returns:
            Dictionary with execution results and file metadata
        """
        logger.info(f"Loading alerts from {alerts_file}")
        alerts_df = pd.read_parquet(alerts_file)
        
        logger.info(f"Loading candles from {candles_file}")
        candles_df = pd.read_parquet(candles_file)
        
        # Set timestamp as index if not already
        if "timestamp" in candles_df.columns and not isinstance(candles_df.index, pd.DatetimeIndex):
            candles_df = candles_df.set_index("timestamp")
        
        # Load features if provided
        features_df = None
        if features_file and features_file.exists():
            logger.info(f"Loading features from {features_file}")
            features_df = pd.read_parquet(features_file)
            if "timestamp" in features_df.columns and not isinstance(features_df.index, pd.DatetimeIndex):
                features_df = features_df.set_index("timestamp")
        
        # Convert alerts DataFrame to Alert objects
        alerts = []
        for idx, row in alerts_df.iterrows():
            alert = Alert(
                id=row["id"],
                caller_name=row["caller_name"],
                mint=row["mint"],
                alert_timestamp=pd.to_datetime(row["alert_timestamp"]),
                side=row["side"],
                raw_payload=row.get("raw_payload", {}),
            )
            alerts.append(alert)
        
        # Run policy backtest
        results = self.run(alerts, candles_df, features_df)
        
        result = {
            "events_df": results["events_df"],
            "num_events": results["num_events"],
            "num_alerts_processed": results["num_alerts_processed"],
            "alerts_with_events": results["alerts_with_events"],
        }
        
        # Write output if requested
        if output_file:
            events_df = results["events_df"]
            output_file = Path(output_file)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            if not events_df.empty:
                table = pa.Table.from_pandas(events_df)
                metadata = table.schema.metadata or {}
                metadata[b"schema_version"] = b"1.0"
                metadata[b"description"] = b"Policy Layer: Events from policy execution"
                metadata[b"layer"] = b"policy"
                table = table.replace_schema_metadata(metadata)
                pq.write_table(table, output_file, compression="snappy")
                fingerprint = calculate_parquet_fingerprint(output_file)
            else:
                # Create empty file
                events_df = pd.DataFrame(columns=[
                    "event_type", "timestamp", "price", "quantity", "side",
                    "alert_id", "mint", "caller_name"
                ])
                events_df.to_parquet(output_file)
                fingerprint = calculate_parquet_fingerprint(output_file)
            
            result.update({
                "file_path": str(output_file),
                "fingerprint": fingerprint,
            })
            logger.info(f"Policy Layer events written to {output_file}")
        
        return result


def run_policy_backtest(
    alerts_file: Path,
    candles_file: Path,
    execution_policies: List[ExecutionPolicyPlugin],
    fill_model: FillModelPlugin,
    output_file: Path,
    features_file: Optional[Path] = None,
    initial_capital: float = 10000.0,
    seed: Optional[int] = None,
    apply_costs: bool = True,
) -> Dict[str, Any]:
    """Convenience function to run policy backtest from files.
    
    Args:
        alerts_file: Path to alerts.parquet
        candles_file: Path to ohlcv.parquet
        execution_policies: List of execution policy plugins
        fill_model: Fill model plugin
        output_file: Path to output events.parquet
        features_file: Optional path to features.parquet
        initial_capital: Initial capital for each position
        seed: Random seed for determinism
        apply_costs: Whether to apply trading costs
    
    Returns:
        Dictionary with execution results and file metadata
    """
    backtest = PolicyBacktest(
        execution_policies=execution_policies,
        fill_model=fill_model,
        initial_capital=initial_capital,
        seed=seed,
        apply_costs=apply_costs,
    )
    return backtest.run_from_files(
        alerts_file=alerts_file,
        candles_file=candles_file,
        features_file=features_file,
        output_file=output_file,
    )

