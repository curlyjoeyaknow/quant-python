"""SortinoRatio metric plugin.

Computes Sortino ratio from trade returns (focuses on downside deviation).
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from metrics.base import MetricPlugin

logger = logging.getLogger(__name__)


class SortinoRatio(MetricPlugin):
    """Computes Sortino ratio.

    Sortino Ratio = (Mean Return - Target Return) / Downside Deviation

    Unlike Sharpe ratio, Sortino only penalizes downside volatility.

    Metrics computed:
    - sortino_ratio: Annualized Sortino ratio
    - downside_deviation: Standard deviation of negative returns
    """

    def __init__(
        self, name: str = "SortinoRatio", version: str = "1.0.0", params: dict[str, Any] = None
    ):
        """Initialize SortinoRatio plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - target_return: Target return (default: 0.0)
                - periods_per_year: Number of trading periods per year (default: 252)
        """
        super().__init__(name, version, params)
        self.target_return = self.params.get("target_return", 0.0)
        self.periods_per_year = self.params.get("periods_per_year", 252)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute Sortino ratio.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (not used)
            initial_capital: Initial capital (not used)

        Returns:
            Dictionary of metrics
        """
        if trades_df.empty or "pnl_pct" not in trades_df.columns:
            return {
                "sortino_ratio": None,
                "downside_deviation": 0.0,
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
                "sortino_ratio": None,
                "downside_deviation": 0.0,
            }

        # Get returns (as percentages)
        returns = complete_trades["pnl_pct"].values

        # Calculate mean return
        mean_return = np.mean(returns)

        # Calculate downside deviation (only negative returns)
        downside_returns = returns[returns < self.target_return]

        if len(downside_returns) == 0:
            # No negative returns
            return {
                "sortino_ratio": None,
                "downside_deviation": 0.0,
            }

        # Downside deviation
        downside_deviation = np.sqrt(np.mean((downside_returns - self.target_return) ** 2))

        # Calculate Sortino ratio
        if downside_deviation == 0:
            sortino_ratio = None
        else:
            # Annualize the Sortino ratio
            sortino_ratio = (
                (mean_return - self.target_return)
                / downside_deviation
                * np.sqrt(self.periods_per_year)
            )

        return {
            "sortino_ratio": round(sortino_ratio, 4) if sortino_ratio is not None else None,
            "downside_deviation": round(downside_deviation, 6),
        }

