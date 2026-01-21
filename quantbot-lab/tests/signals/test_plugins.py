"""Tests for signal plugins."""

import pandas as pd
import pytest

from features.time_fence import TimeFenceContext
from signals.base import SignalType
from signals.plugins.breakout_above_high import BreakoutAboveHigh
from signals.plugins.cross_above_vwap import CrossAboveVWAP
from signals.plugins.rsi_oversold import RSIOversold


class TestCrossAboveVWAP:
    """Tests for CrossAboveVWAP plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = CrossAboveVWAP(name="Test", version="1.0.0")
        assert plugin.name == "Test"
        assert plugin.price_column == "close"
        assert plugin.vwap_column == "vwap_20"

    def test_plugin_with_params(self):
        """Test plugin with custom parameters."""
        plugin = CrossAboveVWAP(
            name="Test",
            version="1.0.0",
            params={"price_column": "high", "vwap_column": "vwap_50"},
        )
        assert plugin.price_column == "high"
        assert plugin.vwap_column == "vwap_50"

    def test_generate_crossover_signal(self):
        """Test generating crossover signal."""
        plugin = CrossAboveVWAP(name="Test", version="1.0.0")

        # Create test data with crossover
        candles_df = pd.DataFrame(
            {
                "close": [95.0, 98.0, 102.0],  # Crosses above 100
                "vwap_20": [100.0, 100.0, 100.0],
            },
            index=pd.date_range("2024-01-01", periods=3, freq="5min"),
        )

        # Test at index 2 (crossover occurs)
        context = TimeFenceContext(candles_df=candles_df, current_index=2, features_df=candles_df)
        signals = plugin.generate(context)

        assert len(signals) == 1
        assert signals[0].signal_type == SignalType.ENTER
        assert signals[0].params["reason"] == "price_crossed_above_vwap"

    def test_no_signal_before_crossover(self):
        """Test no signal before crossover."""
        plugin = CrossAboveVWAP(name="Test", version="1.0.0")

        candles_df = pd.DataFrame(
            {
                "close": [95.0, 98.0],
                "vwap_20": [100.0, 100.0],
            },
            index=pd.date_range("2024-01-01", periods=2, freq="5min"),
        )

        context = TimeFenceContext(candles_df=candles_df, current_index=1, features_df=candles_df)
        signals = plugin.generate(context)

        assert len(signals) == 0


class TestRSIOversold:
    """Tests for RSIOversold plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = RSIOversold(name="Test", version="1.0.0")
        assert plugin.name == "Test"
        assert plugin.rsi_column == "rsi_14"
        assert plugin.threshold == 30

    def test_plugin_with_params(self):
        """Test plugin with custom parameters."""
        plugin = RSIOversold(
            name="Test", version="1.0.0", params={"rsi_column": "rsi_20", "threshold": 25}
        )
        assert plugin.rsi_column == "rsi_20"
        assert plugin.threshold == 25

    def test_generate_oversold_signal(self):
        """Test generating oversold signal."""
        plugin = RSIOversold(name="Test", version="1.0.0", params={"threshold": 30})

        candles_df = pd.DataFrame(
            {
                "close": [100.0, 95.0, 90.0],
                "rsi_14": [40.0, 35.0, 25.0],  # Oversold at index 2
            },
            index=pd.date_range("2024-01-01", periods=3, freq="5min"),
        )

        context = TimeFenceContext(candles_df=candles_df, current_index=2, features_df=candles_df)
        signals = plugin.generate(context)

        assert len(signals) == 1
        assert signals[0].signal_type == SignalType.REENTER_ARM
        assert signals[0].params["reason"] == "rsi_oversold"
        assert signals[0].params["rsi"] == 25.0

    def test_no_signal_above_threshold(self):
        """Test no signal when RSI above threshold."""
        plugin = RSIOversold(name="Test", version="1.0.0")

        candles_df = pd.DataFrame(
            {"close": [100.0], "rsi_14": [50.0]},
            index=pd.date_range("2024-01-01", periods=1, freq="5min"),
        )

        context = TimeFenceContext(candles_df=candles_df, current_index=0, features_df=candles_df)
        signals = plugin.generate(context)

        assert len(signals) == 0

    def test_invalid_threshold(self):
        """Test invalid threshold raises error."""
        with pytest.raises(ValueError, match="threshold must be between"):
            RSIOversold(name="Test", version="1.0.0", params={"threshold": 150})


class TestBreakoutAboveHigh:
    """Tests for BreakoutAboveHigh plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = BreakoutAboveHigh(name="Test", version="1.0.0")
        assert plugin.name == "Test"
        assert plugin.lookback == 20
        assert plugin.high_column == "high"

    def test_plugin_with_params(self):
        """Test plugin with custom parameters."""
        plugin = BreakoutAboveHigh(
            name="Test", version="1.0.0", params={"lookback": 10, "high_column": "close"}
        )
        assert plugin.lookback == 10
        assert plugin.high_column == "close"

    def test_generate_breakout_signal(self):
        """Test generating breakout signal."""
        plugin = BreakoutAboveHigh(name="Test", version="1.0.0", params={"lookback": 5})

        # Create test data with breakout
        highs = [100.0, 102.0, 101.0, 103.0, 102.0, 110.0]  # Breakout at index 5
        candles_df = pd.DataFrame(
            {"high": highs, "close": highs},
            index=pd.date_range("2024-01-01", periods=6, freq="5min"),
        )

        context = TimeFenceContext(candles_df=candles_df, current_index=5, features_df=candles_df)
        signals = plugin.generate(context)

        assert len(signals) == 1
        assert signals[0].signal_type == SignalType.ENTER
        assert signals[0].params["reason"] == "breakout_above_prior_high"
        assert signals[0].params["current_high"] == 110.0

    def test_no_signal_no_breakout(self):
        """Test no signal when no breakout."""
        plugin = BreakoutAboveHigh(name="Test", version="1.0.0", params={"lookback": 5})

        highs = [100.0, 102.0, 101.0, 103.0, 102.0, 102.0]  # No breakout
        candles_df = pd.DataFrame(
            {"high": highs, "close": highs},
            index=pd.date_range("2024-01-01", periods=6, freq="5min"),
        )

        context = TimeFenceContext(candles_df=candles_df, current_index=5, features_df=candles_df)
        signals = plugin.generate(context)

        assert len(signals) == 0

    def test_insufficient_data(self):
        """Test no signal with insufficient data."""
        plugin = BreakoutAboveHigh(name="Test", version="1.0.0", params={"lookback": 20})

        candles_df = pd.DataFrame(
            {"high": [100.0, 102.0], "close": [100.0, 102.0]},
            index=pd.date_range("2024-01-01", periods=2, freq="5min"),
        )

        context = TimeFenceContext(candles_df=candles_df, current_index=1, features_df=candles_df)
        signals = plugin.generate(context)

        assert len(signals) == 0

