"""Comprehensive tests for FeaturePipelineExecutor."""

import tempfile
from pathlib import Path

import pytest
from datetime import datetime, timezone

import pandas as pd

from contracts.schemas import PluginConfig
from features.base import FeaturePluginRegistry
from features.executor import FeaturePipelineExecutor
from features.plugins.sma import SMA
from features.plugins.ema import EMA
from features.time_fence import TimeFenceError


class TestFeaturePipelineExecutorComprehensive:
    """Comprehensive tests for FeaturePipelineExecutor."""

    def test_execute_empty_candles(self):
        """Test executing pipeline with empty candles."""
        executor = FeaturePipelineExecutor()
        configs = [PluginConfig(plugin="SMA", params={"window": 5})]
        executor.load_plugins(configs)

        empty_df = pd.DataFrame()
        result = executor.execute(empty_df)
        assert result.empty

    def test_execute_with_existing_features(self):
        """Test executing pipeline with existing features DataFrame."""
        executor = FeaturePipelineExecutor()
        configs = [PluginConfig(plugin="SMA", params={"window": 5})]
        executor.load_plugins(configs)

        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )

        features_df = pd.DataFrame({"existing_feature": range(10)})
        result = executor.execute(candles_df, features_df=features_df)

        assert "existing_feature" in result.columns
        assert "sma_5" in result.columns

    def test_execute_plugin_error_handling(self):
        """Test error handling when plugin fails."""
        executor = FeaturePipelineExecutor()

        # Create a plugin that raises an error
        class FailingPlugin(SMA):
            def compute(self, context):
                raise ValueError("Plugin error")

        FeaturePluginRegistry.register("FailingSMA", FailingPlugin)

        try:
            configs = [PluginConfig(plugin="FailingSMA", params={"window": 5})]
            executor.load_plugins(configs)

            candles_df = pd.DataFrame(
                {
                    "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                    "close": range(100, 110),
                }
            )

            with pytest.raises(ValueError, match="failed at row"):
                executor.execute(candles_df)
        finally:
            if "FailingSMA" in FeaturePluginRegistry._registry:
                del FeaturePluginRegistry._registry["FailingSMA"]

    def test_execute_time_fence_error(self):
        """Test error handling when Time Fence API is violated."""
        executor = FeaturePipelineExecutor()

        # Create a plugin that violates Time Fence by accessing beyond current index
        class TimeFenceViolatingPlugin(SMA):
            def compute(self, context):
                # Try to access future data by manipulating current_index
                # This is a bit contrived, but we'll use get_column which might access future
                try:
                    # Access column that doesn't exist to trigger error
                    context.get_column("future_column")
                except Exception:
                    pass
                # Actually violate by trying to get window that extends past current
                # We'll just raise TimeFenceError directly
                from features.time_fence import TimeFenceError
                raise TimeFenceError("Test violation")

        FeaturePluginRegistry.register("TimeFenceViolator", TimeFenceViolatingPlugin)

        try:
            configs = [PluginConfig(plugin="TimeFenceViolator", params={"window": 5})]
            executor.load_plugins(configs)

            candles_df = pd.DataFrame(
                {
                    "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                    "close": range(100, 110),
                }
            )

            with pytest.raises(ValueError, match="violated Time Fence API|failed at row"):
                executor.execute(candles_df)
        finally:
            if "TimeFenceViolator" in FeaturePluginRegistry._registry:
                del FeaturePluginRegistry._registry["TimeFenceViolator"]

    def test_execute_plugin_wrong_return_type(self):
        """Test error handling when plugin returns wrong type."""
        executor = FeaturePipelineExecutor()

        class WrongTypePlugin(SMA):
            def compute(self, context):
                return "not a DataFrame"  # Wrong type

        FeaturePluginRegistry.register("WrongType", WrongTypePlugin)

        try:
            configs = [PluginConfig(plugin="WrongType", params={"window": 5})]
            executor.load_plugins(configs)

            candles_df = pd.DataFrame(
                {
                    "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                    "close": range(100, 110),
                }
            )

            with pytest.raises(ValueError, match="expected DataFrame"):
                executor.execute(candles_df)
        finally:
            if "WrongType" in FeaturePluginRegistry._registry:
                del FeaturePluginRegistry._registry["WrongType"]

    def test_execute_plugin_missing_column(self):
        """Test error handling when plugin doesn't produce expected column."""
        executor = FeaturePipelineExecutor()

        class MissingColumnPlugin(SMA):
            def compute(self, context):
                # Return DataFrame but without expected column
                return pd.DataFrame({"wrong_column": [1]}, index=[context.current_index])

        FeaturePluginRegistry.register("MissingColumn", MissingColumnPlugin)

        try:
            configs = [PluginConfig(plugin="MissingColumn", params={"window": 5})]
            executor.load_plugins(configs)

            candles_df = pd.DataFrame(
                {
                    "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                    "close": range(100, 110),
                }
            )

            with pytest.raises(ValueError, match="did not produce expected column"):
                executor.execute(candles_df)
        finally:
            if "MissingColumn" in FeaturePluginRegistry._registry:
                del FeaturePluginRegistry._registry["MissingColumn"]

    def test_execute_undeclared_column_warning(self):
        """Test that undeclared columns trigger warning but fail final immutability check."""
        executor = FeaturePipelineExecutor()

        class ExtraColumnPlugin(SMA):
            def compute(self, context):
                result = super().compute(context)
                # Add undeclared column - need to ensure it's a DataFrame with proper index
                result = result.copy()
                # Add column properly
                extra_values = [999] * len(result)
                result["extra_column"] = extra_values
                return result

            def get_output_columns(self):
                return ["sma_5"]  # Doesn't include extra_column

        FeaturePluginRegistry.register("ExtraColumn", ExtraColumnPlugin)

        try:
            configs = [PluginConfig(plugin="ExtraColumn", params={"window": 5})]
            executor.load_plugins(configs)

            candles_df = pd.DataFrame(
                {
                    "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                    "close": range(100, 110),
                }
            )

            # Should fail final immutability check because extra_column is not declared
            with pytest.raises(ValueError, match="Detected column mutations"):
                executor.execute(candles_df)
        finally:
            if "ExtraColumn" in FeaturePluginRegistry._registry:
                del FeaturePluginRegistry._registry["ExtraColumn"]

    def test_execute_immutability_check_disabled(self):
        """Test executing with immutability check disabled."""
        executor = FeaturePipelineExecutor()
        configs = [PluginConfig(plugin="SMA", params={"window": 5})]
        executor.load_plugins(configs)

        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
            }
        )

        result = executor.execute(candles_df, validate_immutability=False)
        assert "sma_5" in result.columns

    def test_write_features(self):
        """Test writing features to Parquet file."""
        executor = FeaturePipelineExecutor()
        features_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
                "sma_5": range(100, 110),
            }
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "features.parquet"
            result = executor.write_features(features_df, output_file, schema_version="1.0")

            assert result["file_path"] == str(output_file)
            assert "fingerprint" in result
            assert result["row_count"] == 10
            assert result["column_count"] == 3
            assert result["schema_version"] == "1.0"
            assert output_file.exists()

    def test_get_plugin_metadata(self):
        """Test getting plugin metadata."""
        executor = FeaturePipelineExecutor()
        configs = [
            PluginConfig(plugin="SMA", params={"window": 20}),
            PluginConfig(plugin="EMA", params={"window": 10}),
        ]
        executor.load_plugins(configs)

        metadata = executor.get_plugin_metadata()
        assert len(metadata) == 2
        assert metadata[0]["name"] == "SMA"
        assert metadata[1]["name"] == "EMA"

    def test_load_plugins_error_handling(self):
        """Test error handling when loading plugins fails."""
        executor = FeaturePipelineExecutor()

        with pytest.raises(ValueError, match="Failed to load plugin"):
            executor.load_plugins([PluginConfig(plugin="NonExistentPlugin", params={})])

    def test_final_immutability_check(self):
        """Test final immutability check detects mutations."""
        executor = FeaturePipelineExecutor()

        # Create a plugin that tries to mutate existing column
        class MutatingPlugin(SMA):
            def compute(self, context):
                # Return DataFrame with existing column name
                return pd.DataFrame({"close": [999]}, index=[context.current_index])

            def get_output_columns(self):
                return ["close"]  # Try to output existing column name

        FeaturePluginRegistry.register("MutatingFinal", MutatingPlugin)

        try:
            configs = [PluginConfig(plugin="MutatingFinal", params={"window": 5})]
            executor.load_plugins(configs)

            candles_df = pd.DataFrame(
                {
                    "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                    "close": range(100, 110),
                }
            )

            # Should detect mutation when trying to add column that already exists
            with pytest.raises(ValueError, match="mutate existing column|mutations"):
                executor.execute(candles_df)
        finally:
            if "MutatingFinal" in FeaturePluginRegistry._registry:
                del FeaturePluginRegistry._registry["MutatingFinal"]

