"""Path-only backtesting orchestrator for Truth Layer.

This module provides the orchestrator for running path-only backtests,
which compute raw path metrics without applying any trading policies.
This is the "Truth Layer" of the three-layer backtesting architecture.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from contracts.schemas import Alert
from simulator.path_metrics import TruthLayerMetrics

logger = logging.getLogger(__name__)


class PathOnlyBacktest:
    """Orchestrator for path-only backtesting (Truth Layer).
    
    This class coordinates the computation of raw path metrics for alerts
    without applying any trading policies. It provides the "ground truth"
    of what happened in the market after each alert.
    
    The Truth Layer computes:
    - Multiple hits (2x, 3x, 4x, 5x, 10x)
    - ATH/ATL (All-Time High/Low) tracking
    - Time-to-multiples
    - Drawdown paths
    - Path transitions (2x → 3x, etc.)
    
    These metrics represent what actually happened, independent of any
    trading strategy or policy.
    """

    def __init__(
        self,
        lookforward_window: Optional[pd.Timedelta] = None,
    ):
        """Initialize PathOnlyBacktest.
        
        Args:
            lookforward_window: Optional time window to analyze after each alert.
                If None, analyzes all future candles available.
        """
        self.lookforward_window = lookforward_window
        self.metrics_computer = TruthLayerMetrics()
        
        logger.info(
            f"Initialized PathOnlyBacktest: "
            f"lookforward_window={lookforward_window}"
        )

    def run(
        self,
        alerts: List[Alert],
        candles_df: pd.DataFrame,
    ) -> pd.DataFrame:
        """Run path-only backtest for all alerts.
        
        Args:
            alerts: List of Alert objects to analyze
            candles_df: DataFrame with OHLCV candles (must have 'timestamp', 'mint', 'open', 'high', 'low', 'close', 'volume')
        
        Returns:
            DataFrame with path metrics for each alert:
            - alert_id: Alert identifier
            - mint: Token mint address
            - caller_name: Caller name
            - entry_time: Alert timestamp
            - entry_price: Price at alert time
            - ath: All-time high price reached
            - atl: All-time low price reached
            - ath_time: Timestamp when ATH was reached
            - atl_time: Timestamp when ATL was reached
            - max_multiple: Maximum multiple reached
            - min_multiple: Minimum multiple reached
            - hit_2x, hit_3x, hit_4x, hit_5x, hit_10x: Boolean flags
            - time_to_2x, time_to_3x, etc.: Time to reach each multiple (seconds)
            - max_drawdown: Maximum drawdown from entry
            - max_drawdown_time: Timestamp of maximum drawdown
            - transitions: List of transitions (e.g., "2x->3x")
            - num_transitions: Number of transitions
        """
        logger.info(f"Running path-only backtest for {len(alerts)} alerts")
        
        # Convert alerts to DataFrame format expected by TruthLayerMetrics
        alerts_data = []
        for alert in alerts:
            alerts_data.append({
                "id": alert.id,
                "caller_name": alert.caller_name,
                "mint": alert.mint,
                "alert_timestamp": alert.alert_timestamp,
                "side": alert.side,
            })
        
        alerts_df = pd.DataFrame(alerts_data)
        
        # Compute Truth Layer metrics
        truth_df = self.metrics_computer.compute_truth_layer(
            alerts_df=alerts_df,
            candles_df=candles_df,
            lookforward_window=self.lookforward_window,
        )
        
        logger.info(
            f"Path-only backtest complete: {len(truth_df)} alerts processed, "
            f"{truth_df['hit_2x'].sum()} hit 2x, "
            f"{truth_df['hit_3x'].sum()} hit 3x"
        )
        
        return truth_df

    def run_from_files(
        self,
        alerts_file: Path,
        candles_file: Path,
        output_file: Optional[Path] = None,
    ) -> Dict[str, any]:
        """Run path-only backtest from Parquet files.
        
        Args:
            alerts_file: Path to alerts.parquet
            candles_file: Path to ohlcv.parquet (or candles.parquet)
            output_file: Optional path to output truth_layer.parquet.
                If None, returns DataFrame without writing.
        
        Returns:
            Dictionary with:
            - truth_df: DataFrame with path metrics
            - file_path: Path to output file (if written)
            - fingerprint: File fingerprint (if written)
            - row_count: Number of alerts processed
        """
        logger.info(f"Loading alerts from {alerts_file}")
        alerts_df = pd.read_parquet(alerts_file)
        
        logger.info(f"Loading candles from {candles_file}")
        candles_df = pd.read_parquet(candles_file)
        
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
        
        # Run path-only backtest
        truth_df = self.run(alerts, candles_df)
        
        result = {
            "truth_df": truth_df,
            "row_count": len(truth_df),
        }
        
        # Write output if requested
        if output_file:
            metadata = self.metrics_computer.write_truth_layer(
                truth_df=truth_df,
                output_file=output_file,
            )
            result.update({
                "file_path": metadata["file_path"],
                "fingerprint": metadata["fingerprint"],
            })
            logger.info(f"Truth Layer metrics written to {output_file}")
        
        return result


def run_path_only_backtest(
    alerts_file: Path,
    candles_file: Path,
    output_file: Path,
    lookforward_window: Optional[pd.Timedelta] = None,
) -> Dict[str, any]:
    """Convenience function to run path-only backtest from files.
    
    Args:
        alerts_file: Path to alerts.parquet
        candles_file: Path to ohlcv.parquet
        output_file: Path to output truth_layer.parquet
        lookforward_window: Optional time window to analyze
    
    Returns:
        Dictionary with execution results and file metadata
    """
    backtest = PathOnlyBacktest(lookforward_window=lookforward_window)
    return backtest.run_from_files(
        alerts_file=alerts_file,
        candles_file=candles_file,
        output_file=output_file,
    )

