"""Comprehensive tests for CLI pipeline module."""

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from uuid import uuid4

import pandas as pd
import pytest

from cli.pipeline import PipelineExecutor
from contracts.schemas import (
    DataConfig,
    FillModelConfig,
    PluginConfig,
    RunMeta,
    RunSpec,
    TimeRange,
    Universe,
)


@pytest.fixture
def sample_runspec():
    """Create sample RunSpec for testing."""
    return RunSpec(
        run_meta=RunMeta(
            run_id=uuid4(),
            engine_version="1.0.0",
            seed=42,
        ),
        universe=Universe(
            chains=["solana"],
            mints=["SOL"],
            callers=["pump_fun"],
        ),
        time_range=TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),
        ),
        data=DataConfig(candle_interval="5m"),
        feature_pipeline=[
            PluginConfig(plugin="SMA", params={"window": 5}),
        ],
        signal_pipeline=[
            PluginConfig(plugin="CrossAboveVWAP", params={}),
        ],
        execution_policy=[],
        fill_model=FillModelConfig(plugin="ClosePriceFill", params={}),
    )


@pytest.fixture
def temp_output_dir():
    """Create temporary output directory."""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    import shutil
    shutil.rmtree(temp_path, ignore_errors=True)


class TestPipelineExecutorInit:
    """Tests for PipelineExecutor initialization."""

    def test_init(self, sample_runspec, temp_output_dir):
        """Test basic initialization."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        assert executor.runspec == sample_runspec
        assert executor.output_dir == temp_output_dir
        assert executor.run_folder.exists()
        assert executor.manifest is not None

    def test_run_folder_creation(self, sample_runspec, temp_output_dir):
        """Test run folder is created correctly."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        run_id_prefix = str(sample_runspec.run_meta.run_id.hex[:8])
        assert run_id_prefix in executor.run_folder.name
        assert executor.run_folder.exists()


class TestMaterializeInputs:
    """Tests for materialize_inputs method."""

    @patch.dict(os.environ, {}, clear=True)
    def test_materialize_mock_data(self, sample_runspec, temp_output_dir):
        """Test materializing mock data when adapters not configured."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        candles_df, alerts_df = executor._materialize_inputs()
        
        assert not candles_df.empty
        assert "timestamp" in candles_df.index.names or "timestamp" in candles_df.columns
        assert len(alerts_df) == 0 or "timestamp" in alerts_df.columns
        
        # Verify files were saved
        candles_path = executor.run_folder / "inputs" / "candles.parquet"
        assert candles_path.exists()

    @patch.dict(os.environ, {"CLICKHOUSE_HOST": "localhost"})
    @patch('cli.pipeline.CandlesRepository')
    @patch('cli.pipeline.AlertsRepository')
    def test_materialize_from_adapters(self, mock_alerts_repo, mock_candles_repo, sample_runspec, temp_output_dir):
        """Test materializing from real adapters."""
        # Mock repositories - need to patch at the point of use
        with patch('cli.pipeline.CandlesRepository') as mock_candles_repo_class, \
             patch('cli.pipeline.AlertsRepository') as mock_alerts_repo_class:
            
            mock_candles = Mock()
            mock_candles.get_candles.return_value = pd.DataFrame({
                "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
                "open": range(100, 110),
                "high": range(101, 111),
                "low": range(99, 109),
                "close": range(100, 110),
                "volume": [1000] * 10,
            })
            mock_candles_repo_class.return_value = mock_candles
            
            mock_alerts = Mock()
            mock_alerts.get_alerts.return_value = pd.DataFrame()
            mock_alerts_repo_class.return_value = mock_alerts
            
            executor = PipelineExecutor(sample_runspec, temp_output_dir)
            
            # This will use the mocked repositories
            try:
                candles_df, alerts_df = executor._materialize_from_adapters()
                assert not candles_df.empty
                mock_candles.connect.assert_called_once()
                mock_alerts.connect.assert_called_once()
            except ImportError:
                # If DAL is not available, skip this test
                pytest.skip("DAL not available")


class TestComputeFeatures:
    """Tests for compute_features method."""

    def test_compute_features(self, sample_runspec, temp_output_dir):
        """Test computing features."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        candles_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=20, freq="5min", tz=timezone.utc),
            "open": range(100, 120),
            "high": range(101, 121),
            "low": range(99, 119),
            "close": range(100, 120),
            "volume": [1000] * 20,
        })
        candles_df.set_index("timestamp", inplace=True)
        
        features_df = executor._compute_features(candles_df)
        
        assert not features_df.empty
        # Should have SMA feature
        assert "sma_5" in features_df.columns
        
        # Verify file was saved
        features_path = executor.run_folder / "derived" / "features.parquet"
        assert features_path.exists()


