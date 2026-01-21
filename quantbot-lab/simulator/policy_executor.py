"""Policy Layer executor for three-layer backtesting architecture.

The Policy Layer takes Truth Layer path metrics and applies trading policies
via candle replay to generate actual trade events. This separates the "what happened"
(Truth Layer) from "what we would have done" (Policy Layer).
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from contracts.schemas import Alert, RunSpec
from materializer.fingerprints import calculate_parquet_fingerprint
from simulator.execution.base import ExecutionPolicyPlugin, ExecutionPolicyPluginRegistry
from simulator.fills.base import FillModelPlugin, FillModelPluginRegistry
from simulator.replay import CandleReplaySimulator
from simulator.state import PositionState

logger = logging.getLogger(__name__)


class PolicyLayerExecutor:
    """Executes Policy Layer backtests.
    
    The Policy Layer applies trading policies to historical data by replaying
    candles and executing the policy logic. This generates events.parquet which
    can then be used to derive trades and calculate metrics.
    """

    def __init__(self):
        """Initialize PolicyLayerExecutor."""
        pass

    def execute_policy_backtest(
        self,
        alerts_df: pd.DataFrame,
        candles_df: pd.DataFrame,
        truth_df: pd.DataFrame,
        execution_policies: List[ExecutionPolicyPlugin],
        fill_model: FillModelPlugin,
        output_dir: Path,
    ) -> Dict[str, any]:
        """Execute policy-based backtest.

        Args:
            alerts_df: DataFrame with alerts
            candles_df: DataFrame with OHLCV candles
            truth_df: DataFrame with Truth Layer metrics (for reference)
            execution_policies: List of execution policy plugins (sorted by priority)
            fill_model: Fill model plugin
            output_dir: Output directory for results

        Returns:
            Dictionary with execution results and file paths
        """
        logger.info(f"Executing Policy Layer backtest for {len(alerts_df)} alerts")

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Use CandleReplaySimulator to execute policies
        simulator = CandleReplaySimulator()

        # Group candles by mint for efficient processing
        candles_by_mint = {
            mint: group_df.sort_values("timestamp")
            for mint, group_df in candles_df.groupby("mint")
        }

        all_events = []

        # Process each alert
        for idx, alert_row in alerts_df.iterrows():
            alert_id = alert_row["id"]
            mint = alert_row["mint"]
            alert_time = pd.to_datetime(alert_row["alert_timestamp"])
            side = alert_row["side"]

            # Get candles for this token
            token_candles = candles_by_mint.get(mint)
            if token_candles is None or token_candles.empty:
                logger.warning(f"No candles for mint {mint}, skipping alert {alert_id}")
                continue

            # Filter candles to those after alert time
            future_candles = token_candles[token_candles["timestamp"] >= alert_time].copy()
            if future_candles.empty:
                logger.warning(f"No future candles for alert {alert_id}")
                continue

            # Get entry price (close of first candle at or after alert)
            entry_price = future_candles.iloc[0]["close"]

            # Initialize position state for this alert
            initial_state = PositionState()
            
            # Simulate entry (simplified - would normally come from signal)
            from simulator.state import PositionStateType
            initial_state.state_type = PositionStateType.LONG if side == "buy" else PositionStateType.SHORT
            initial_state.position_size = 1.0  # Unit position
            initial_state.entry_price = entry_price
            initial_state.entry_time = alert_time

            # Run simulation for this alert's candles
            try:
                alert_events = simulator.simulate_candles(
                    candles=future_candles,
                    initial_state=initial_state,
                    execution_policies=execution_policies,
                    fill_model=fill_model,
                    signals=[],  # No signals in policy-only mode
                )

                # Add alert context to events
                for event in alert_events:
                    event_dict = event if isinstance(event, dict) else event.model_dump()
                    event_dict["alert_id"] = alert_id
                    event_dict["mint"] = mint
                    all_events.append(event_dict)

            except Exception as e:
                logger.error(f"Error simulating alert {alert_id}: {e}")
                continue

        # Convert events to DataFrame
        if all_events:
            events_df = pd.DataFrame(all_events)
        else:
            events_df = pd.DataFrame()

        # Write events to Parquet
        events_file = output_dir / "events.parquet"
        if not events_df.empty:
            table = pa.Table.from_pandas(events_df)
            metadata = table.schema.metadata or {}
            metadata[b"schema_version"] = b"1.0"
            metadata[b"description"] = b"Policy Layer: Events from policy execution"
            metadata[b"layer"] = b"policy"
            table = table.replace_schema_metadata(metadata)
            pq.write_table(table, events_file, compression="snappy")
            fingerprint = calculate_parquet_fingerprint(events_file)
        else:
            # Create empty file
            events_df = pd.DataFrame(columns=["event_type", "timestamp", "price", "quantity", "side", "alert_id", "mint"])
            events_df.to_parquet(events_file)
            fingerprint = calculate_parquet_fingerprint(events_file)

        logger.info(f"Policy Layer execution complete: {len(events_df)} events")

        return {
            "events_file": str(events_file),
            "events_fingerprint": fingerprint,
            "num_events": len(events_df),
            "num_alerts_processed": len(alerts_df),
        }


def execute_policy_from_files(
    alerts_file: Path,
    candles_file: Path,
    truth_file: Path,
    runspec: RunSpec,
    output_dir: Path,
) -> Dict[str, any]:
    """Execute Policy Layer from Parquet files.

    Args:
        alerts_file: Path to alerts.parquet
        candles_file: Path to ohlcv.parquet
        truth_file: Path to truth_layer.parquet
        runspec: RunSpec with execution policy configuration
        output_dir: Output directory for results

    Returns:
        Dictionary with execution results
    """
    logger.info("Executing Policy Layer from files")

    # Load data
    alerts_df = pd.read_parquet(alerts_file)
    candles_df = pd.read_parquet(candles_file)
    truth_df = pd.read_parquet(truth_file)

    # Load execution policies from RunSpec
    execution_policies = []
    for policy_config in runspec.execution_policy:
        plugin_class = ExecutionPolicyPluginRegistry.get(policy_config.plugin)
        if plugin_class is None:
            raise ValueError(f"Unknown execution policy plugin: {policy_config.plugin}")
        
        plugin = plugin_class(
            priority=policy_config.priority,
            params=policy_config.params,
        )
        execution_policies.append(plugin)

    # Sort by priority
    execution_policies.sort(key=lambda p: p.priority)

    # Load fill model
    fill_model_class = FillModelPluginRegistry.get(runspec.fill_model.plugin)
    if fill_model_class is None:
        raise ValueError(f"Unknown fill model plugin: {runspec.fill_model.plugin}")
    
    fill_model = fill_model_class(params=runspec.fill_model.params)

    # Execute policy backtest
    executor = PolicyLayerExecutor()
    return executor.execute_policy_backtest(
        alerts_df=alerts_df,
        candles_df=candles_df,
        truth_df=truth_df,
        execution_policies=execution_policies,
        fill_model=fill_model,
        output_dir=output_dir,
    )

