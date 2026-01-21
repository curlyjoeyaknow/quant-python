"""Comprehensive tests for all feature plugins."""

import pytest
from datetime import datetime, timezone
import pandas as pd

from features.base import FeaturePluginRegistry
from features.plugins.macd import MACD
from features.plugins.drawdown import DrawdownFromPeak
from features.plugins.rolling_volume import RollingVolume
from features.time_fence import TimeFenceContext


class TestMACD:
    """Tests for MACD plugin."""

    def test_macd_creation(self):
        """Test creating MACD plugin."""
        plugin = MACD(name="MACD", version="1.0.0", params={"fast_period": 12, "slow_period": 26, "signal_period": 9})
        assert plugin.fast_period == 12
        assert plugin.slow_period == 26
        assert plugin.signal_period == 9
        assert plugin.column == "close"

    def test_macd_creation_defaults(self):
        """Test creating MACD plugin with defaults."""
        plugin = MACD()
        assert plugin.fast_period == 12
        assert plugin.slow_period == 26
        assert plugin.signal_period == 9

    def test_macd_validation_fast_greater_slow(self):
        """Test MACD validation rejects fast >= slow."""
        with pytest.raises(ValueError, match="fast_period.*must be < slow_period"):
            MACD(params={"fast_period": 26, "slow_period": 12})

    def test_macd_validation_zero_periods(self):
        """Test MACD validation rejects zero periods."""
        with pytest.raises(ValueError, match="must be > 0"):
            MACD(params={"fast_period": 0, "slow_period": 26})

    def test_macd_compute_insufficient_data(self):
        """Test MACD with insufficient data."""
        plugin = MACD(params={"slow_period": 30})
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
            "close": range(100, 110),
        })
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        
        assert "macd" in result.columns
        assert "macd_signal" in result.columns
        assert "macd_histogram" in result.columns
        assert pd.isna(result["macd"].iloc[0])

    def test_macd_compute_sufficient_data(self):
        """Test MACD with sufficient data."""
        plugin = MACD(params={"fast_period": 5, "slow_period": 10, "signal_period": 3})
        prices = [100 + i * 0.5 for i in range(20)]
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=20, freq="5min", tz=timezone.utc),
            "close": prices,
        })
        context = TimeFenceContext(df, current_index=15)
        result = plugin.compute(context)
        
        assert "macd" in result.columns
        assert "macd_signal" in result.columns
        assert "macd_histogram" in result.columns
        assert not pd.isna(result["macd"].iloc[0])

    def test_macd_get_output_columns(self):
        """Test MACD get_output_columns."""
        plugin = MACD()
        columns = plugin.get_output_columns()
        assert "macd" in columns
        assert "macd_signal" in columns
        assert "macd_histogram" in columns


class TestDrawdownFromPeak:
    """Tests for DrawdownFromPeak plugin."""

    def test_drawdown_creation(self):
        """Test creating DrawdownFromPeak plugin."""
        plugin = DrawdownFromPeak(name="Drawdown", version="1.0.0", params={"lookback": 20})
        assert plugin.lookback == 20
        assert plugin.column == "close"
        assert plugin.output_column == "drawdown_from_peak"

    def test_drawdown_creation_defaults(self):
        """Test creating DrawdownFromPeak plugin with defaults."""
        plugin = DrawdownFromPeak()
        assert plugin.lookback is None
        assert plugin.column == "close"

    def test_drawdown_validation_zero_lookback(self):
        """Test DrawdownFromPeak validation rejects zero lookback."""
        with pytest.raises(ValueError, match="lookback must be > 0"):
            DrawdownFromPeak(params={"lookback": 0})

    def test_drawdown_compute_all_history(self):
        """Test drawdown with all history."""
        plugin = DrawdownFromPeak(params={"lookback": None})
        # Create price data with a peak and then decline
        prices = [100, 110, 105, 120, 115, 100]  # Peak at 120, then decline to 100
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=len(prices), freq="5min", tz=timezone.utc),
            "close": prices,
        })
        context = TimeFenceContext(df, current_index=len(prices) - 1)
        result = plugin.compute(context)
        
        assert plugin.output_column in result.columns
        drawdown = result[plugin.output_column].iloc[0]
        # Should be negative (current price below peak)
        assert drawdown < 0

    def test_drawdown_compute_with_lookback(self):
        """Test drawdown with lookback window."""
        plugin = DrawdownFromPeak(params={"lookback": 3})
        prices = [100, 110, 120, 115, 100]
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=len(prices), freq="5min", tz=timezone.utc),
            "close": prices,
        })
        context = TimeFenceContext(df, current_index=4)
        result = plugin.compute(context)
        
        assert plugin.output_column in result.columns
        assert not pd.isna(result[plugin.output_column].iloc[0])

    def test_drawdown_compute_empty_history(self):
        """Test drawdown with empty history."""
        plugin = DrawdownFromPeak()
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=1, freq="5min", tz=timezone.utc),
            "close": [100],
        })
        context = TimeFenceContext(df, current_index=0)
        result = plugin.compute(context)
        
        assert plugin.output_column in result.columns
        # Single data point should have 0 drawdown
        assert result[plugin.output_column].iloc[0] == 0.0

    def test_drawdown_get_output_columns(self):
        """Test DrawdownFromPeak get_output_columns."""
        plugin = DrawdownFromPeak()
        columns = plugin.get_output_columns()
        assert "drawdown_from_peak" in columns


