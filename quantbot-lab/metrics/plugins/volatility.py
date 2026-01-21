"""Volatility metrics plugin.

Implements:
- Annualized volatility
- Daily volatility
- Rolling volatility
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from metrics.base import MetricPlugin, MetricPluginRegistry

logger = logging.getLogger(__name__)


class VolatilityMetrics(MetricPlugin):
    """Volatility metrics plugin.

    Computes:
    - volatility_annual: Annualized volatility of returns
    - volatility_daily: Daily volatility of returns
    - volatility_monthly: Monthly volatility of returns

    Parameters:
    - trading_days_per_year: Number of trading days per year (default: 252)
    """

    def __init__(
        self,
        name: str = "VolatilityMetrics",
        version: str = "1.0.0",
        params: Optional[dict[str, Any]] = None,
    ):
        """Initialize VolatilityMetrics plugin."""
        super().__init__(name, version, params)
        self.trading_days_per_year = self.params.get("trading_days_per_year", 252)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute volatility metrics.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (unused)
            initial_capital: Initial capital

        Returns:
            Dictionary with volatility metrics
        """
        metrics = {
            "volatility_annual": 0.0,
            "volatility_daily": 0.0,
            "volatility_monthly": 0.0,
        }

        if trades_df.empty or "pnl" not in trades_df.columns:
            return metrics

        # Get returns
        pnl_series = trades_df["pnl"].dropna()
        if len(pnl_series) < 2:
            return metrics

        returns = pnl_series / initial_capital

        # Daily volatility (standard deviation of returns)
        daily_vol = returns.std()
        metrics["volatility_daily"] = round(float(daily_vol * 100), 4)

        # Annualized volatility (assuming each trade is roughly daily)
        annual_vol = daily_vol * np.sqrt(self.trading_days_per_year)
        metrics["volatility_annual"] = round(float(annual_vol * 100), 4)

        # Monthly volatility (assuming 21 trading days per month)
        monthly_vol = daily_vol * np.sqrt(21)
        metrics["volatility_monthly"] = round(float(monthly_vol * 100), 4)

        return metrics


# Register plugin
MetricPluginRegistry.register("VolatilityMetrics", VolatilityMetrics)

