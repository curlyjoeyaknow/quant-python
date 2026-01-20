"""Tests for path metrics computation."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from features.paths import PathMetricsComputer


class TestPathMetricsComputer:
    """Tests for PathMetricsComputer."""

    def test_compute_drawdown_paths(self):
        """Test drawdown paths computation."""
        computer = PathMetricsComputer()

        # Create test data with a peak and drawdown
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": [100, 105, 110, 108, 102, 98, 95, 97, 99, 101],  # Peak at 110, drawdown to 95
            }
        )

        result = computer.compute_drawdown_paths(df)

        assert "drawdown" in result.columns
        assert len(result) == 10
        # Drawdown should be negative after peak
        assert result["drawdown"].iloc[-1] < 0

    def test_compute_volatility_paths(self):
        """Test volatility paths computation."""
        computer = PathMetricsComputer()

        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=30, freq="5min", tz=timezone.utc),
                "close": range(100, 130),
            }
        )

        result = computer.compute_volatility_paths(df, window=10)

        assert "volatility" in result.columns
        assert "volatility_regime" in result.columns
        assert len(result) == 30

    def test_compute_price_paths(self):
        """Test price paths computation."""
        computer = PathMetricsComputer()

        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )

        result = computer.compute_price_paths(df)

        assert "returns" in result.columns
        assert "price_change" in result.columns
        assert "cumulative_returns" in result.columns
        assert len(result) == 10

    def test_compute_all_paths(self):
        """Test computing all path metrics."""
        computer = PathMetricsComputer()

        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=30, freq="5min", tz=timezone.utc),
                "close": range(100, 130),
                "volume": [1000] * 30,
            }
        )

        result = computer.compute_all_paths(df)

        assert len(result) == 30
        assert "drawdown" in result.columns or "volatility" in result.columns

    def test_write_paths(self):
        """Test writing paths to Parquet."""
        computer = PathMetricsComputer()

        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "drawdown": [-0.05] * 10,
                "volatility": [0.02] * 10,
            }
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "paths.parquet"
            result = computer.write_paths(df, output_file)

            assert "file_path" in result
            assert "fingerprint" in result
            assert output_file.exists()

