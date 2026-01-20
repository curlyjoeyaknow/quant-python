"""Tests for FeaturePipelineExecutor."""

import pytest
from datetime import datetime, timezone

import pandas as pd

from contracts.schemas import PluginConfig
from features.base import FeaturePluginRegistry
from features.executor import FeaturePipelineExecutor
from features.plugins.sma import SMA
from features.plugins.ema import EMA


class TestFeaturePipelineExecutor:
    """Tests for FeaturePipelineExecutor."""

    def test_load_plugins(self):
        """Test loading plugins from configuration."""
        executor = FeaturePipelineExecutor()
        configs = [
            PluginConfig(plugin="SMA", params={"window": 20}),
            PluginConfig(plugin="EMA", params={"window": 10}),
        ]
        executor.load_plugins(configs)
        assert len(executor._plugins) == 2

    def test_execute_pipeline(self):
        """Test executing feature pipeline."""
        executor = FeaturePipelineExecutor()
        configs = [
            PluginConfig(plugin="SMA", params={"window": 5}),
        ]
        executor.load_plugins(configs)

        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )

        result_df = executor.execute(candles_df)

        assert "sma_5" in result_df.columns
        assert len(result_df) == 10

    def test_execute_multiple_plugins(self):
        """Test executing multiple plugins in order."""
        executor = FeaturePipelineExecutor()
        configs = [
            PluginConfig(plugin="SMA", params={"window": 5, "output_column": "sma5"}),
            PluginConfig(plugin="EMA", params={"window": 3, "output_column": "ema3"}),
        ]
        executor.load_plugins(configs)

        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )

        result_df = executor.execute(candles_df)

        assert "sma5" in result_df.columns
        assert "ema3" in result_df.columns
        assert len(result_df) == 10

    def test_immutability_enforcement(self):
        """Test that immutability is enforced."""
        executor = FeaturePipelineExecutor()

        # Create a plugin that tries to mutate existing column
        class MutatingPlugin(SMA):
            def compute(self, context):
                result = super().compute(context)
                # Try to mutate 'close' column
                result["close"] = [999]  # This should be caught
                return result

        # Register mutating plugin
        FeaturePluginRegistry.register("MutatingSMA", MutatingPlugin)

        try:
            configs = [PluginConfig(plugin="MutatingSMA", params={"window": 5})]
            executor.load_plugins(configs)

            candles_df = pd.DataFrame(
                {
                    "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                    "close": range(100, 110),
                }
            )

            # Should raise error due to immutability violation
            with pytest.raises(ValueError, match="mutate"):
                executor.execute(candles_df)
        finally:
            # Clean up
            if "MutatingSMA" in FeaturePluginRegistry._registry:
                del FeaturePluginRegistry._registry["MutatingSMA"]

