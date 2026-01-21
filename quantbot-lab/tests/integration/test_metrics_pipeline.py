"""Integration tests for the metrics pipeline.

Tests the complete flow: events → trades → metrics → summary.
This corresponds to T6.6 from the TODO.md.
"""

import json
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any  # pyright: ignore[reportUnusedImport]

import pandas as pd
import pytest

from metrics.base import MetricPluginRegistry
from metrics.trades import TradeDeriver
from reports.summary import SummaryGenerator
from contracts.schemas import PluginConfig
from simulator.events import EventLedger, EventType


@pytest.fixture
def temp_dir():
    """Create temporary directory for test outputs."""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture
def sample_events_df() -> pd.DataFrame:
    """Create sample events DataFrame with POSITION_ENTER and POSITION_EXIT pairs."""
    base_time = datetime(2024, 1, 1, 10, 0, 0)
    
    events = [
        # Trade 1: LONG profitable
        {
            "event_type": EventType.POSITION_ENTER.value,
            "timestamp": pd.Timestamp(base_time),
            "price": 100.0,
            "quantity": 10.0,
            "side": "LONG",
            "params": {"symbol": "SOL"},
        },
        {
            "event_type": EventType.POSITION_EXIT.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=2)),
            "price": 110.0,
            "pnl": 100.0,
            "reason": "take_profit",
            "params": {},
        },
        # Trade 2: LONG losing
        {
            "event_type": EventType.POSITION_ENTER.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=3)),
            "price": 105.0,
            "quantity": 10.0,
            "side": "LONG",
            "params": {"symbol": "SOL"},
        },
        {
            "event_type": EventType.POSITION_EXIT.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=5)),
            "price": 100.0,
            "pnl": -50.0,
            "reason": "stop_loss",
            "params": {},
        },
        # Trade 3: LONG breakeven
        {
            "event_type": EventType.POSITION_ENTER.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=6)),
            "price": 102.0,
            "quantity": 10.0,
            "side": "LONG",
            "params": {"symbol": "SOL"},
        },
        {
            "event_type": EventType.POSITION_EXIT.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=8)),
            "price": 102.0,
            "pnl": 0.0,
            "reason": "signal",
            "params": {},
        },
        # Trade 4: LONG profitable (larger size)
        {
            "event_type": EventType.POSITION_ENTER.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=9)),
            "price": 98.0,
            "quantity": 20.0,
            "side": "LONG",
            "params": {"symbol": "SOL"},
        },
        {
            "event_type": EventType.POSITION_EXIT.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=12)),
            "price": 108.0,
            "pnl": 200.0,
            "reason": "take_profit",
            "params": {},
        },
        # Trade 5: SHORT profitable
        {
            "event_type": EventType.POSITION_ENTER.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=13)),
            "price": 110.0,
            "quantity": 15.0,
            "side": "SHORT",
            "params": {"symbol": "SOL"},
        },
        {
            "event_type": EventType.POSITION_EXIT.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=15)),
            "price": 105.0,
            "pnl": 75.0,
            "reason": "take_profit",
            "params": {},
        },
    ]
    
    return pd.DataFrame(events)


@pytest.fixture
def mixed_trades_events_df() -> pd.DataFrame:
    """Create events with partial exits for comprehensive testing."""
    base_time = datetime(2024, 1, 1, 10, 0, 0)
    
    events = [
        # Trade with partial exit
        {
            "event_type": EventType.POSITION_ENTER.value,
            "timestamp": pd.Timestamp(base_time),
            "price": 100.0,
            "quantity": 100.0,
            "side": "LONG",
            "params": {},
        },
        {
            "event_type": EventType.PARTIAL_EXIT.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=1)),
            "price": 105.0,
            "quantity": 50.0,
            "reason": "ladder_exit_1",
            "params": {},
        },
        {
            "event_type": EventType.POSITION_EXIT.value,
            "timestamp": pd.Timestamp(base_time + timedelta(hours=2)),
            "price": 110.0,
            "pnl": 500.0,
            "reason": "final_exit",
            "params": {},
        },
    ]
    
    return pd.DataFrame(events)


