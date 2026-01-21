"""Tests for caller analytics module."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from metrics.caller_analytics import CallerAnalytics, compute_caller_analytics_from_truth


class TestCallerAnalytics:
    """Tests for CallerAnalytics class."""

    def test_aggregate_by_caller(self):
        """Test aggregating metrics by caller."""
        analytics = CallerAnalytics()

        # Create test truth data with all required columns
        truth_df = pd.DataFrame({
            "caller_name": ["caller1", "caller1", "caller2", "caller2"],
            "hit_2x": [True, True, False, True],
            "hit_3x": [True, False, False, False],
            "hit_4x": [False, False, False, False],
            "hit_5x": [False, False, False, False],
            "hit_10x": [False, False, False, False],
            "max_multiple": [2.5, 2.0, 1.5, 2.2],
            "time_to_2x": [3600.0, 7200.0, None, 5400.0],
            "time_to_3x": [10800.0, None, None, None],
            "max_drawdown": [-0.1, -0.2, -0.15, -0.12],
            "num_transitions": [2, 1, 0, 1],
        })

        result = analytics.aggregate_by_caller(truth_df)

        assert len(result) == 2
        assert "caller_name" in result.columns
        assert "total_alerts" in result.columns
        assert "hit_2x_rate" in result.columns

        caller1 = result[result["caller_name"] == "caller1"].iloc[0]
        assert caller1["total_alerts"] == 2
        assert caller1["hit_2x_count"] == 2
        assert caller1["hit_2x_rate"] == 1.0

    def test_aggregate_by_caller_empty(self):
        """Test aggregating empty DataFrame."""
        analytics = CallerAnalytics()
        result = analytics.aggregate_by_caller(pd.DataFrame())
        assert result.empty

    def test_compute_ath_atl_distributions(self):
        """Test computing ATH/ATL distributions."""
        analytics = CallerAnalytics()

        truth_df = pd.DataFrame({
            "ath": [1.5, 2.0, 1.8, 2.5],
            "atl": [0.8, 0.9, 0.7, 1.0],
            "max_multiple": [1.5, 2.0, 1.8, 2.5],
        })

        distributions = analytics.compute_ath_atl_distributions(truth_df)

        assert "ath_distribution" in distributions
        assert "atl_distribution" in distributions
        assert "multiple_distribution" in distributions

        assert not distributions["ath_distribution"].empty
        assert not distributions["atl_distribution"].empty

    def test_compute_ath_atl_distributions_empty(self):
        """Test computing distributions for empty DataFrame."""
        analytics = CallerAnalytics()
        distributions = analytics.compute_ath_atl_distributions(pd.DataFrame())

        assert distributions["ath_distribution"].empty
        assert distributions["atl_distribution"].empty
        assert distributions["multiple_distribution"].empty

    def test_compute_period_metrics_daily(self):
        """Test computing period metrics (daily)."""
        analytics = CallerAnalytics()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1", "caller1", "caller2"],
            "entry_time": [
                "2024-01-01 10:00:00",
                "2024-01-01 14:00:00",
                "2024-01-02 10:00:00",
            ],
            "hit_2x": [True, True, False],
            "hit_3x": [False, False, False],
            "max_multiple": [2.0, 2.1, 1.5],
        })

        result = analytics.compute_period_metrics(truth_df, period="daily")

        assert len(result) == 2
        assert "period" in result.columns
        assert "total_alerts" in result.columns

    def test_compute_period_metrics_weekly(self):
        """Test computing period metrics (weekly)."""
        analytics = CallerAnalytics()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1"],
            "entry_time": ["2024-01-01 10:00:00"],
            "hit_2x": [True],
            "hit_3x": [False],
            "max_multiple": [2.0],
        })

        result = analytics.compute_period_metrics(truth_df, period="weekly")
        assert "period" in result.columns

    def test_compute_period_metrics_monthly(self):
        """Test computing period metrics (monthly)."""
        analytics = CallerAnalytics()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1"],
            "entry_time": ["2024-01-01 10:00:00"],
            "hit_2x": [True],
            "hit_3x": [False],
            "max_multiple": [2.0],
        })

        result = analytics.compute_period_metrics(truth_df, period="monthly")
        assert "period" in result.columns

    def test_compute_period_metrics_invalid(self):
        """Test computing period metrics with invalid period."""
        analytics = CallerAnalytics()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1"],
            "entry_time": ["2024-01-01 10:00:00"],
            "hit_2x": [True],
            "hit_3x": [False],
            "max_multiple": [2.0],
        })

        with pytest.raises(ValueError, match="Invalid period"):
            analytics.compute_period_metrics(truth_df, period="invalid")

    def test_write_caller_analytics(self):
        """Test writing caller analytics to Parquet."""
        analytics = CallerAnalytics()

        caller_df = pd.DataFrame({
            "caller_name": ["caller1", "caller2"],
            "total_alerts": [10, 20],
            "hit_2x_rate": [0.5, 0.6],
        })

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "caller_analytics.parquet"

            metadata = analytics.write_caller_analytics(caller_df, output_file)

            assert output_file.exists()
            assert metadata["row_count"] == 2
            assert "fingerprint" in metadata

            # Verify can read back
            read_df = pd.read_parquet(output_file)
            assert len(read_df) == 2


class TestComputeCallerAnalyticsFromTruth:
    """Tests for compute_caller_analytics_from_truth function."""

    def test_compute_caller_analytics_from_truth(self):
        """Test computing analytics from truth file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create truth file with all required columns
            truth_file = Path(tmpdir) / "truth.parquet"
            truth_df = pd.DataFrame({
                "caller_name": ["caller1", "caller2"],
                "hit_2x": [True, False],
                "hit_3x": [False, False],
                "hit_4x": [False, False],
                "hit_5x": [False, False],
                "hit_10x": [False, False],
                "max_multiple": [2.0, 1.5],
                "time_to_2x": [3600.0, None],
                "time_to_3x": [None, None],
                "max_drawdown": [-0.1, -0.2],
                "num_transitions": [1, 0],
            })
            truth_df.to_parquet(truth_file)

            output_file = Path(tmpdir) / "caller_analytics.parquet"

            metadata = compute_caller_analytics_from_truth(truth_file, output_file)

            assert output_file.exists()
            assert "fingerprint" in metadata
            assert metadata["row_count"] == 2

