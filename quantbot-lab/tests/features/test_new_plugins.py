"""Tests for new FeaturePlugins (MACD, VWAP, etc.)."""

import pytest
from datetime import datetime, timezone

import pandas as pd

from features.base import FeaturePluginRegistry
from features.plugins.drawdown import DrawdownFromPeak
from features.plugins.macd import MACD
from features.plugins.rolling_volume import RollingVolume
from features.plugins.volatility import Volatility
from features.plugins.vwap import VWAP
from features.time_fence import TimeFenceContext


class TestMACD:
    """Tests for MACD plugin."""

    def test_macd_creation(self):
        """Test creating MACD plugin."""
        plugin = MACD(name="MACD", version="1.0.0", params={"fast_period": 12, "slow_period": 26})
        assert plugin.fast_period == 12
        assert plugin.slow_period == 26

    def test_macd_compute(self):
        """Test MACD computation."""
        plugin = MACD(name="MACD", version="1.0.0", params={"fast_period": 5, "slow_period": 10})
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=30, freq="5min", tz=timezone.utc),
                "close": range(100, 130),
            }
        )
        context = TimeFenceContext(df, current_index=20)
        result = plugin.compute(context)
        assert "macd" in result.columns
        assert "macd_signal" in result.columns
        assert "macd_histogram" in result.columns


class TestVWAP:
    """Tests for VWAP plugin."""

    def test_vwap_creation(self):
        """Test creating VWAP plugin."""
        plugin = VWAP(name="VWAP", version="1.0.0", params={"window": 20})
        assert plugin.window == 20

    def test_vwap_compute(self):
        """Test VWAP computation."""
        plugin = VWAP(name="VWAP", version="1.0.0", params={"window": 5})
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
                "volume": [1000] * 10,
            }
        )
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        assert "vwap_5" in result.columns


class TestDrawdownFromPeak:
    """Tests for DrawdownFromPeak plugin."""

    def test_drawdown_creation(self):
        """Test creating DrawdownFromPeak plugin."""
        plugin = DrawdownFromPeak(name="Drawdown", version="1.0.0")
        assert plugin.column == "close"

    def test_drawdown_compute(self):
        """Test drawdown computation."""
        plugin = DrawdownFromPeak(name="Drawdown", version="1.0.0")
        # Create data with a peak and drawdown
        prices = [100, 105, 110, 108, 102, 98]
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=len(prices), freq="5min", tz=timezone.utc),
                "close": prices,
            }
        )
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        assert "drawdown_from_peak" in result.columns
        # Drawdown should be negative after peak
        assert result["drawdown_from_peak"].iloc[0] <= 0


class TestVolatility:
    """Tests for Volatility plugin."""

    def test_volatility_creation(self):
        """Test creating Volatility plugin."""
        plugin = Volatility(name="Volatility", version="1.0.0", params={"window": 20})
        assert plugin.window == 20

    def test_volatility_compute(self):
        """Test volatility computation."""
        plugin = Volatility(name="Volatility", version="1.0.0", params={"window": 5})
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": [100, 102, 101, 103, 105, 104, 106, 108, 107, 109],
            }
        )
        context = TimeFenceContext(df, current_index=6)
        result = plugin.compute(context)
        assert "volatility_5" in result.columns


class TestRollingVolume:
    """Tests for RollingVolume plugin."""

    def test_rolling_volume_creation(self):
        """Test creating RollingVolume plugin."""
        plugin = RollingVolume(name="RollingVolume", version="1.0.0", params={"window": 20, "stat": "sum"})
        assert plugin.window == 20
        assert plugin.stat == "sum"

    def test_rolling_volume_compute(self):
        """Test rolling volume computation."""
        plugin = RollingVolume(name="RollingVolume", version="1.0.0", params={"window": 5, "stat": "sum"})
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "volume": [1000] * 10,
            }
        )
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        assert "rolling_volume_sum_5" in result.columns
        assert result["rolling_volume_sum_5"].iloc[0] == 5000  # 5 * 1000


class TestPluginRegistry:
    """Tests for plugin registry with new plugins."""

    def test_registry_has_all_plugins(self):
        """Test that all plugins are registered."""
        plugins = FeaturePluginRegistry.list_plugins()
        assert "MACD" in plugins
        assert "VWAP" in plugins
        assert "RollingVolume" in plugins
        assert "DrawdownFromPeak" in plugins
        assert "Volatility" in plugins

    def test_registry_create_new_plugins(self):
        """Test creating new plugins from registry."""
        macd = FeaturePluginRegistry.create("MACD", version="1.0.0", params={"fast_period": 12})
        assert isinstance(macd, MACD)

        vwap = FeaturePluginRegistry.create("VWAP", version="1.0.0", params={"window": 20})
        assert isinstance(vwap, VWAP)

