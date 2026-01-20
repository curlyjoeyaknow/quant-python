"""Tests for Time Fence API."""

import pytest
from datetime import datetime, timezone

import pandas as pd

from features.time_fence import TimeFenceContext, TimeFenceError


class TestTimeFenceContext:
    """Tests for TimeFenceContext."""

    def test_initialization(self):
        """Test TimeFenceContext initialization."""
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)
        assert context.current_index == 5

    def test_current_row_access(self):
        """Test accessing current row."""
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)
        row = context.current_row
        assert row["close"] == 105

    def test_future_access_prevention(self):
        """Test that future data access raises TimeFenceError."""
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)

        # Accessing current or past should work
        _ = context.current_row
        _ = context.get_window(3)

        # Accessing future should raise error
        with pytest.raises(TimeFenceError):
            context._get_row(6)  # Future index

    def test_get_window(self):
        """Test getting rolling window."""
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)
        window = context.get_window(3)
        assert len(window) == 3
        assert window.iloc[-1]["close"] == 105  # Current row

    def test_get_window_with_features(self):
        """Test getting window with features."""
        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        features_df = pd.DataFrame({"sma_20": range(95, 105)})
        context = TimeFenceContext(candles_df, current_index=5, features_df=features_df)
        window = context.get_window(3)
        assert "close" in window.columns
        assert "sma_20" in window.columns

    def test_get_column(self):
        """Test getting column values."""
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)
        column = context.get_column("close")
        assert len(column) == 6  # Up to and including index 5
        assert column.iloc[-1] == 105