class TestTradeDerivation:
    """Test trade derivation from events."""

    def test_derives_trades_from_events(self, sample_events_df):
        """Test that trades are correctly derived from events."""
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        assert len(trades_df) == 5, "Should derive 5 trades from 5 entry/exit pairs"
        
        # Check all required columns exist
        required_columns = [
            "trade_id", "entry_timestamp", "exit_timestamp",
            "entry_price", "exit_price", "size", "side",
            "pnl", "pnl_pct", "exit_reason", "duration_seconds"
        ]
        for col in required_columns:
            assert col in trades_df.columns, f"Missing column: {col}"

    def test_trade_pnl_calculations(self, sample_events_df):
        """Test that P&L is calculated correctly."""
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        # Trade 1: 10 units * (110 - 100) = 100
        assert trades_df.iloc[0]["pnl"] == pytest.approx(100.0, rel=0.01)
        
        # Trade 2: 10 units * (100 - 105) = -50
        assert trades_df.iloc[1]["pnl"] == pytest.approx(-50.0, rel=0.01)
        
        # Trade 5: SHORT 15 units * (110 - 105) = 75
        assert trades_df.iloc[4]["pnl"] == pytest.approx(75.0, rel=0.01)

    def test_handles_partial_exits(self, mixed_trades_events_df):
        """Test that partial exits are handled correctly."""
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(mixed_trades_events_df)
        
        # Should have 2 trade records: 1 partial + 1 final
        assert len(trades_df) == 2
        
        # First trade should be partial
        assert trades_df.iloc[0]["is_partial"] == True
        assert trades_df.iloc[0]["size"] == 50.0
        
        # Second trade should be the final exit
        assert trades_df.iloc[1]["is_partial"] == False

    def test_empty_events_returns_empty_trades(self):
        """Test that empty events returns empty trades DataFrame."""
        deriver = TradeDeriver()
        empty_df = pd.DataFrame(columns=["event_type", "timestamp", "price"])
        
        trades_df = deriver.derive_trades(empty_df)
        
        assert len(trades_df) == 0
        assert "trade_id" in trades_df.columns


class TestMetricPlugins:
    """Test metric plugin execution."""

    def test_all_metric_plugins_registered(self):
        """Test that all expected metric plugins are registered."""
        # Import to trigger registration
        import metrics.plugins  # noqa
        
        plugins = MetricPluginRegistry.list_plugins()
        
        # Core plugins
        assert "BasicStats" in plugins
        assert "SharpeRatio" in plugins
        assert "SortinoRatio" in plugins
        assert "MaxDrawdown" in plugins
        assert "CalmarRatio" in plugins
        
        # Extended plugins
        assert "VaRCVaR" in plugins
        assert "ReturnMetrics" in plugins
        assert "AdvancedRatios" in plugins
        assert "DrawdownExtended" in plugins
        assert "VolatilityMetrics" in plugins

    def test_basic_stats_computes_correctly(self, sample_events_df):
        """Test BasicStats plugin computes all statistics."""
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        plugin = MetricPluginRegistry.create("BasicStats", "1.0.0")
        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        
        assert "total_trades" in metrics
        assert "winning_trades" in metrics
        assert "losing_trades" in metrics
        assert "win_rate" in metrics
        assert "profit_factor" in metrics
        
        # Verify counts
        assert metrics["total_trades"] == 5
        assert metrics["winning_trades"] == 3  # trades 1, 4, 5
        assert metrics["losing_trades"] == 1   # trade 2
        # win_rate is returned as percentage (60.0) not decimal (0.6)
        assert metrics["win_rate"] == pytest.approx(60.0, rel=0.01)  # 3/5 = 60%

    def test_sharpe_ratio_computes(self, sample_events_df):
        """Test SharpeRatio plugin execution."""
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        plugin = MetricPluginRegistry.create(
            "SharpeRatio", "1.0.0",
            params={"risk_free_rate": 0.0, "periods_per_year": 252}
        )
        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        
        assert "sharpe_ratio" in metrics
        # With positive average returns, Sharpe should be positive
        if metrics["sharpe_ratio"] is not None:
            assert isinstance(metrics["sharpe_ratio"], (int, float))


