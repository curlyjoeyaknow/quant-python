"""Tests for summary generation."""

import json
from pathlib import Path

import pandas as pd
import pytest

from contracts.schemas import PluginConfig
from reports.summary import SummaryGenerator


class TestSummaryGenerator:
    """Tests for SummaryGenerator."""

    def test_generate_summary_empty(self):
        """Test generating summary with empty data."""
        generator = SummaryGenerator()

        trades_df = pd.DataFrame()
        events_df = pd.DataFrame()
        metric_configs = generator.get_default_metric_configs()

        summary = generator.generate_summary(
            trades_df=trades_df,
            events_df=events_df,
            initial_capital=10000.0,
            metric_configs=metric_configs,
        )

        assert "metrics" in summary
        assert "capital" in summary
        assert summary["capital"]["initial"] == 10000.0

    def test_generate_summary_with_trades(self):
        """Test generating summary with trades."""
        generator = SummaryGenerator()

        trades_df = pd.DataFrame(
            [
                {
                    "pnl": 100.0,
                    "pnl_pct": 0.10,
                    "exit_timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "entry_timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "exit_reason": "take_profit",
                },
                {
                    "pnl": -50.0,
                    "pnl_pct": -0.05,
                    "exit_timestamp": pd.Timestamp("2024-01-01 13:00:00", tz="UTC"),
                    "entry_timestamp": pd.Timestamp("2024-01-01 12:00:00", tz="UTC"),
                    "exit_reason": "stop_loss",
                },
            ]
        )

        events_df = pd.DataFrame()
        metric_configs = generator.get_default_metric_configs()

        summary = generator.generate_summary(
            trades_df=trades_df,
            events_df=events_df,
            initial_capital=10000.0,
            metric_configs=metric_configs,
        )

        # Check metrics are computed
        assert "total_trades" in summary["metrics"]
        assert summary["metrics"]["total_trades"] == 2
        assert "win_rate" in summary["metrics"]
        assert "sharpe_ratio" in summary["metrics"]
        assert "max_drawdown" in summary["metrics"]

        # Check capital
        assert summary["capital"]["final"] == 10050.0

    def test_write_and_load_summary(self, tmp_path):
        """Test writing and loading summary."""
        generator = SummaryGenerator()

        summary = {
            "run_metadata": {"run_id": "test_run"},
            "metrics": {"total_trades": 10, "win_rate": 60.0},
            "capital": {"initial": 10000.0, "final": 11000.0},
        }

        output_file = tmp_path / "summary.json"
        metadata = generator.write_summary(summary, output_file)

        assert output_file.exists()
        assert metadata["metric_count"] == 2

        # Load summary
        loaded_summary = generator.load_summary(output_file)
        assert loaded_summary["metrics"]["total_trades"] == 10
        assert loaded_summary["capital"]["final"] == 11000.0

    def test_get_default_metric_configs(self):
        """Test getting default metric configurations."""
        generator = SummaryGenerator()

        configs = generator.get_default_metric_configs()
        assert len(configs) == 5

        plugin_names = [config.plugin for config in configs]
        assert "BasicStats" in plugin_names
        assert "SharpeRatio" in plugin_names
        assert "SortinoRatio" in plugin_names
        assert "MaxDrawdown" in plugin_names
        assert "CalmarRatio" in plugin_names

    def test_generate_summary_with_metadata(self):
        """Test generating summary with run metadata."""
        generator = SummaryGenerator()

        trades_df = pd.DataFrame()
        events_df = pd.DataFrame()
        metric_configs = []

        run_metadata = {
            "run_id": "test_123",
            "strategy": "test_strategy",
            "start_date": "2024-01-01",
        }

        summary = generator.generate_summary(
            trades_df=trades_df,
            events_df=events_df,
            initial_capital=10000.0,
            metric_configs=metric_configs,
            run_metadata=run_metadata,
        )

        assert summary["run_metadata"]["run_id"] == "test_123"
        assert summary["run_metadata"]["strategy"] == "test_strategy"

