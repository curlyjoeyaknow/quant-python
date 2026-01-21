"""Tests for new metric plugins.

Tests VaRCVaR, ReturnMetrics, AdvancedRatios, DrawdownExtended, VolatilityMetrics.
"""

import pandas as pd
import pytest
import numpy as np

from metrics.plugins.var_cvar import VaRCVaR
from metrics.plugins.returns import ReturnMetrics
from metrics.plugins.advanced_ratios import AdvancedRatios
from metrics.plugins.drawdown_extended import DrawdownExtended
from metrics.plugins.volatility import VolatilityMetrics


@pytest.fixture
def sample_trades_df():
    """Create sample trades DataFrame for testing."""
    return pd.DataFrame({
        "trade_id": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        "entry_timestamp": pd.date_range("2024-01-01", periods=10, freq="D"),
        "exit_timestamp": pd.date_range("2024-01-02", periods=10, freq="D"),
        "entry_price": [100.0] * 10,
        "exit_price": [105.0, 95.0, 110.0, 98.0, 102.0, 108.0, 97.0, 103.0, 99.0, 106.0],
        "size": [10.0] * 10,
        "side": ["LONG"] * 10,
        "pnl": [50.0, -50.0, 100.0, -20.0, 20.0, 80.0, -30.0, 30.0, -10.0, 60.0],
        "pnl_pct": [5.0, -5.0, 10.0, -2.0, 2.0, 8.0, -3.0, 3.0, -1.0, 6.0],
        "reason": ["signal"] * 10,
        "duration_seconds": [86400.0] * 10,
    })


@pytest.fixture
def empty_trades_df():
    """Create empty trades DataFrame."""
    return pd.DataFrame(columns=[
        "trade_id", "entry_timestamp", "exit_timestamp", "entry_price",
        "exit_price", "size", "side", "pnl", "pnl_pct", "reason", "duration_seconds"
    ])


class TestVaRCVaR:
    """Tests for VaRCVaR metric plugin."""

    def test_compute_with_trades(self, sample_trades_df):
        """Test VaR/CVaR computation with valid trades."""
        plugin = VaRCVaR()
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        assert "var_95" in metrics
        assert "var_99" in metrics
        assert "cvar_95" in metrics
        assert "cvar_99" in metrics
        
        # VaR should be negative (representing loss at confidence level)
        if metrics["var_95"] is not None:
            assert isinstance(metrics["var_95"], float)
        if metrics["cvar_95"] is not None:
            assert isinstance(metrics["cvar_95"], float)

    def test_compute_with_empty_trades(self, empty_trades_df):
        """Test VaR/CVaR with empty trades."""
        plugin = VaRCVaR()
        metrics = plugin.compute(empty_trades_df, initial_capital=10000.0)
        
        assert metrics["var_95"] is None
        assert metrics["cvar_95"] is None

    def test_custom_confidence_levels(self, sample_trades_df):
        """Test with custom confidence levels."""
        plugin = VaRCVaR(params={"confidence_levels": [0.90, 0.95]})
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        assert "var_90" in metrics
        assert "var_95" in metrics


class TestReturnMetrics:
    """Tests for ReturnMetrics plugin."""

    def test_compute_total_return(self, sample_trades_df):
        """Test total return computation."""
        plugin = ReturnMetrics()
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        assert "total_return" in metrics
        assert "total_return_pct" in metrics
        assert "annualized_return" in metrics
        assert "cagr" in metrics
        
        # Total return should match sum of P&L
        expected_total = sample_trades_df["pnl"].sum()
        assert metrics["total_return"] == pytest.approx(expected_total, rel=0.01)

    def test_compute_with_empty_trades(self, empty_trades_df):
        """Test returns with empty trades."""
        plugin = ReturnMetrics()
        metrics = plugin.compute(empty_trades_df, initial_capital=10000.0)
        
        assert metrics["total_return"] == 0.0
        assert metrics["total_return_pct"] == 0.0


class TestAdvancedRatios:
    """Tests for AdvancedRatios plugin."""

    def test_compute_omega_ratio(self, sample_trades_df):
        """Test Omega ratio computation."""
        plugin = AdvancedRatios()
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        assert "omega_ratio" in metrics
        assert "tail_ratio" in metrics
        assert "expectancy" in metrics
        assert "payoff_ratio" in metrics

    def test_expectancy_calculation(self, sample_trades_df):
        """Test expectancy is calculated correctly."""
        plugin = AdvancedRatios()
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        # Expectancy should be positive for profitable trades
        pnl = sample_trades_df["pnl"]
        if pnl.sum() > 0:
            assert metrics["expectancy"] > 0

    def test_payoff_ratio(self, sample_trades_df):
        """Test payoff ratio calculation."""
        plugin = AdvancedRatios()
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        if metrics["payoff_ratio"] is not None:
            assert metrics["payoff_ratio"] > 0