class TestSummaryGeneration:
    """Test summary generation from trades and metrics."""

    def test_generates_summary_with_all_metrics(self, sample_events_df, temp_dir):
        """Test complete summary generation."""
        # Import plugins
        import metrics.plugins  # noqa
        
        # Derive trades
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        # Generate summary
        generator = SummaryGenerator()
        metric_configs = generator.get_default_metric_configs()
        
        summary = generator.generate_summary(
            trades_df=trades_df,
            events_df=sample_events_df,
            initial_capital=10000.0,
            metric_configs=metric_configs,
            run_metadata={"run_id": "test-run-001", "seed": 42},
        )
        
        # Verify structure
        assert "run_metadata" in summary
        assert "metrics" in summary
        assert "capital" in summary
        
        # Verify metrics computed
        assert len(summary["metrics"]) > 0
        assert "total_trades" in summary["metrics"]
        assert "win_rate" in summary["metrics"]
        
        # Verify capital tracking
        total_pnl = trades_df["pnl"].sum()
        assert summary["capital"]["initial"] == 10000.0
        assert summary["capital"]["final"] == pytest.approx(10000.0 + total_pnl, rel=0.01)

    def test_writes_summary_to_json(self, sample_events_df, temp_dir):
        """Test writing summary to JSON file."""
        import metrics.plugins  # noqa
        
        # Derive trades
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        # Generate and write summary
        generator = SummaryGenerator()
        metric_configs = generator.get_default_metric_configs()
        
        summary = generator.generate_summary(
            trades_df=trades_df,
            events_df=sample_events_df,
            initial_capital=10000.0,
            metric_configs=metric_configs,
        )
        
        output_file = temp_dir / "summary.json"
        metadata = generator.write_summary(summary, output_file)
        
        assert output_file.exists()
        assert metadata["file_size"] > 0
        
        # Load and verify
        with open(output_file) as f:
            loaded_summary = json.load(f)
        
        assert loaded_summary["metrics"] == summary["metrics"]
        assert loaded_summary["capital"] == summary["capital"]

    def test_loads_summary_from_file(self, temp_dir):
        """Test loading summary from JSON file."""
        # Create a sample summary file
        summary = {
            "run_metadata": {"run_id": "test"},
            "metrics": {"total_trades": 10, "win_rate": 0.5},
            "capital": {"initial": 10000.0, "final": 12000.0},
        }
        
        summary_file = temp_dir / "summary.json"
        with open(summary_file, "w") as f:
            json.dump(summary, f)
        
        # Load summary
        generator = SummaryGenerator()
        loaded = generator.load_summary(summary_file)
        
        assert loaded["metrics"]["total_trades"] == 10
        assert loaded["capital"]["final"] == 12000.0


