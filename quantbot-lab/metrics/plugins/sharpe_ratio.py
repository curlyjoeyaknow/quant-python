"""SharpeRatio metric plugin.

Computes Sharpe ratio from trade returns.
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from metrics.base import MetricPlugin

logger = logging.getLogger(__name__)


class SharpeRatio(MetricPlugin):
    """Computes Sharpe ratio.

    Sharpe Ratio = (Mean Return - Risk-Free Rate) / Std Dev of Returns

    Metrics computed:
    - sharpe_ratio: Annualized Sharpe ratio
    - mean_return: Mean return per trade
    - std_return: Standard deviation of returns
    """

    def __init__(
        self, name: str = "SharpeRatio", version: str = "1.0.0", params: dict[str, Any] = None
    ):
        """Initialize SharpeRatio plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - risk_free_rate: Annual risk-free rate (default: 0.0)
                - periods_per_year: Number of trading periods per year (default: 252)
        """
        super().__init__(name, version, params)
        self.risk_free_rate = self.params.get("risk_free_rate", 0.0)
        self.periods_per_year = self.params.get("periods_per_year", 252)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute Sharpe ratio.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (not used)
            initial_capital: Initial capital for return calculation

        Returns:
            Dictionary of metrics
        """
        if trades_df.empty or "pnl_pct" not in trades_df.columns:
            return {
                "sharpe_ratio": None,
                "mean_return": 0.0,
                "std_return": 0.0,
            }

        # Filter out incomplete trades (support legacy "reason" column)
        reason_col = "exit_reason" if "exit_reason" in trades_df.columns else (
            "reason" if "reason" in trades_df.columns else None
        )
        complete_trades = (
            trades_df[trades_df[reason_col] != "incomplete"] if reason_col else trades_df
        )

        if complete_trades.empty or len(complete_trades) < 2:
            return {
                "sharpe_ratio": None,
                "mean_return": 0.0,
                "std_return": 0.0,
            }

        # Get returns (as percentages)
        returns = complete_trades["pnl_pct"].values

        # Calculate mean and std
        mean_return = np.mean(returns)
        std_return = np.std(returns, ddof=1)  # Sample std dev

        # Calculate Sharpe ratio
        if std_return == 0:
            sharpe_ratio = None
        else:
            # Annualize the Sharpe ratio
            # Sharpe = (Mean Return - Risk-Free Rate) / Std Dev * sqrt(periods_per_year)
            risk_free_per_trade = self.risk_free_rate / self.periods_per_year
            sharpe_ratio = (
                (mean_return - risk_free_per_trade) / std_return * np.sqrt(self.periods_per_year)
            )

        return {
            "sharpe_ratio": round(sharpe_ratio, 4) if sharpe_ratio is not None else None,
            "mean_return": round(mean_return, 6),
            "std_return": round(std_return, 6),
        }

