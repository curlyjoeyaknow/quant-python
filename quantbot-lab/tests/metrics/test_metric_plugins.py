"""Tests for metric plugins."""

import pandas as pd
import pytest

from metrics.plugins.basic_stats import BasicStats
from metrics.plugins.calmar_ratio import CalmarRatio
from metrics.plugins.max_drawdown import MaxDrawdown
from metrics.plugins.sharpe_ratio import SharpeRatio
from metrics.plugins.sortino_ratio import SortinoRatio


class TestBasicStats:
    """Tests for BasicStats plugin."""

    def test_empty_trades(self):
        """Test with empty trades."""
        plugin = BasicStats()
        trades_df = pd.DataFrame()

        metrics = plugin.compute(trades_df)
        assert metrics["total_trades"] == 0
        assert metrics["win_rate"] == 0.0

    def test_winning_trades(self):
        """Test with only winning trades."""
        plugin = BasicStats()

        trades_df = pd.DataFrame(
            [
                {"pnl": 100.0, "pnl_pct": 0.1, "exit_reason": "take_profit"},
                {"pnl": 50.0, "pnl_pct": 0.05, "exit_reason": "take_profit"},
            ]
        )

        metrics = plugin.compute(trades_df)
        assert metrics["total_trades"] == 2
        assert metrics["winning_trades"] == 2
        assert metrics["losing_trades"] == 0
        assert metrics["win_rate"] == 100.0
        assert metrics["total_pnl"] == 150.0
        assert metrics["avg_win"] == 75.0

    def test_mixed_trades(self):
        """Test with mixed winning and losing trades."""
        plugin = BasicStats()

        trades_df = pd.DataFrame(
            [
                {"pnl": 100.0, "pnl_pct": 0.1, "exit_reason": "take_profit"},
                {"pnl": -50.0, "pnl_pct": -0.05, "exit_reason": "stop_loss"},
                {"pnl": 75.0, "pnl_pct": 0.075, "exit_reason": "take_profit"},
            ]
        )

        metrics = plugin.compute(trades_df)
        assert metrics["total_trades"] == 3
        assert metrics["winning_trades"] == 2
        assert metrics["losing_trades"] == 1
        assert metrics["win_rate"] == pytest.approx(66.67, rel=0.01)
        assert metrics["total_pnl"] == 125.0
        assert metrics["profit_factor"] == pytest.approx(3.5, rel=0.01)


class TestSharpeRatio:
    """Tests for SharpeRatio plugin."""

    def test_empty_trades(self):
        """Test with empty trades."""
        plugin = SharpeRatio()
        trades_df = pd.DataFrame()

        metrics = plugin.compute(trades_df)
        assert metrics["sharpe_ratio"] is None

    def test_single_trade(self):
        """Test with single trade (insufficient data)."""
        plugin = SharpeRatio()

        trades_df = pd.DataFrame([{"pnl": 100.0, "pnl_pct": 0.1, "exit_reason": "take_profit"}])

        metrics = plugin.compute(trades_df)
        assert metrics["sharpe_ratio"] is None

    def test_positive_returns(self):
        """Test with positive returns."""
        plugin = SharpeRatio()

        trades_df = pd.DataFrame(
            [
                {"pnl": 100.0, "pnl_pct": 0.10, "exit_reason": "take_profit"},
                {"pnl": 50.0, "pnl_pct": 0.05, "exit_reason": "take_profit"},
                {"pnl": 75.0, "pnl_pct": 0.075, "exit_reason": "take_profit"},
            ]
        )

        metrics = plugin.compute(trades_df)
        assert metrics["sharpe_ratio"] is not None
        assert metrics["sharpe_ratio"] > 0
        assert metrics["mean_return"] > 0

    def test_mixed_returns(self):
        """Test with mixed returns."""
        plugin = SharpeRatio()

        trades_df = pd.DataFrame(
            [
                {"pnl": 100.0, "pnl_pct": 0.10, "exit_reason": "take_profit"},
                {"pnl": -50.0, "pnl_pct": -0.05, "exit_reason": "stop_loss"},
                {"pnl": 75.0, "pnl_pct": 0.075, "exit_reason": "take_profit"},
                {"pnl": -25.0, "pnl_pct": -0.025, "exit_reason": "stop_loss"},
            ]
        )

        metrics = plugin.compute(trades_df)
        assert metrics["sharpe_ratio"] is not None
        assert metrics["std_return"] > 0


