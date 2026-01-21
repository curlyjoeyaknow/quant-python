"""Extended tests for signal executor module."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from contracts.schemas import PluginConfig
from signals.base import SignalPlugin
from signals.executor import SignalPipelineExecutor
from signals.plugins.cross_above_vwap import CrossAboveVWAP


class TestSignalPipelineExecutor:
    """Extended tests for SignalPipelineExecutor."""

    def test_init_with_plugins(self):
        """Test initialization with plugins."""
        plugin = CrossAboveVWAP()
        executor = SignalPipelineExecutor(plugins=[plugin])
        assert len(executor._plugins) == 1
        assert executor._plugins[0] == plugin

    def test_init_without_plugins(self):
        """Test initialization without plugins."""
        executor = SignalPipelineExecutor()
        assert len(executor._plugins) == 0

    def test_load_plugins(self):
        """Test loading plugins from configuration."""
        executor = SignalPipelineExecutor()
        configs = [
            PluginConfig(plugin="CrossAboveVWAP", params={}),
        ]

        executor.load_plugins(configs)
        assert len(executor._plugins) == 1
        assert executor._plugins[0].name == "CrossAboveVWAP"

    def test_load_plugins_invalid(self):
        """Test loading invalid plugin raises error."""
        executor = SignalPipelineExecutor()
        configs = [
            PluginConfig(plugin="InvalidPlugin", params={}),
        ]

        with pytest.raises(ValueError, match="Failed to load plugin"):
            executor.load_plugins(configs)

    def test_execute_empty_candles(self):
        """Test execute with empty candles."""
        executor = SignalPipelineExecutor()
        candles_df = pd.DataFrame()

        signals = executor.execute(candles_df)
        assert len(signals) == 0

    def test_execute_with_features(self):
        """Test execute with features DataFrame."""
        executor = SignalPipelineExecutor()
        plugin = CrossAboveVWAP()
        executor._plugins = [plugin]

        candles_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
            "close": [100.0 + i * 0.5 for i in range(10)],
            "volume": [1000.0] * 10,
            "mint": ["token1"] * 10,
        })

        features_df = pd.DataFrame({
            "vwap": [100.0] * 10,
        })

        signals = executor.execute(candles_df, features_df)
        # May or may not generate signals depending on price movement
        assert isinstance(signals, list)

    def test_write_signals_to_parquet(self):
        """Test writing signals to Parquet file."""
        executor = SignalPipelineExecutor()

        signals = []

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "signals.parquet"

            metadata = executor.write_signals_to_parquet(signals, output_file)

            assert output_file.exists()
            assert "fingerprint" in metadata
            assert metadata["row_count"] == 0

    def test_write_signals_with_data(self):
        """Test writing signals with actual data."""
        from signals.base import Signal, SignalType

        executor = SignalPipelineExecutor()

        signals = [
            Signal(
                signal_type=SignalType.ENTER,
                timestamp=pd.Timestamp(datetime.now(timezone.utc)),
                params={"mint": "token1", "test": "value"},
            )
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "signals.parquet"

            metadata = executor.write_signals_to_parquet(signals, output_file)

            assert output_file.exists()
            assert metadata["row_count"] == 1

            # Verify can read back
            df = pd.read_parquet(output_file)
            assert len(df) == 1