class TestRollingVolume:
    """Tests for RollingVolume plugin."""

    def test_rolling_volume_creation(self):
        """Test creating RollingVolume plugin."""
        plugin = RollingVolume(name="RollingVolume", version="1.0.0", params={"window": 20})
        assert plugin.window == 20
        assert plugin.volume_column == "volume"
        assert plugin.output_column == "rolling_volume_sum_20"  # Default stat is "sum"

    def test_rolling_volume_creation_defaults(self):
        """Test creating RollingVolume plugin with defaults."""
        plugin = RollingVolume()
        assert plugin.window == 20

    def test_rolling_volume_validation_zero_window(self):
        """Test RollingVolume validation rejects zero window."""
        with pytest.raises(ValueError, match="window must be > 0"):
            RollingVolume(params={"window": 0})

    def test_rolling_volume_compute_insufficient_data(self):
        """Test RollingVolume with insufficient data."""
        plugin = RollingVolume(params={"window": 20})
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
            "volume": [1000] * 10,
        })
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        
        assert plugin.output_column in result.columns
        # With insufficient data, should return NA
        assert pd.isna(result[plugin.output_column].iloc[0])

    def test_rolling_volume_compute_sufficient_data(self):
        """Test RollingVolume with sufficient data."""
        plugin = RollingVolume(params={"window": 5, "stat": "mean"})  # Use mean stat
        volumes = [1000 + i * 100 for i in range(10)]
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
            "volume": volumes,
        })
        context = TimeFenceContext(df, current_index=7)
        result = plugin.compute(context)
        
        assert plugin.output_column in result.columns
        rolling_vol = result[plugin.output_column].iloc[0]
        # Should be average of last 5 volumes
        expected = sum(volumes[3:8]) / 5
        assert abs(rolling_vol - expected) < 0.01

    def test_rolling_volume_get_output_columns(self):
        """Test RollingVolume get_output_columns."""
        plugin = RollingVolume(params={"window": 20})
        columns = plugin.get_output_columns()
        assert "rolling_volume_sum_20" in columns  # Default stat is "sum"


class TestFeaturePluginRegistry:
    """Tests for feature plugin registry."""

    def test_registry_has_macd(self):
        """Test MACD is registered."""
        assert "MACD" in FeaturePluginRegistry._registry

    def test_registry_has_drawdown(self):
        """Test DrawdownFromPeak is registered."""
        assert "DrawdownFromPeak" in FeaturePluginRegistry._registry

    def test_registry_has_rolling_volume(self):
        """Test RollingVolume is registered."""
        assert "RollingVolume" in FeaturePluginRegistry._registry

    def test_create_macd_from_registry(self):
        """Test creating MACD from registry."""
        plugin = FeaturePluginRegistry.create("MACD", version="1.0.0", params={"fast_period": 12})
        assert isinstance(plugin, MACD)
        assert plugin.fast_period == 12

    def test_create_drawdown_from_registry(self):
        """Test creating DrawdownFromPeak from registry."""
        plugin = FeaturePluginRegistry.create("DrawdownFromPeak", version="1.0.0", params={})
        assert isinstance(plugin, DrawdownFromPeak)

    def test_create_rolling_volume_from_registry(self):
        """Test creating RollingVolume from registry."""
        plugin = FeaturePluginRegistry.create("RollingVolume", version="1.0.0", params={"window": 30})
        assert isinstance(plugin, RollingVolume)
        assert plugin.window == 30