class TestSortinoRatio:
    """Tests for SortinoRatio plugin."""

    def test_empty_trades(self):
        """Test with empty trades."""
        plugin = SortinoRatio()
        trades_df = pd.DataFrame()

        metrics = plugin.compute(trades_df)
        assert metrics["sortino_ratio"] is None

    def test_no_negative_returns(self):
        """Test with no negative returns."""
        plugin = SortinoRatio()

        trades_df = pd.DataFrame(
            [
                {"pnl": 100.0, "pnl_pct": 0.10, "exit_reason": "take_profit"},
                {"pnl": 50.0, "pnl_pct": 0.05, "exit_reason": "take_profit"},
            ]
        )

        metrics = plugin.compute(trades_df)
        # Should return None when there are no negative returns
        assert metrics["sortino_ratio"] is None
        assert metrics["downside_deviation"] == 0.0

    def test_mixed_returns(self):
        """Test with mixed returns."""
        plugin = SortinoRatio()

        trades_df = pd.DataFrame(
            [
                {"pnl": 100.0, "pnl_pct": 0.10, "exit_reason": "take_profit"},
                {"pnl": -50.0, "pnl_pct": -0.05, "exit_reason": "stop_loss"},
                {"pnl": 75.0, "pnl_pct": 0.075, "exit_reason": "take_profit"},
                {"pnl": -25.0, "pnl_pct": -0.025, "exit_reason": "stop_loss"},
            ]
        )

        metrics = plugin.compute(trades_df)
        assert metrics["sortino_ratio"] is not None
        assert metrics["downside_deviation"] > 0


class TestMaxDrawdown:
    """Tests for MaxDrawdown plugin."""

    def test_empty_trades(self):
        """Test with empty trades."""
        plugin = MaxDrawdown()
        trades_df = pd.DataFrame()

        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        assert metrics["max_drawdown"] == 0.0

    def test_all_winning_trades(self):
        """Test with all winning trades (no drawdown)."""
        plugin = MaxDrawdown()

        trades_df = pd.DataFrame(
            [
                {
                    "pnl": 100.0,
                    "exit_timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "exit_reason": "take_profit",
                },
                {
                    "pnl": 50.0,
                    "exit_timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "exit_reason": "take_profit",
                },
            ]
        )

        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        assert metrics["max_drawdown"] == 0.0

    def test_drawdown_scenario(self):
        """Test with drawdown scenario."""
        plugin = MaxDrawdown()

        trades_df = pd.DataFrame(
            [
                {
                    "pnl": 100.0,
                    "exit_timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "exit_reason": "take_profit",
                },
                {
                    "pnl": -150.0,
                    "exit_timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "exit_reason": "stop_loss",
                },
                {
                    "pnl": 75.0,
                    "exit_timestamp": pd.Timestamp("2024-01-01 12:00:00", tz="UTC"),
                    "exit_reason": "take_profit",
                },
            ]
        )

        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        assert metrics["max_drawdown"] > 0
        assert metrics["max_drawdown_pct"] > 0


class TestCalmarRatio:
    """Tests for CalmarRatio plugin."""

    def test_empty_trades(self):
        """Test with empty trades."""
        plugin = CalmarRatio()
        trades_df = pd.DataFrame()

        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        assert metrics["calmar_ratio"] is None

    def test_positive_return_with_drawdown(self):
        """Test with positive return and drawdown."""
        plugin = CalmarRatio()

        trades_df = pd.DataFrame(
            [
                {
                    "pnl": 500.0,
                    "entry_timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "exit_timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "exit_reason": "take_profit",
                },
                {
                    "pnl": -200.0,
                    "entry_timestamp": pd.Timestamp("2024-01-01 12:00:00", tz="UTC"),
                    "exit_timestamp": pd.Timestamp("2024-01-01 13:00:00", tz="UTC"),
                    "exit_reason": "stop_loss",
                },
                {
                    "pnl": 300.0,
                    "entry_timestamp": pd.Timestamp("2024-01-01 14:00:00", tz="UTC"),
                    "exit_timestamp": pd.Timestamp("2024-12-31 15:00:00", tz="UTC"),
                    "exit_reason": "take_profit",
                },
            ]
        )

        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        assert metrics["calmar_ratio"] is not None
        assert metrics["annualized_return"] > 0

