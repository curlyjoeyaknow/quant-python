"""Data quality validation for materialized data.

This module provides data quality checks including:
- Date range validation
- Coverage checks
- Gap detection
- Duplicate detection
- Coverage threshold enforcement
- Alert-to-OHLCV coverage validation
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from contracts.exceptions import InsufficientCoverageError

logger = logging.getLogger(__name__)


@dataclass
class CoverageReport:
    """Coverage report for alerts vs OHLCV data."""

    total_alerts: int
    alerts_with_data: int
    coverage_pct: float
    missing_timestamps: List[datetime]
    gaps: List[Dict[str, Any]]


def validate_coverage(
    alerts_df: pd.DataFrame,
    candles_df: pd.DataFrame,
    min_coverage: float = 0.95,
) -> CoverageReport:
    """Validate sufficient OHLCV coverage for alerts.
    
    Args:
        alerts_df: DataFrame with alerts (must have 'timestamp' or 'alert_timestamp' column)
        candles_df: DataFrame with OHLCV candles (must have 'timestamp' column)
        min_coverage: Minimum coverage threshold (default: 0.95 = 95%)
        
    Returns:
        CoverageReport with coverage metrics
        
    Raises:
        InsufficientCoverageError: If coverage below threshold
        ValueError: If required columns missing
    """
    # Determine timestamp column for alerts
    alert_ts_col = "timestamp" if "timestamp" in alerts_df.columns else "alert_timestamp"
    if alert_ts_col not in alerts_df.columns:
        raise ValueError("alerts_df must have 'timestamp' or 'alert_timestamp' column")
    
    if "timestamp" not in candles_df.columns:
        raise ValueError("candles_df must have 'timestamp' column")
    
    # Get required timestamps from alerts
    required_timestamps = set(pd.to_datetime(alerts_df[alert_ts_col]).dt.floor("T").unique())
    
    # Get available timestamps from candles (round to minute for matching)
    available_timestamps = set(pd.to_datetime(candles_df["timestamp"]).dt.floor("T").unique())
    
    # Find missing timestamps
    missing = required_timestamps - available_timestamps
    
    # Calculate coverage
    if len(required_timestamps) == 0:
        coverage = 1.0
    else:
        coverage = len(required_timestamps - missing) / len(required_timestamps)
    
    # Check threshold
    if coverage < min_coverage:
        raise InsufficientCoverageError(
            f"Coverage {coverage:.1%} below threshold {min_coverage:.1%}. "
            f"Missing data for {len(missing)} timestamps out of {len(required_timestamps)} required."
        )
    
    # Detect gaps in candles
    gaps = []
    if len(candles_df) > 1:
        candles_sorted = candles_df.sort_values("timestamp")
        timestamps = pd.to_datetime(candles_sorted["timestamp"])
        for i in range(len(timestamps) - 1):
            gap = timestamps.iloc[i + 1] - timestamps.iloc[i]
            # Consider gaps > 1 hour as significant
            if gap > timedelta(hours=1):
                gaps.append({
                    "start": timestamps.iloc[i].isoformat(),
                    "end": timestamps.iloc[i + 1].isoformat(),
                    "duration_seconds": gap.total_seconds(),
                })
    
    return CoverageReport(
        total_alerts=len(alerts_df),
        alerts_with_data=len(alerts_df[alerts_df[alert_ts_col].isin(available_timestamps)]),
        coverage_pct=coverage,
        missing_timestamps=sorted(missing),
        gaps=gaps,
    )


class DataQualityValidator:
    """Validates data quality for materialized inputs."""

    def __init__(self, coverage_threshold: float = 0.95):
        """Initialize DataQualityValidator.

        Args:
            coverage_threshold: Minimum coverage percentage (default: 0.95 = 95%)
        """
        self.coverage_threshold = coverage_threshold

    def validate_date_range(self, start_ts: datetime, end_ts: datetime) -> Tuple[bool, Optional[str]]:
        """Validate date range is valid.

        Args:
            start_ts: Start timestamp
            end_ts: End timestamp

        Returns:
            Tuple of (is_valid, error_message)
        """
        if start_ts >= end_ts:
            return False, f"start_ts ({start_ts}) must be < end_ts ({end_ts})"

        if start_ts.tzinfo is None or end_ts.tzinfo is None:
            return False, "Timestamps must be timezone-aware (UTC)"

        # Check for reasonable date range (not too far in future/past)
        now = datetime.now(start_ts.tzinfo)
        if end_ts > now:
            return False, f"end_ts ({end_ts}) cannot be in the future"

        # Check for reasonable range (not too large)
        max_range_days = 365 * 5  # 5 years
        if (end_ts - start_ts).days > max_range_days:
            return False, f"Date range exceeds maximum allowed ({max_range_days} days)"

        return True, None

    def check_coverage(
        self,
        df: pd.DataFrame,
        timestamp_col: str,
        expected_interval: timedelta,
        mint_col: Optional[str] = None,
    ) -> Dict[str, any]:
        """Check data coverage for a time series.

        Args:
            df: DataFrame with time series data
            timestamp_col: Name of timestamp column
            expected_interval: Expected interval between timestamps
            mint_col: Optional column name for mint (for multi-token analysis)

        Returns:
            Dictionary with coverage metrics
        """
        if df.empty:
            return {
                "coverage_percentage": 0.0,
                "gaps": [],
                "duplicates": 0,
                "total_expected": 0,
                "total_actual": 0,
            }

        # Group by mint if specified
        if mint_col and mint_col in df.columns:
            results = {}
            for mint, group_df in df.groupby(mint_col):
                results[mint] = self._check_coverage_single_series(
                    group_df, timestamp_col, expected_interval
                )
            return results
        else:
            return self._check_coverage_single_series(df, timestamp_col, expected_interval)

    def _check_coverage_single_series(
        self, df: pd.DataFrame, timestamp_col: str, expected_interval: timedelta
    ) -> Dict[str, any]:
        """Check coverage for a single time series.

        Args:
            df: DataFrame with time series data
            timestamp_col: Name of timestamp column
            expected_interval: Expected interval between timestamps

        Returns:
            Dictionary with coverage metrics
        """
        if df.empty:
            return {
                "coverage_percentage": 0.0,
                "gaps": [],
                "duplicates": 0,
                "total_expected": 0,
                "total_actual": 0,
            }

        # Sort by timestamp
        df_sorted = df.sort_values(timestamp_col).copy()

        # Check for duplicates
        duplicates = df_sorted.duplicated(subset=[timestamp_col]).sum()

        # Remove duplicates for gap detection
        df_unique = df_sorted.drop_duplicates(subset=[timestamp_col])

        # Calculate expected number of intervals
        min_ts = df_unique[timestamp_col].min()
        max_ts = df_unique[timestamp_col].max()
        total_duration = max_ts - min_ts
        total_expected = int(total_duration / expected_interval) + 1
        total_actual = len(df_unique)

        # Detect gaps
        gaps = []
        if len(df_unique) > 1:
            timestamps = df_unique[timestamp_col].values
            for i in range(len(timestamps) - 1):
                gap = pd.Timestamp(timestamps[i + 1]) - pd.Timestamp(timestamps[i])
                if gap > expected_interval * 1.5:  # Allow 50% tolerance
                    gaps.append(
                        {
                            "start": pd.Timestamp(timestamps[i]).isoformat(),
                            "end": pd.Timestamp(timestamps[i + 1]).isoformat(),
                            "duration_seconds": gap.total_seconds(),
                            "expected_interval_seconds": expected_interval.total_seconds(),
                        }
                    )

        coverage_percentage = (total_actual / total_expected * 100) if total_expected > 0 else 0.0

        return {
            "coverage_percentage": coverage_percentage,
            "gaps": gaps,
            "duplicates": int(duplicates),
            "total_expected": total_expected,
            "total_actual": total_actual,
            "min_ts": min_ts.isoformat(),
            "max_ts": max_ts.isoformat(),
        }

    def validate_coverage_threshold(self, coverage_percentage: float, fail_on_threshold: bool = True) -> Tuple[bool, Optional[str]]:
        """Validate coverage meets threshold.

        Args:
            coverage_percentage: Coverage percentage (0-100)
            fail_on_threshold: If True, raise error on threshold violation

        Returns:
            Tuple of (is_valid, warning_message)
        """
        if coverage_percentage < self.coverage_threshold * 100:
            message = f"Coverage {coverage_percentage:.2f}% below threshold {self.coverage_threshold * 100:.2f}%"
            if fail_on_threshold:
                logger.error(message)
                return False, message
            else:
                logger.warning(message)
                return True, message
        return True, None

    def log_quality_metrics(self, metrics: Dict[str, any], artifact_name: str) -> None:
        """Log data quality metrics.

        Args:
            metrics: Quality metrics dictionary
            artifact_name: Name of the artifact being validated
        """
        logger.info(f"Data quality metrics for {artifact_name}:")
        logger.info(f"  Coverage: {metrics.get('coverage_percentage', 0):.2f}%")
        logger.info(f"  Total expected: {metrics.get('total_expected', 0)}")
        logger.info(f"  Total actual: {metrics.get('total_actual', 0)}")
        logger.info(f"  Duplicates: {metrics.get('duplicates', 0)}")
        logger.info(f"  Gaps detected: {len(metrics.get('gaps', []))}")

        if metrics.get("gaps"):
            logger.warning(f"  Gap details: {metrics['gaps']}")

