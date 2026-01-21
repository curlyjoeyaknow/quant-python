"""Tests for signal pipeline executor."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from contracts.schemas import PluginConfig
from signals.base import Signal, SignalType
from signals.executor import SignalPipelineExecutor


class TestSignalPipelineExecutor:
    """Tests for SignalPipelineExecutor."""

    def test_executor_creation(self):
        """Test executor creation."""
        executor = SignalPipelineExecutor()
        assert executor is not None
        assert executor._plugins == []

    def test_load_plugins(self):
        """Test loading plugins from config."""
        executor = SignalPipelineExecutor()
        configs = [
            PluginConfig(plugin="CrossAboveVWAP", params={"price_column": "close"}),
            PluginConfig(plugin="RSIOversold", params={"threshold": 30}),
        ]

        executor.load_plugins(configs)
        assert len(executor._plugins) == 2
        assert executor._plugins[0].name == "CrossAboveVWAP"
        assert executor._plugins[1].name == "RSIOversold"

    def test_load_invalid_plugin(self):
        """Test loading invalid plugin raises error."""
        executor = SignalPipelineExecutor()
        configs = [PluginConfig(plugin="NonExistent", params={})]

        with pytest.raises(ValueError, match="Failed to load plugin"):
            executor.load_plugins(configs)

    def test_execute_empty_dataframe(self):
        """Test executing with empty DataFrame."""
        executor = SignalPipelineExecutor()
        executor.load_plugins([])

        signals = executor.execute(pd.DataFrame(), None)
        assert signals == []

    def test_execute_with_plugins(self):
        """Test executing with plugins."""
        # Create test data
        candles_df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2024-01-01", periods=30, freq="5min"),
                "open": [100.0] * 30,
                "high": [105.0] * 30,
                "low": [95.0] * 30,
                "close": list(range(95, 125)),  # Increasing prices
                "volume": [1000.0] * 30,
            }
        )
        candles_df = candles_df.set_index("timestamp")

        # Create features with VWAP
        features_df = candles_df.copy()
        features_df["vwap_20"] = [100.0] * 30  # Constant VWAP

        # Load plugins
        executor = SignalPipelineExecutor()
        configs = [PluginConfig(plugin="CrossAboveVWAP", params={"vwap_column": "vwap_20"})]
        executor.load_plugins(configs)

        # Execute
        signals = executor.execute(candles_df, features_df)

        # Should generate at least one signal (price crosses above VWAP)
        assert len(signals) > 0
        assert all(isinstance(s, Signal) for s in signals)

    def test_write_signals(self):
        """Test writing signals to Parquet."""
        executor = SignalPipelineExecutor()

        # Create test signals
        signals = [
            Signal(
                signal_type=SignalType.ENTER,
                timestamp=pd.Timestamp("2024-01-01"),
                params={"price": 100.0},
            ),
            Signal(
                signal_type=SignalType.EXIT,
                timestamp=pd.Timestamp("2024-01-02"),
                params={"price": 110.0},
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "signals.parquet"
            metadata = executor.write_signals(signals, output_file)

            assert output_file.exists()
            assert metadata["row_count"] == 2
            assert metadata["signal_count"] == 2
            assert "fingerprint" in metadata

    def test_write_empty_signals(self):
        """Test writing empty signals list."""
        executor = SignalPipelineExecutor()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "signals.parquet"
            metadata = executor.write_signals([], output_file)

            assert output_file.exists()
            assert metadata["row_count"] == 0
            assert metadata["signal_count"] == 0

    def test_get_plugin_metadata(self):
        """Test getting plugin metadata."""
        executor = SignalPipelineExecutor()
        configs = [PluginConfig(plugin="CrossAboveVWAP", params={})]
        executor.load_plugins(configs)

        metadata = executor.get_plugin_metadata()
        assert len(metadata) == 1
        assert metadata[0]["name"] == "CrossAboveVWAP"
        assert metadata[0]["type"] == "SignalPlugin"

