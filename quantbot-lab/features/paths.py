"""Path metrics computation.

This module computes path metrics such as drawdown paths, volatility paths,
and price path metrics from feature-enhanced candles.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from materializer.fingerprints import calculate_parquet_fingerprint

logger = logging.getLogger(__name__)


class PathMetricsComputer:
    """Computes path metrics from feature-enhanced candles."""

    def __init__(self):
        """Initialize PathMetricsComputer."""
        pass

    def compute_drawdown_paths(
        self,
        df: pd.DataFrame,
        price_column: str = "close",
        mint_column: Optional[str] = "mint",
    ) -> pd.DataFrame:
        """Compute drawdown paths (peak-to-trough drawdowns).

        Args:
            df: DataFrame with candles and features
            price_column: Column name for price (default: 'close')
            mint_column: Optional column name for mint (for multi-token analysis)

        Returns:
            DataFrame with drawdown path metrics
        """
        if df.empty:
            return pd.DataFrame()

        result_rows = []

        # Group by mint if specified
        if mint_column and mint_column in df.columns:
            groups = df.groupby(mint_column)
        else:
            groups = [("", df)]

        for mint, group_df in groups:
            group_df = group_df.sort_values("timestamp" if "timestamp" in group_df.columns else group_df.index)
            prices = group_df[price_column].values

            # Track running peak and drawdown
            running_peak = prices[0]
            drawdowns = []
            drawdown_durations = []
            recovery_indices = []

            for i, price in enumerate(prices):
                # Update running peak
                if price > running_peak:
                    running_peak = price

                # Calculate drawdown from peak
                drawdown = (price - running_peak) / running_peak if running_peak > 0 else 0.0
                drawdowns.append(drawdown)

                # Track drawdown duration (simplified)
                if drawdown < 0:
                    # In drawdown - find how long
                    duration = 0
                    for j in range(i, -1, -1):
                        if prices[j] >= running_peak:
                            break
                        duration += 1
                    drawdown_durations.append(duration)
                else:
                    drawdown_durations.append(0)

                # Track recovery (simplified - when price returns to peak)
                recovery = 1 if price >= running_peak else 0
                recovery_indices.append(recovery)

            # Create result DataFrame for this mint
            result_df = group_df[["timestamp"]].copy() if "timestamp" in group_df.columns else pd.DataFrame(index=group_df.index)
            if mint_column:
                result_df[mint_column] = mint
            result_df["drawdown"] = drawdowns
            result_df["drawdown_duration"] = drawdown_durations
            result_df["recovery"] = recovery_indices
            result_df["running_peak"] = [running_peak] * len(result_df)

            result_rows.append(result_df)

        if result_rows:
            return pd.concat(result_rows, ignore_index=True)
        return pd.DataFrame()

    def compute_volatility_paths(
        self,
        df: pd.DataFrame,
        price_column: str = "close",
        window: int = 20,
        mint_column: Optional[str] = "mint",
    ) -> pd.DataFrame:
        """Compute volatility paths (rolling volatility).

        Args:
            df: DataFrame with candles and features
            price_column: Column name for price (default: 'close')
            window: Rolling window size (default: 20)
            mint_column: Optional column name for mint

        Returns:
            DataFrame with volatility path metrics
        """
        if df.empty:
            return pd.DataFrame()

        result_rows = []

        # Group by mint if specified
        if mint_column and mint_column in df.columns:
            groups = df.groupby(mint_column)
        else:
            groups = [("", df)]

        for mint, group_df in groups:
            group_df = group_df.sort_values("timestamp" if "timestamp" in group_df.columns else group_df.index)

            # Calculate returns
            prices = group_df[price_column]
            returns = prices.pct_change()

            # Calculate rolling volatility (std of returns)
            rolling_vol = returns.rolling(window=window).std()

            # Calculate volatility regimes (simplified: high/medium/low)
            vol_mean = rolling_vol.mean()
            vol_std = rolling_vol.std()
            vol_regime = pd.cut(
                rolling_vol,
                bins=[-float("inf"), vol_mean - vol_std, vol_mean + vol_std, float("inf")],
                labels=["low", "medium", "high"],
            )

            # Create result DataFrame
            result_df = group_df[["timestamp"]].copy() if "timestamp" in group_df.columns else pd.DataFrame(index=group_df.index)
            if mint_column:
                result_df[mint_column] = mint
            result_df["volatility"] = rolling_vol.values
            result_df["volatility_regime"] = vol_regime.astype(str).values
            result_df["returns"] = returns.values

            result_rows.append(result_df)

        if result_rows:
            return pd.concat(result_rows, ignore_index=True)
        return pd.DataFrame()

    def compute_price_paths(
        self,
        df: pd.DataFrame,
        price_column: str = "close",
        mint_column: Optional[str] = "mint",
    ) -> pd.DataFrame:
        """Compute price path metrics (returns, price changes).

        Args:
            df: DataFrame with candles and features
            price_column: Column name for price (default: 'close')
            mint_column: Optional column name for mint

        Returns:
            DataFrame with price path metrics
        """
        if df.empty:
            return pd.DataFrame()

        result_rows = []

        # Group by mint if specified
        if mint_column and mint_column in df.columns:
            groups = df.groupby(mint_column)
        else:
            groups = [("", df)]

        for mint, group_df in groups:
            group_df = group_df.sort_values("timestamp" if "timestamp" in group_df.columns else group_df.index)

            prices = group_df[price_column]

            # Calculate returns
            returns = prices.pct_change()

            # Calculate price changes
            price_changes = prices.diff()

            # Calculate cumulative returns
            cumulative_returns = (1 + returns).cumprod() - 1

            # Create result DataFrame
            result_df = group_df[["timestamp"]].copy() if "timestamp" in group_df.columns else pd.DataFrame(index=group_df.index)
            if mint_column:
                result_df[mint_column] = mint
            result_df["returns"] = returns.values
            result_df["price_change"] = price_changes.values
            result_df["cumulative_returns"] = cumulative_returns.values

            result_rows.append(result_df)

        if result_rows:
            return pd.concat(result_rows, ignore_index=True)
        return pd.DataFrame()

    def compute_all_paths(
        self,
        df: pd.DataFrame,
        price_column: str = "close",
        volatility_window: int = 20,
        mint_column: Optional[str] = "mint",
    ) -> pd.DataFrame:
        """Compute all path metrics and combine into single DataFrame.

        Args:
            df: DataFrame with candles and features
            price_column: Column name for price
            volatility_window: Window size for volatility calculation
            mint_column: Optional column name for mint

        Returns:
            Combined DataFrame with all path metrics
        """
        logger.info("Computing path metrics")

        # Compute each type of path metric
        drawdown_paths = self.compute_drawdown_paths(df, price_column, mint_column)
        volatility_paths = self.compute_volatility_paths(df, price_column, volatility_window, mint_column)
        price_paths = self.compute_price_paths(df, price_column, mint_column)

        # Combine all paths
        # Start with base columns (timestamp, mint if present)
        base_cols = ["timestamp"] if "timestamp" in df.columns else []
        if mint_column and mint_column in df.columns:
            base_cols.append(mint_column)

        if base_cols:
            # Merge on base columns
            result = df[base_cols].copy()
        else:
            result = pd.DataFrame(index=df.index)

        # Merge path metrics
        for path_df in [drawdown_paths, volatility_paths, price_paths]:
            if not path_df.empty:
                # Merge on timestamp or index
                if "timestamp" in result.columns and "timestamp" in path_df.columns:
                    result = result.merge(
                        path_df.drop(columns=["timestamp"] if "timestamp" in path_df.columns else []),
                        left_index=True,
                        right_index=True,
                        how="left",
                    )
                else:
                    # Merge on index
                    for col in path_df.columns:
                        if col not in result.columns:
                            result[col] = path_df[col].values

        logger.info(f"Computed path metrics: {len(result)} rows, {len(result.columns)} columns")
        return result

    def write_paths(
        self,
        paths_df: pd.DataFrame,
        output_file: Path,
        schema_version: str = "1.0",
    ) -> Dict[str, any]:
        """Write path metrics to Parquet file with fingerprint.

        Args:
            paths_df: DataFrame with path metrics
            output_file: Output Parquet file path
            schema_version: Schema version string

        Returns:
            Dictionary with file metadata
        """
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Writing path metrics to {output_file}")

        # Convert DataFrame to PyArrow Table
        table = pa.Table.from_pandas(paths_df)

        # Add schema version metadata
        metadata = table.schema.metadata or {}
        metadata[b"schema_version"] = schema_version.encode("utf-8")
        metadata[b"description"] = b"Path metrics: drawdown paths, volatility paths, price paths"
        table = table.replace_schema_metadata(metadata)

        # Write to Parquet
        pq.write_table(table, output_file, compression="snappy", write_statistics=True)

        # Calculate fingerprint
        fingerprint = calculate_parquet_fingerprint(output_file)

        logger.info(f"Path metrics written: {len(paths_df)} rows, fingerprint: {fingerprint[:16]}...")

        return {
            "file_path": str(output_file),
            "fingerprint": fingerprint,
            "row_count": len(paths_df),
            "column_count": len(paths_df.columns),
            "schema_version": schema_version,
        }