class TestGenerateSignals:
    """Tests for generate_signals method."""

    def test_generate_signals(self, sample_runspec, temp_output_dir):
        """Test generating signals."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        candles_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=20, freq="5min", tz=timezone.utc),
            "open": range(100, 120),
            "high": range(101, 121),
            "low": range(99, 119),
            "close": range(100, 120),
            "volume": [1000] * 20,
        })
        candles_df.set_index("timestamp", inplace=True)
        
        features_df = pd.DataFrame({"vwap": range(100, 120)}, index=candles_df.index)
        
        signals = executor._generate_signals(candles_df, features_df)
        
        assert isinstance(signals, list)
        
        # Verify file was saved
        signals_path = executor.run_folder / "derived" / "signals.parquet"
        assert signals_path.exists()


class TestRunSimulation:
    """Tests for run_simulation method."""

    def test_run_simulation(self, sample_runspec, temp_output_dir):
        """Test running simulation."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        candles_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=20, freq="5min", tz=timezone.utc),
            "open": range(100, 120),
            "high": range(101, 121),
            "low": range(99, 119),
            "close": range(100, 120),
            "volume": [1000] * 20,
        })
        candles_df.set_index("timestamp", inplace=True)
        
        features_df = pd.DataFrame({"vwap": range(100, 120)}, index=candles_df.index)
        
        from signals.base import Signal
        signals = [Signal(signal_type="buy", timestamp=candles_df.index[10])]
        
        ledger = executor._run_simulation(candles_df, features_df, signals)
        
        assert ledger is not None
        assert hasattr(ledger, "events")
        
        # Verify file was saved
        events_path = executor.run_folder / "events" / "events.parquet"
        assert events_path.exists()


class TestDeriveTrades:
    """Tests for derive_trades method."""

    def test_derive_trades(self, sample_runspec, temp_output_dir):
        """Test deriving trades."""
        from simulator.events import EventLedger
        
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        ledger = EventLedger()
        ledger.record_position_enter(
            timestamp=pd.Timestamp("2024-01-01 10:00:00", tz=timezone.utc),
            side="LONG",
            size=1.0,
            entry_price=100.0,
        )
        ledger.record_position_exit(
            timestamp=pd.Timestamp("2024-01-01 11:00:00", tz=timezone.utc),
            exit_price=110.0,
            pnl=10.0,
            reason="take_profit",
        )
        
        trades_df = executor._derive_trades(ledger)
        
        assert not trades_df.empty
        assert "pnl" in trades_df.columns
        
        # Verify file was saved
        trades_path = executor.run_folder / "metrics" / "trades.parquet"
        assert trades_path.exists()


class TestComputeMetrics:
    """Tests for compute_metrics method."""

    def test_compute_metrics(self, sample_runspec, temp_output_dir):
        """Test computing metrics."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        trades_df = pd.DataFrame({
            "pnl": [10.0, -5.0, 20.0],
            "entry_time": pd.date_range("2024-01-01", periods=3, freq="1h", tz=timezone.utc),
            "exit_time": pd.date_range("2024-01-01 01:00:00", periods=3, freq="1h", tz=timezone.utc),
        })
        
        events_df = pd.DataFrame({
            "event_type": ["FILL", "FILL"],
            "timestamp": pd.date_range("2024-01-01", periods=2, freq="1h", tz=timezone.utc),
        })
        
        metrics = executor._compute_metrics(trades_df, events_df)
        
        assert isinstance(metrics, dict)
        assert len(metrics) > 0


class TestGenerateSummary:
    """Tests for generate_summary method."""

    def test_generate_summary(self, sample_runspec, temp_output_dir):
        """Test generating summary."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        trades_df = pd.DataFrame({
            "pnl": [10.0, -5.0, 20.0],
        })
        
        events_df = pd.DataFrame({
            "event_type": ["FILL"],
        })
        
        metrics = {"total_pnl": 25.0, "win_rate": 0.67}
        
        summary_path = executor._generate_summary(trades_df, events_df, metrics)
        
        assert summary_path.exists()
        
        # Verify contents
        with open(summary_path, "r") as f:
            summary = json.load(f)
        
        assert "run_metadata" in summary
        assert "capital" in summary
        assert "metrics" in summary


class TestSaveArtifacts:
    """Tests for save_artifacts method."""

    def test_save_artifacts(self, sample_runspec, temp_output_dir):
        """Test saving artifacts."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        # Add some artifacts to manifest
        executor.manifest.add_input_artifact(
            name="candles",
            file_path=executor.run_folder / "inputs" / "candles.parquet",
            schema_version="1.0.0",
            row_count=100,
        )
        
        executor._save_artifacts()
        
        # Verify files exist
        artifacts_path = executor.run_folder / "artifacts.json"
        runspec_path = executor.run_folder / "runspec.json"
        
        assert artifacts_path.exists()
        assert runspec_path.exists()


class TestNormalizeInterval:
    """Tests for _normalize_interval method."""

    def test_normalize_interval_5m(self, sample_runspec, temp_output_dir):
        """Test normalizing 5m interval."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        normalized = executor._normalize_interval("5m")
        assert normalized == "5min"

    def test_normalize_interval_1h(self, sample_runspec, temp_output_dir):
        """Test normalizing 1h interval."""
        executor = PipelineExecutor(sample_runspec, temp_output_dir)
        
        normalized = executor._normalize_interval("1h")
        assert normalized == "1h"  # Should remain unchanged

