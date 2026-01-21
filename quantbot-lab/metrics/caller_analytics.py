"""Caller-level analytics and aggregation.

This module provides analytics aggregated by caller:
- Per-caller performance metrics
- ATH/ATL distributions
- Hit rate distributions (2x, 3x, 4x, etc.)
- Time-to-multiple distributions
- Caller comparison utilities
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)


class CallerAnalytics:
    """Caller-level analytics engine."""

    def __init__(self):
        """Initialize CallerAnalytics."""
        pass

    def aggregate_by_caller(
        self,
        truth_df: pd.DataFrame,
    ) -> pd.DataFrame:
        """Aggregate Truth Layer metrics by caller.

        Args:
            truth_df: DataFrame with Truth Layer metrics (from path_metrics)

        Returns:
            DataFrame with per-caller aggregated metrics
        """
        if truth_df.empty:
            return pd.DataFrame()

        logger.info(f"Aggregating metrics for {truth_df['caller_name'].nunique()} callers")

        # Group by caller
        caller_groups = truth_df.groupby("caller_name")

        aggregated = []

        for caller_name, group_df in caller_groups:
            # Calculate aggregate metrics
            metrics = {
                "caller_name": caller_name,
                "total_alerts": len(group_df),
                # Hit rates
                "hit_2x_count": group_df["hit_2x"].sum(),
                "hit_3x_count": group_df["hit_3x"].sum(),
                "hit_4x_count": group_df["hit_4x"].sum(),
                "hit_5x_count": group_df["hit_5x"].sum(),
                "hit_10x_count": group_df["hit_10x"].sum(),
                "hit_2x_rate": group_df["hit_2x"].mean(),
                "hit_3x_rate": group_df["hit_3x"].mean(),
                "hit_4x_rate": group_df["hit_4x"].mean(),
                "hit_5x_rate": group_df["hit_5x"].mean(),
                "hit_10x_rate": group_df["hit_10x"].mean(),
                # Multiple statistics
                "avg_max_multiple": group_df["max_multiple"].mean(),
                "median_max_multiple": group_df["max_multiple"].median(),
                "max_max_multiple": group_df["max_multiple"].max(),
                "min_max_multiple": group_df["max_multiple"].min(),
                # Time to multiples (in hours)
                "avg_time_to_2x_hours": group_df[group_df["time_to_2x"].notna()]["time_to_2x"].mean() / 3600 if "time_to_2x" in group_df.columns and group_df["time_to_2x"].notna().any() else None,
                "avg_time_to_3x_hours": group_df[group_df["time_to_3x"].notna()]["time_to_3x"].mean() / 3600 if "time_to_3x" in group_df.columns and group_df["time_to_3x"].notna().any() else None,
                "median_time_to_2x_hours": group_df[group_df["time_to_2x"].notna()]["time_to_2x"].median() / 3600 if "time_to_2x" in group_df.columns and group_df["time_to_2x"].notna().any() else None,
                # Drawdown statistics
                "avg_max_drawdown": group_df["max_drawdown"].mean(),
                "worst_drawdown": group_df["max_drawdown"].min(),
                # Transition statistics
                "avg_transitions": group_df["num_transitions"].mean(),
                "max_transitions": group_df["num_transitions"].max(),
            }

            aggregated.append(metrics)

        result_df = pd.DataFrame(aggregated)
        
        # Sort by hit_2x_rate descending
        result_df = result_df.sort_values("hit_2x_rate", ascending=False)

        logger.info(f"Aggregated metrics for {len(result_df)} callers")

        return result_df

    def compute_ath_atl_distributions(
        self,
        truth_df: pd.DataFrame,
    ) -> Dict[str, pd.DataFrame]:
        """Compute ATH/ATL distributions.

        Args:
            truth_df: DataFrame with Truth Layer metrics

        Returns:
            Dictionary with distribution DataFrames:
            - ath_distribution: Distribution of ATH values
            - atl_distribution: Distribution of ATL values
            - multiple_distribution: Distribution of max multiples
        """
        if truth_df.empty:
            return {
                "ath_distribution": pd.DataFrame(),
                "atl_distribution": pd.DataFrame(),
                "multiple_distribution": pd.DataFrame(),
            }

        # ATH distribution
        ath_dist = truth_df["ath"].value_counts(bins=20).reset_index()
        ath_dist.columns = ["ath_range", "count"]
        ath_dist = ath_dist.sort_values("ath_range")

        # ATL distribution
        atl_dist = truth_df["atl"].value_counts(bins=20).reset_index()
        atl_dist.columns = ["atl_range", "count"]
        atl_dist = atl_dist.sort_values("atl_range")

        # Multiple distribution
        multiple_dist = truth_df["max_multiple"].value_counts(bins=20).reset_index()
        multiple_dist.columns = ["multiple_range", "count"]
        multiple_dist = multiple_dist.sort_values("multiple_range")

        return {
            "ath_distribution": ath_dist,
            "atl_distribution": atl_dist,
            "multiple_distribution": multiple_dist,
        }

    def compute_period_metrics(
        self,
        truth_df: pd.DataFrame,
        period: str = "daily",
    ) -> pd.DataFrame:
        """Compute metrics aggregated by time period.

        Args:
            truth_df: DataFrame with Truth Layer metrics
            period: Period for aggregation: "daily", "weekly", "monthly"

        Returns:
            DataFrame with period-aggregated metrics
        """
        if truth_df.empty:
            return pd.DataFrame()

        # Convert entry_time to datetime
        truth_df = truth_df.copy()
        truth_df["entry_time"] = pd.to_datetime(truth_df["entry_time"])

        # Create period column
        if period == "daily":
            truth_df["period"] = truth_df["entry_time"].dt.date
        elif period == "weekly":
            truth_df["period"] = truth_df["entry_time"].dt.to_period("W")
        elif period == "monthly":
            truth_df["period"] = truth_df["entry_time"].dt.to_period("M")
        else:
            raise ValueError(f"Invalid period: {period}")

        # Group by period
        period_groups = truth_df.groupby("period")

        aggregated = []

        for period_val, group_df in period_groups:
            metrics = {
                "period": str(period_val),
                "total_alerts": len(group_df),
                "hit_2x_count": group_df["hit_2x"].sum(),
                "hit_3x_count": group_df["hit_3x"].sum(),
                "hit_2x_rate": group_df["hit_2x"].mean(),
                "hit_3x_rate": group_df["hit_3x"].mean(),
                "avg_max_multiple": group_df["max_multiple"].mean(),
            }
            aggregated.append(metrics)

        result_df = pd.DataFrame(aggregated)
        result_df = result_df.sort_values("period")

        return result_df

    def write_caller_analytics(
        self,
        caller_df: pd.DataFrame,
        output_file: Path,
        schema_version: str = "1.0",
    ) -> Dict[str, any]:
        """Write caller analytics to Parquet file.

        Args:
            caller_df: DataFrame with caller analytics
            output_file: Output file path
            schema_version: Schema version

        Returns:
            Dictionary with file metadata
        """
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Writing caller analytics to {output_file}")

        # Convert to PyArrow Table
        table = pa.Table.from_pandas(caller_df)

        # Add metadata
        metadata = table.schema.metadata or {}
        metadata[b"schema_version"] = schema_version.encode("utf-8")
        metadata[b"description"] = b"Caller-level aggregated analytics"
        table = table.replace_schema_metadata(metadata)

        # Write to Parquet
        pq.write_table(table, output_file, compression="snappy", write_statistics=True)

        from materializer.fingerprints import calculate_parquet_fingerprint
        fingerprint = calculate_parquet_fingerprint(output_file)

        logger.info(f"Caller analytics written: {len(caller_df)} callers")

        return {
            "file_path": str(output_file),
            "fingerprint": fingerprint,
            "row_count": len(caller_df),
            "schema_version": schema_version,
        }


def compute_caller_analytics_from_truth(
    truth_file: Path,
    output_file: Path,
) -> Dict[str, any]:
    """Compute caller analytics from Truth Layer file.

    Args:
        truth_file: Path to truth_layer.parquet
        output_file: Path to output caller_analytics.parquet

    Returns:
        Dictionary with file metadata
    """
    logger.info("Computing caller analytics from Truth Layer")

    # Load Truth Layer data
    truth_df = pd.read_parquet(truth_file)

    # Compute analytics
    analytics = CallerAnalytics()
    caller_df = analytics.aggregate_by_caller(truth_df)

    # Write output
    return analytics.write_caller_analytics(caller_df, output_file)

