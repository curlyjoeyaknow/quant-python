"""Tests for FeaturePlugins."""

import pytest
from datetime import datetime, timezone

import pandas as pd

from features.base import FeaturePluginRegistry
from features.plugins.sma import SMA
from features.plugins.ema import EMA
from features.plugins.rsi import RSI
from features.time_fence import TimeFenceContext


class TestSMA:
    """Tests for SMA plugin."""

    def test_sma_creation(self):
        """Test creating SMA plugin."""
        plugin = SMA(name="SMA", version="1.0.0", params={"window": 20})
        assert plugin.window == 20
        assert plugin.output_column == "sma_20"

    def test_sma_compute(self):
        """Test SMA computation."""
        plugin = SMA(name="SMA", version="1.0.0", params={"window": 5})
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        assert "sma_5" in result.columns
        assert len(result) == 1

    def test_sma_insufficient_data(self):
        """Test SMA with insufficient data."""
        plugin = SMA(name="SMA", version="1.0.0", params={"window": 20})
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        assert pd.isna(result["sma_20"].iloc[0])


class TestEMA:
    """Tests for EMA plugin."""

    def test_ema_creation(self):
        """Test creating EMA plugin."""
        plugin = EMA(name="EMA", version="1.0.0", params={"window": 20})
        assert plugin.window == 20

    def test_ema_compute(self):
        """Test EMA computation."""
        plugin = EMA(name="EMA", version="1.0.0", params={"window": 5})
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )
        context = TimeFenceContext(df, current_index=5)
        result = plugin.compute(context)
        assert "ema_5" in result.columns


class TestRSI:
    """Tests for RSI plugin."""

    def test_rsi_creation(self):
        """Test creating RSI plugin."""
        plugin = RSI(name="RSI", version="1.0.0", params={"window": 14})
        assert plugin.window == 14

    def test_rsi_compute(self):
        """Test RSI computation."""
        plugin = RSI(name="RSI", version="1.0.0", params={"window": 5})
        # Create price data with some variation
        prices = [100, 102, 101, 103, 105, 104, 106, 108, 107, 109]
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": prices,
            }
        )
        context = TimeFenceContext(df, current_index=6)
        result = plugin.compute(context)
        assert "rsi_5" in result.columns
        rsi_value = result["rsi_5"].iloc[0]
        assert 0 <= rsi_value <= 100  # RSI should be between 0 and 100


class TestFeaturePluginRegistry:
    """Tests for FeaturePluginRegistry."""

    def test_registry_list(self):
        """Test listing registered plugins."""
        plugins = FeaturePluginRegistry.list_plugins()
        assert "SMA" in plugins
        assert "EMA" in plugins
        assert "RSI" in plugins

    def test_registry_create(self):
        """Test creating plugin from registry."""
        plugin = FeaturePluginRegistry.create("SMA", version="1.0.0", params={"window": 20})
        assert isinstance(plugin, SMA)
        assert plugin.window == 20

