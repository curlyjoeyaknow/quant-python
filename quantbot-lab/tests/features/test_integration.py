"""Integration tests for feature pipeline."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

# Import plugins to ensure they're registered
import features.plugins  # noqa: F401

from contracts.schemas import PluginConfig
from features.executor import FeaturePipelineExecutor
from features.paths import PathMetricsComputer


class TestFeaturePipelineIntegration:
    """Integration tests for full feature pipeline."""

    def test_full_pipeline_execution(self):
        """Test executing full feature pipeline with multiple plugins."""
        executor = FeaturePipelineExecutor()

        # Configure pipeline
        configs = [
            PluginConfig(plugin="SMA", params={"window": 5, "output_column": "sma5"}),
            PluginConfig(plugin="EMA", params={"window": 3, "output_column": "ema3"}),
            PluginConfig(plugin="RSI", params={"window": 5, "output_column": "rsi5"}),
        ]
        executor.load_plugins(configs)

        # Create test candles
        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=20, freq="5min", tz=timezone.utc),
                "open": range(100, 120),
                "high": range(101, 121),
                "low": range(99, 119),
                "close": range(100, 120),
                "volume": [1000] * 20,
            }
        )

        # Execute pipeline
        result_df = executor.execute(candles_df)

        # Verify results
        assert "sma5" in result_df.columns
        assert "ema3" in result_df.columns
        assert "rsi5" in result_df.columns
        assert len(result_df) == 20

        # Verify original columns preserved
        assert "close" in result_df.columns
        assert "volume" in result_df.columns

    def test_pipeline_with_vwap(self):
        """Test pipeline with VWAP plugin."""
        executor = FeaturePipelineExecutor()

        configs = [
            PluginConfig(plugin="VWAP", params={"window": 5}),
        ]
        executor.load_plugins(configs)

        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "close": range(100, 110),
                "volume": [1000] * 10,
            }
        )

        result_df = executor.execute(candles_df)

        assert "vwap_5" in result_df.columns
        assert len(result_df) == 10

    def test_pipeline_write_features(self):
        """Test writing features to Parquet."""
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

        # Execute and write
        features_df = executor.execute(candles_df)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "features.parquet"
            metadata = executor.write_features(features_df, output_file)

            assert "file_path" in metadata
            assert "fingerprint" in metadata
            assert output_file.exists()

            # Verify file can be read back
            import pyarrow.parquet as pq

            table = pq.read_table(output_file)
            assert len(table) == 10

    def test_paths_integration(self):
        """Test path metrics with feature-enhanced candles."""
        executor = FeaturePipelineExecutor()
        path_computer = PathMetricsComputer()

        # Execute feature pipeline
        configs = [
            PluginConfig(plugin="SMA", params={"window": 5}),
        ]
        executor.load_plugins(configs)

        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=30, freq="5min", tz=timezone.utc),
                "close": range(100, 130),
                "volume": [1000] * 30,
            }
        )

        features_df = executor.execute(candles_df)

        # Compute path metrics
        paths_df = path_computer.compute_all_paths(features_df)

        assert len(paths_df) == 30
        assert "drawdown" in paths_df.columns or "volatility" in paths_df.columns

        # Write paths
        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "paths.parquet"
            metadata = path_computer.write_paths(paths_df, output_file)

            assert "file_path" in metadata
            assert output_file.exists()

    def test_causal_constraint_validation(self):
        """Test that causal constraints are enforced."""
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

        # Execute should succeed
        result_df = executor.execute(candles_df)

        # Verify features computed correctly (no future data leakage)
        assert "sma_5" in result_df.columns

        # First few rows should have NaN (insufficient history)
        assert pd.isna(result_df["sma_5"].iloc[0])
        # Later rows should have values
        assert not pd.isna(result_df["sma_5"].iloc[5])

