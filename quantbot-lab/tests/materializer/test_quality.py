"""Tests for data quality validation."""

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from materializer.quality import DataQualityValidator


class TestDataQualityValidator:
    """Tests for DataQualityValidator."""

    def test_initialization(self):
        """Test validator initialization."""
        validator = DataQualityValidator(coverage_threshold=0.90)
        assert validator.coverage_threshold == 0.90

    def test_validate_date_range_valid(self):
        """Test validating valid date range."""
        validator = DataQualityValidator()
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 31, tzinfo=timezone.utc)
        is_valid, error = validator.validate_date_range(start, end)
        assert is_valid is True
        assert error is None

    def test_validate_date_range_invalid_start_after_end(self):
        """Test validating invalid date range (start after end)."""
        validator = DataQualityValidator()
        start = datetime(2024, 1, 31, tzinfo=timezone.utc)
        end = datetime(2024, 1, 1, tzinfo=timezone.utc)
        is_valid, error = validator.validate_date_range(start, end)
        assert is_valid is False
        assert "must be <" in error

    def test_validate_date_range_naive_timestamps(self):
        """Test validating date range with naive timestamps."""
        validator = DataQualityValidator()
        start = datetime(2024, 1, 1)  # No timezone
        end = datetime(2024, 1, 31)  # No timezone
        is_valid, error = validator.validate_date_range(start, end)
        assert is_valid is False
        assert "timezone-aware" in error

    def test_validate_date_range_future_end(self):
        """Test validating date range with future end timestamp."""
        validator = DataQualityValidator()
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2100, 1, 1, tzinfo=timezone.utc)  # Far future
        is_valid, error = validator.validate_date_range(start, end)
        assert is_valid is False
        assert "cannot be in the future" in error

    def test_validate_date_range_too_large(self):
        """Test validating date range that's too large."""
        validator = DataQualityValidator()
        start = datetime(2020, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 1, tzinfo=timezone.utc)  # 6 years
        is_valid, error = validator.validate_date_range(start, end)
        assert is_valid is False
        assert "exceeds maximum" in error

    def test_check_coverage_empty_dataframe(self):
        """Test checking coverage for empty DataFrame."""
        validator = DataQualityValidator()
        df = pd.DataFrame(columns=["timestamp"])
        result = validator.check_coverage(df, "timestamp", timedelta(minutes=5))
        assert result["coverage_percentage"] == 0.0
        assert result["total_expected"] == 0
        assert result["total_actual"] == 0

    def test_check_coverage_single_series(self):
        """Test checking coverage for single time series."""
        validator = DataQualityValidator()
        timestamps = pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc)
        df = pd.DataFrame({"timestamp": timestamps, "value": range(10)})
        result = validator.check_coverage(df, "timestamp", timedelta(minutes=5))
        assert result["coverage_percentage"] > 0
        assert result["total_actual"] == 10

    def test_check_coverage_with_mint(self):
        """Test checking coverage with mint column."""
        validator = DataQualityValidator()
        timestamps = pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc)
        df = pd.DataFrame(
            {
                "timestamp": timestamps.tolist() * 2,
                "mint": ["token1"] * 10 + ["token2"] * 10,
                "value": range(20),
            }
        )
        result = validator.check_coverage(df, "timestamp", timedelta(minutes=5), mint_col="mint")
        assert isinstance(result, dict)
        assert "token1" in result
        assert "token2" in result

    def test_check_coverage_detects_duplicates(self):
        """Test that coverage check detects duplicates."""
        validator = DataQualityValidator()
        timestamps = pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc)
        # Add duplicate
        timestamps = timestamps.tolist() + [timestamps[0]]
        df = pd.DataFrame({"timestamp": timestamps, "value": range(11)})
        result = validator.check_coverage(df, "timestamp", timedelta(minutes=5))
        assert result["duplicates"] > 0

    def test_check_coverage_detects_gaps(self):
        """Test that coverage check detects gaps."""
        validator = DataQualityValidator()
        timestamps = pd.date_range("2024-01-01", periods=5, freq="5min", tz=timezone.utc)
        # Create gap by skipping one timestamp
        timestamps = [timestamps[0], timestamps[1], timestamps[3], timestamps[4]]
        df = pd.DataFrame({"timestamp": timestamps, "value": range(4)})
        result = validator.check_coverage(df, "timestamp", timedelta(minutes=5))
        assert len(result["gaps"]) > 0

    def test_validate_coverage_threshold_pass(self):
        """Test validating coverage threshold that passes."""
        validator = DataQualityValidator(coverage_threshold=0.90)
        is_valid, warning = validator.validate_coverage_threshold(95.0)
        assert is_valid is True
        assert warning is None

    def test_validate_coverage_threshold_fail(self):
        """Test validating coverage threshold that fails."""
        validator = DataQualityValidator(coverage_threshold=0.90)
        is_valid, warning = validator.validate_coverage_threshold(85.0, fail_on_threshold=True)
        assert is_valid is False
        assert warning is not None
        assert "below threshold" in warning

    def test_validate_coverage_threshold_warning_only(self):
        """Test validating coverage threshold with warning only."""
        validator = DataQualityValidator(coverage_threshold=0.90)
        is_valid, warning = validator.validate_coverage_threshold(85.0, fail_on_threshold=False)
        assert is_valid is True  # Doesn't fail, just warns
        assert warning is not None

    def test_log_quality_metrics(self):
        """Test logging quality metrics."""
        validator = DataQualityValidator()
        metrics = {
            "coverage_percentage": 95.5,
            "total_expected": 100,
            "total_actual": 95,
            "duplicates": 2,
            "gaps": [{"start": "2024-01-01", "end": "2024-01-02"}],
        }
        # Should not raise
        validator.log_quality_metrics(metrics, "test_artifact")

    def test_log_quality_metrics_with_gaps(self):
        """Test logging quality metrics with gaps."""
        validator = DataQualityValidator()
        metrics = {
            "coverage_percentage": 80.0,
            "total_expected": 100,
            "total_actual": 80,
            "duplicates": 0,
            "gaps": [
                {"start": "2024-01-01T00:00:00", "end": "2024-01-01T01:00:00"},
                {"start": "2024-01-02T00:00:00", "end": "2024-01-02T02:00:00"},
            ],
        }
        # Should not raise
        validator.log_quality_metrics(metrics, "test_artifact")