class TestDrawdownExtended:
    """Tests for DrawdownExtended plugin."""

    def test_compute_drawdown_metrics(self, sample_trades_df):
        """Test extended drawdown metrics."""
        plugin = DrawdownExtended()
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        assert "avg_drawdown" in metrics
        assert "avg_drawdown_pct" in metrics
        assert "avg_recovery_time" in metrics
        assert "drawdown_count" in metrics
        assert "time_in_drawdown_pct" in metrics

    def test_drawdown_with_empty_trades(self, empty_trades_df):
        """Test drawdown with empty trades."""
        plugin = DrawdownExtended()
        metrics = plugin.compute(empty_trades_df, initial_capital=10000.0)
        
        assert metrics["drawdown_count"] == 0
        assert metrics["avg_drawdown"] == 0.0


class TestVolatilityMetrics:
    """Tests for VolatilityMetrics plugin."""

    def test_compute_volatility(self, sample_trades_df):
        """Test volatility computation."""
        plugin = VolatilityMetrics()
        metrics = plugin.compute(sample_trades_df, initial_capital=10000.0)
        
        assert "volatility_annual" in metrics
        assert "volatility_daily" in metrics
        assert "volatility_monthly" in metrics
        
        # Volatility should be non-negative
        assert metrics["volatility_daily"] >= 0
        assert metrics["volatility_annual"] >= 0

    def test_volatility_with_empty_trades(self, empty_trades_df):
        """Test volatility with empty trades."""
        plugin = VolatilityMetrics()
        metrics = plugin.compute(empty_trades_df, initial_capital=10000.0)
        
        assert metrics["volatility_daily"] == 0.0
        assert metrics["volatility_annual"] == 0.0


class TestPluginRegistration:
    """Tests for plugin registration."""

    def test_all_new_plugins_registered(self):
        """Test that all new plugins are registered."""
        from metrics.base import MetricPluginRegistry
        
        plugins = MetricPluginRegistry.list_plugins()
        
        assert "VaRCVaR" in plugins
        assert "ReturnMetrics" in plugins
        assert "AdvancedRatios" in plugins
        assert "DrawdownExtended" in plugins
        assert "VolatilityMetrics" in plugins

    def test_create_plugins_via_registry(self):
        """Test creating plugins via registry."""
        from metrics.base import MetricPluginRegistry
        
        var_plugin = MetricPluginRegistry.create("VaRCVaR", "1.0.0")
        assert var_plugin is not None
        assert var_plugin.name == "VaRCVaR"
        
        return_plugin = MetricPluginRegistry.create("ReturnMetrics", "1.0.0")
        assert return_plugin is not None


class TestMetricValues:
    """Tests for correctness of metric values."""

    def test_var_is_negative_for_losses(self):
        """Test that VaR is typically negative (representing losses)."""
        trades_df = pd.DataFrame({
            "pnl": [-100, -50, 20, -30, 10, -80, 40, -20, 5, -60]
        })
        
        plugin = VaRCVaR()
        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        
        # With mostly negative trades, VaR at 95% should be negative
        if metrics["var_95"] is not None:
            assert metrics["var_95"] < 0

    def test_cvar_worse_than_var(self):
        """Test that CVaR (Expected Shortfall) is worse than VaR."""
        trades_df = pd.DataFrame({
            "pnl": [-100, -50, 20, -30, 10, -80, 40, -20, 5, -60]
        })
        
        plugin = VaRCVaR()
        metrics = plugin.compute(trades_df, initial_capital=10000.0)
        
        # CVaR should be less than or equal to VaR (more negative = worse)
        if metrics["var_95"] is not None and metrics["cvar_95"] is not None:
            assert metrics["cvar_95"] <= metrics["var_95"]

    def test_volatility_scales_with_std(self):
        """Test that volatility scales with standard deviation."""
        # Low volatility trades
        low_vol_df = pd.DataFrame({"pnl": [10, 11, 10, 9, 10, 11, 10, 9, 10, 11]})
        
        # High volatility trades
        high_vol_df = pd.DataFrame({"pnl": [100, -50, 80, -40, 60, -30, 90, -60, 70, -45]})
        
        plugin = VolatilityMetrics()
        low_metrics = plugin.compute(low_vol_df, initial_capital=10000.0)
        high_metrics = plugin.compute(high_vol_df, initial_capital=10000.0)
        
        assert high_metrics["volatility_daily"] > low_metrics["volatility_daily"]

