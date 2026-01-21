"""Return metrics plugin.

Implements:
- Total return (absolute and percentage)
- Annualized return
- CAGR (Compound Annual Growth Rate)
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from metrics.base import MetricPlugin, MetricPluginRegistry

logger = logging.getLogger(__name__)


class ReturnMetrics(MetricPlugin):
    """Return metrics plugin.

    Computes:
    - total_return: Absolute total return
    - total_return_pct: Total return as percentage
    - annualized_return: Annualized return (assuming 252 trading days)
    - cagr: Compound Annual Growth Rate

    Parameters:
    - trading_days_per_year: Number of trading days per year (default: 252)
    """

    def __init__(
        self,
        name: str = "ReturnMetrics",
        version: str = "1.0.0",
        params: Optional[dict[str, Any]] = None,
    ):
        """Initialize ReturnMetrics plugin."""
        super().__init__(name, version, params)
        self.trading_days_per_year = self.params.get("trading_days_per_year", 252)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute return metrics.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (unused)
            initial_capital: Initial capital

        Returns:
            Dictionary with return metrics
        """
        metrics = {
            "total_return": 0.0,
            "total_return_pct": 0.0,
            "annualized_return": 0.0,
            "cagr": 0.0,
        }

        if trades_df.empty or "pnl" not in trades_df.columns:
            return metrics

        # Total return
        total_pnl = trades_df["pnl"].sum()
        metrics["total_return"] = round(float(total_pnl), 2)
        metrics["total_return_pct"] = round(float(total_pnl / initial_capital * 100), 4)

        # Calculate trading period
        if "entry_timestamp" in trades_df.columns and "exit_timestamp" in trades_df.columns:
            first_entry = pd.to_datetime(trades_df["entry_timestamp"].min())
            last_exit = pd.to_datetime(trades_df["exit_timestamp"].max())
            
            if pd.notna(first_entry) and pd.notna(last_exit):
                trading_days = (last_exit - first_entry).days
                years = trading_days / 365.25

                if years > 0:
                    # Annualized return (simple)
                    total_return_pct = total_pnl / initial_capital
                    annualized = total_return_pct / years
                    metrics["annualized_return"] = round(float(annualized * 100), 4)

                    # CAGR
                    final_capital = initial_capital + total_pnl
                    if final_capital > 0 and initial_capital > 0:
                        cagr = (final_capital / initial_capital) ** (1 / years) - 1
                        metrics["cagr"] = round(float(cagr * 100), 4)

        return metrics


# Register plugin
MetricPluginRegistry.register("ReturnMetrics", ReturnMetrics)

