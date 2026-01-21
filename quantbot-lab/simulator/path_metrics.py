"""Truth Layer path metrics computation.

This module implements the Truth Layer from the three-layer backtesting architecture.
It computes raw path metrics without applying any trading policy:
- Multiple hits (2x, 3x, 4x, 5x, etc.)
- ATH/ATL (All-Time High/Low) tracking
- Time-to-multiples
- Drawdown paths
- Path transitions (2x → 3x, etc.)

These metrics represent the "truth" of what happened in the market,
independent of any trading strategy or policy.
"""

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from contracts.schemas import Alert
from materializer.fingerprints import calculate_parquet_fingerprint

logger = logging.getLogger(__name__)


class TruthLayerMetrics:
    """Computes Truth Layer path metrics for caller-centric backtesting.
    
    The Truth Layer computes what actually happened in the market after each alert,
    without applying any trading policy. This provides the "ground truth" for
    evaluating different trading strategies.
    """

    def __init__(self):
        """Initialize TruthLayerMetrics."""
        self.multiples = [2.0, 3.0, 4.0, 5.0, 10.0]  # Track these multiples

    def compute_alert_path_metrics(
        self,
        alert: Alert,
        candles_df: pd.DataFrame,
        lookforward_window: Optional[timedelta] = None,
    ) -> Dict[str, any]:
        """Compute path metrics for a single alert.

        Args:
            alert: Alert object with entry information
            candles_df: DataFrame with OHLCV candles for the alert's token
            lookforward_window: Optional time window to analyze (default: analyze all future candles)

        Returns:
            Dictionary with path metrics:
            - alert_id: Alert identifier
            - mint: Token mint address
            - entry_time: Alert timestamp
            - entry_price: Price at alert time (candle close)
            - ath: All-time high price reached
            - atl: All-time low price reached
            - ath_time: Timestamp when ATH was reached
            - atl_time: Timestamp when ATL was reached
            - max_multiple: Maximum multiple reached (price / entry_price)
            - min_multiple: Minimum multiple reached (price / entry_price)
            - hit_2x: Boolean, whether 2x was hit
            - hit_3x: Boolean, whether 3x was hit
            - hit_4x: Boolean, whether 4x was hit
            - hit_5x: Boolean, whether 5x was hit
            - hit_10x: Boolean, whether 10x was hit
            - time_to_2x: Time to reach 2x (None if not reached)
            - time_to_3x: Time to reach 3x (None if not reached)
            - time_to_4x: Time to reach 4x (None if not reached)
            - time_to_5x: Time to reach 5x (None if not reached)
            - time_to_10x: Time to reach 10x (None if not reached)
            - max_drawdown: Maximum drawdown from entry
            - max_drawdown_time: Timestamp of maximum drawdown
            - transitions: List of transitions (e.g., "2x->3x", "3x->4x")
        """
        # Filter candles to those after alert timestamp
        alert_time = pd.to_datetime(alert.alert_timestamp)
        future_candles = candles_df[candles_df["timestamp"] > alert_time].copy()

        if lookforward_window:
            end_time = alert_time + lookforward_window
            future_candles = future_candles[future_candles["timestamp"] <= end_time]

        if future_candles.empty:
            logger.warning(f"No future candles found for alert {alert.id} at {alert_time}")
            return self._empty_metrics(alert)

        # Get entry price (close price of candle at or just before alert time)
        entry_candles = candles_df[candles_df["timestamp"] <= alert_time]
        if entry_candles.empty:
            logger.warning(f"No entry candle found for alert {alert.id} at {alert_time}")
            return self._empty_metrics(alert)

        entry_price = entry_candles.iloc[-1]["close"]

        # Sort future candles by timestamp
        future_candles = future_candles.sort_values("timestamp")

        # Track metrics
        ath = entry_price
        atl = entry_price
        ath_time = alert_time
        atl_time = alert_time
        max_multiple = 1.0
        min_multiple = 1.0
        max_drawdown = 0.0
        max_drawdown_time = alert_time

        # Track multiple hits
        multiples_hit = {m: False for m in self.multiples}
        time_to_multiple = {m: None for m in self.multiples}
        transitions = []
        last_hit_multiple = 1.0

        # Iterate through future candles
        for idx, row in future_candles.iterrows():
            timestamp = row["timestamp"]
            high = row["high"]
            low = row["low"]
            close = row["close"]

            # Update ATH/ATL
            if high > ath:
                ath = high
                ath_time = timestamp

            if low < atl:
                atl = low
                atl_time = timestamp

            # Calculate multiples
            high_multiple = high / entry_price if entry_price > 0 else 0
            low_multiple = low / entry_price if entry_price > 0 else 0
            close_multiple = close / entry_price if entry_price > 0 else 0

            # Update max/min multiples
            if high_multiple > max_multiple:
                max_multiple = high_multiple

            if low_multiple < min_multiple:
                min_multiple = low_multiple

            # Calculate drawdown (from entry price)
            drawdown = (low - entry_price) / entry_price if entry_price > 0 else 0
            if drawdown < max_drawdown:
                max_drawdown = drawdown
                max_drawdown_time = timestamp

            # Check for multiple hits (use high price for upside)
            for multiple in sorted(self.multiples):
                if not multiples_hit[multiple] and high_multiple >= multiple:
                    multiples_hit[multiple] = True
                    time_to_multiple[multiple] = (timestamp - alert_time).total_seconds()

                    # Record transition
                    if last_hit_multiple < multiple:
                        transition = f"{last_hit_multiple:.1f}x->{multiple:.1f}x"
                        transitions.append(transition)
                        last_hit_multiple = multiple

        # Build result dictionary
        result = {
            "alert_id": alert.id,
            "mint": alert.mint,
            "caller_name": alert.caller_name,
            "entry_time": alert_time.isoformat(),
            "entry_price": float(entry_price),
            "ath": float(ath),
            "atl": float(atl),
            "ath_time": ath_time.isoformat(),
            "atl_time": atl_time.isoformat(),
            "max_multiple": float(max_multiple),
            "min_multiple": float(min_multiple),
            "hit_2x": multiples_hit[2.0],
            "hit_3x": multiples_hit[3.0],
            "hit_4x": multiples_hit[4.0],
            "hit_5x": multiples_hit[5.0],
            "hit_10x": multiples_hit[10.0],
            "time_to_2x": time_to_multiple[2.0],
            "time_to_3x": time_to_multiple[3.0],
            "time_to_4x": time_to_multiple[4.0],
            "time_to_5x": time_to_multiple[5.0],
            "time_to_10x": time_to_multiple[10.0],
            "max_drawdown": float(max_drawdown),
            "max_drawdown_time": max_drawdown_time.isoformat(),
            "transitions": ",".join(transitions) if transitions else "",
            "num_transitions": len(transitions),
        }

        return result

    def _empty_metrics(self, alert: Alert) -> Dict[str, any]:
        """Return empty metrics for alerts with no data."""
        return {
            "alert_id": alert.id,
            "mint": alert.mint,
            "caller_name": alert.caller_name,
            "entry_time": alert.alert_timestamp.isoformat(),
            "entry_price": None,
            "ath": None,
            "atl": None,
            "ath_time": None,
            "atl_time": None,
            "max_multiple": None,
            "min_multiple": None,
            "hit_2x": False,
            "hit_3x": False,
            "hit_4x": False,
            "hit_5x": False,
            "hit_10x": False,
            "time_to_2x": None,
            "time_to_3x": None,
            "time_to_4x": None,
            "time_to_5x": None,
            "time_to_10x": None,
            "max_drawdown": None,
            "max_drawdown_time": None,
            "transitions": "",
            "num_transitions": 0,
        }

    def compute_truth_layer(
        self,
        alerts_df: pd.DataFrame,
        candles_df: pd.DataFrame,
        lookforward_window: Optional[timedelta] = None,
    ) -> pd.DataFrame:
        """Compute Truth Layer metrics for all alerts.

        Args:
            alerts_df: DataFrame with alerts
            candles_df: DataFrame with OHLCV candles
            lookforward_window: Optional time window to analyze

        Returns:
            DataFrame with Truth Layer metrics for each alert
        """
        logger.info(f"Computing Truth Layer metrics for {len(alerts_df)} alerts")

        results = []

        # Group candles by mint for efficient lookup
        candles_by_mint = {
            mint: group_df for mint, group_df in candles_df.groupby("mint")
        }

        # Process each alert
        for idx, row in alerts_df.iterrows():
            # Convert row to Alert object
            alert = Alert(
                id=row["id"],
                caller_name=row["caller_name"],
                mint=row["mint"],
                alert_timestamp=pd.to_datetime(row["alert_timestamp"]),
                side=row["side"],
                raw_payload=row.get("raw_payload", {}),
            )

            # Get candles for this token
            token_candles = candles_by_mint.get(alert.mint)
            if token_candles is None or token_candles.empty:
                logger.warning(f"No candles found for mint {alert.mint}")
                results.append(self._empty_metrics(alert))
                continue

            # Compute metrics for this alert
            metrics = self.compute_alert_path_metrics(
                alert, token_candles, lookforward_window
            )
            results.append(metrics)

        result_df = pd.DataFrame(results)
        logger.info(f"Computed Truth Layer metrics: {len(result_df)} rows")

        return result_df

    def write_truth_layer(
        self,
        truth_df: pd.DataFrame,
        output_file: Path,
        schema_version: str = "1.0",
    ) -> Dict[str, any]:
        """Write Truth Layer metrics to Parquet file.

        Args:
            truth_df: DataFrame with Truth Layer metrics
            output_file: Output Parquet file path
            schema_version: Schema version string

        Returns:
            Dictionary with file metadata
        """
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Writing Truth Layer metrics to {output_file}")

        # Convert DataFrame to PyArrow Table
        table = pa.Table.from_pandas(truth_df)

        # Add schema version metadata
        metadata = table.schema.metadata or {}
        metadata[b"schema_version"] = schema_version.encode("utf-8")
        metadata[b"description"] = b"Truth Layer: Raw path metrics without trading policy"
        metadata[b"layer"] = b"truth"
        table = table.replace_schema_metadata(metadata)

        # Write to Parquet
        pq.write_table(table, output_file, compression="snappy", write_statistics=True)

        # Calculate fingerprint
        fingerprint = calculate_parquet_fingerprint(output_file)

        logger.info(
            f"Truth Layer metrics written: {len(truth_df)} rows, fingerprint: {fingerprint[:16]}..."
        )

        return {
            "file_path": str(output_file),
            "fingerprint": fingerprint,
            "row_count": len(truth_df),
            "column_count": len(truth_df.columns),
            "schema_version": schema_version,
        }


def compute_truth_layer_from_files(
    alerts_file: Path,
    candles_file: Path,
    output_file: Path,
    lookforward_window: Optional[timedelta] = None,
) -> Dict[str, any]:
    """Compute Truth Layer metrics from Parquet files.

    Args:
        alerts_file: Path to alerts.parquet
        candles_file: Path to ohlcv.parquet (or candles.parquet)
        output_file: Path to output truth_layer.parquet
        lookforward_window: Optional time window to analyze

    Returns:
        Dictionary with file metadata
    """
    logger.info("Computing Truth Layer from files")

    # Load data
    alerts_df = pd.read_parquet(alerts_file)
    candles_df = pd.read_parquet(candles_file)

    # Compute Truth Layer
    computer = TruthLayerMetrics()
    truth_df = computer.compute_truth_layer(alerts_df, candles_df, lookforward_window)

    # Write output
    return computer.write_truth_layer(truth_df, output_file)