class TestCompletePipeline:
    """End-to-end integration tests for the complete metrics pipeline."""

    def test_complete_pipeline_events_to_summary(self, sample_events_df, temp_dir):
        """Test complete pipeline: events → trades → metrics → summary."""
        import metrics.plugins  # noqa
        
        # Step 1: Derive trades from events
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        assert len(trades_df) > 0, "Should derive at least one trade"
        
        # Step 2: Save trades to Parquet
        trades_path = temp_dir / "trades.parquet"
        fingerprint = deriver.save_trades(trades_df, trades_path)
        
        assert trades_path.exists(), "Trades file should exist"
        assert len(fingerprint) == 64, "Should return SHA256 fingerprint"
        
        # Step 3: Load trades back and compute metrics
        loaded_trades = pd.read_parquet(trades_path)
        assert len(loaded_trades) == len(trades_df), "Loaded trades should match original"
        
        # Step 4: Compute all metrics
        all_metrics = {}
        for plugin_name in ["BasicStats", "SharpeRatio", "SortinoRatio", "MaxDrawdown", "CalmarRatio"]:
            plugin = MetricPluginRegistry.create(plugin_name, "1.0.0")
            metrics = plugin.compute(loaded_trades, initial_capital=10000.0)
            all_metrics.update(metrics)
        
        assert "total_trades" in all_metrics
        assert "sharpe_ratio" in all_metrics
        assert "max_drawdown" in all_metrics
        
        # Step 5: Generate summary
        generator = SummaryGenerator()
        metric_configs = generator.get_default_metric_configs()
        
        summary = generator.generate_summary(
            trades_df=loaded_trades,
            events_df=sample_events_df,
            initial_capital=10000.0,
            metric_configs=metric_configs,
            run_metadata={"pipeline": "integration_test"},
        )
        
        # Step 6: Write summary
        summary_path = temp_dir / "summary.json"
        generator.write_summary(summary, summary_path)
        
        assert summary_path.exists(), "Summary file should exist"
        
        # Verify final output
        with open(summary_path) as f:
            final_summary = json.load(f)
        
        assert final_summary["capital"]["initial"] == 10000.0
        assert len(final_summary["metrics"]) > 10, "Should have computed many metrics"
        
        print(f"\n✅ Complete pipeline successful!")
        print(f"   Trades: {len(trades_df)}")
        print(f"   Metrics: {len(final_summary['metrics'])}")
        print(f"   Final capital: {final_summary['capital']['final']}")

    def test_pipeline_with_extended_metrics(self, sample_events_df, temp_dir):
        """Test pipeline with all extended metric plugins."""
        import metrics.plugins  # noqa
        
        # Derive trades
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        # Extended metric configs
        metric_configs = [
            PluginConfig(plugin="BasicStats", params={}),
            PluginConfig(plugin="SharpeRatio", params={"risk_free_rate": 0.0}),
            PluginConfig(plugin="SortinoRatio", params={}),
            PluginConfig(plugin="MaxDrawdown", params={}),
            PluginConfig(plugin="CalmarRatio", params={}),
            PluginConfig(plugin="VaRCVaR", params={"confidence_levels": [0.95, 0.99]}),
            PluginConfig(plugin="ReturnMetrics", params={}),
            PluginConfig(plugin="AdvancedRatios", params={}),
            PluginConfig(plugin="DrawdownExtended", params={}),
            PluginConfig(plugin="VolatilityMetrics", params={}),
        ]
        
        # Generate summary with all plugins
        generator = SummaryGenerator()
        summary = generator.generate_summary(
            trades_df=trades_df,
            events_df=sample_events_df,
            initial_capital=10000.0,
            metric_configs=metric_configs,
        )
        
        # Verify all metric types present
        metrics = summary["metrics"]
        
        # Basic stats
        assert "total_trades" in metrics
        assert "win_rate" in metrics
        
        # Risk metrics
        assert "sharpe_ratio" in metrics
        assert "sortino_ratio" in metrics
        
        # Drawdown metrics
        assert "max_drawdown" in metrics
        
        # VaR metrics
        assert "var_95" in metrics
        assert "cvar_95" in metrics
        
        # Return metrics
        assert "total_return" in metrics
        
        # Volatility metrics
        assert "volatility_annual" in metrics
        
        print(f"\n✅ Extended metrics pipeline successful!")
        print(f"   Total metrics computed: {len(metrics)}")

    def test_pipeline_handles_empty_events(self, temp_dir):
        """Test that pipeline handles empty events gracefully."""
        import metrics.plugins  # noqa
        
        # Empty events
        empty_events = pd.DataFrame(columns=["event_type", "timestamp", "price"])
        
        # Should not raise error
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(empty_events)
        
        assert len(trades_df) == 0
        
        # Generate summary with empty trades
        generator = SummaryGenerator()
        metric_configs = generator.get_default_metric_configs()
        
        summary = generator.generate_summary(
            trades_df=trades_df,
            events_df=empty_events,
            initial_capital=10000.0,
            metric_configs=metric_configs,
        )
        
        # Should still have structure
        assert "capital" in summary
        assert summary["capital"]["initial"] == 10000.0
        assert summary["capital"]["final"] == 10000.0

    def test_pipeline_determinism(self, sample_events_df, temp_dir):
        """Test that pipeline produces deterministic results."""
        import metrics.plugins  # noqa
        
        results = []
        
        for _ in range(3):
            deriver = TradeDeriver()
            trades_df = deriver.derive_trades(sample_events_df)
            
            generator = SummaryGenerator()
            metric_configs = generator.get_default_metric_configs()
            
            summary = generator.generate_summary(
                trades_df=trades_df,
                events_df=sample_events_df,
                initial_capital=10000.0,
                metric_configs=metric_configs,
            )
            
            results.append(summary)
        
        # All results should be identical
        for i in range(1, len(results)):
            assert results[i]["metrics"] == results[0]["metrics"], \
                f"Run {i} metrics differ from run 0"
            assert results[i]["capital"] == results[0]["capital"], \
                f"Run {i} capital differs from run 0"


class TestArtifactIntegration:
    """Test artifact tracking integration."""

    def test_trades_saved_with_fingerprint(self, sample_events_df, temp_dir):
        """Test that trades are saved with SHA256 fingerprint."""
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        trades_path = temp_dir / "trades.parquet"
        fingerprint = deriver.save_trades(trades_df, trades_path)
        
        # Fingerprint should be valid SHA256
        assert len(fingerprint) == 64
        assert all(c in "0123456789abcdef" for c in fingerprint)
        
        # Verify fingerprint is deterministic
        import hashlib
        sha256 = hashlib.sha256()
        with open(trades_path, "rb") as f:
            sha256.update(f.read())
        
        assert sha256.hexdigest() == fingerprint

    def test_trades_parquet_has_metadata(self, sample_events_df, temp_dir):
        """Test that trades Parquet file has schema metadata."""
        import pyarrow.parquet as pq
        
        deriver = TradeDeriver()
        trades_df = deriver.derive_trades(sample_events_df)
        
        trades_path = temp_dir / "trades.parquet"
        deriver.save_trades(trades_df, trades_path, metadata={"run_id": "test-123"})
        
        # Read metadata
        pq_file = pq.ParquetFile(trades_path)
        schema_metadata = pq_file.schema.to_arrow_schema().metadata
        
        assert b"schema_version" in schema_metadata
        assert b"trade_count" in schema_metadata
        assert schema_metadata[b"trade_count"].decode() == str(len(trades_df))

