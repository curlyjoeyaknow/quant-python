"""Advanced ratio metrics plugin.

Implements:
- Omega ratio
- Tail ratio
- Expectancy
- Payoff ratio
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from metrics.base import MetricPlugin, MetricPluginRegistry

logger = logging.getLogger(__name__)


class AdvancedRatios(MetricPlugin):
    """Advanced ratio metrics plugin.

    Computes:
    - omega_ratio: Ratio of gains to losses (probability-weighted)
    - tail_ratio: Right tail / left tail at 95th percentile
    - expectancy: Expected value per trade
    - payoff_ratio: Average win / average loss

    Parameters:
    - threshold: Return threshold for Omega ratio (default: 0.0)
    - tail_percentile: Percentile for tail ratio (default: 95)
    """

    def __init__(
        self,
        name: str = "AdvancedRatios",
        version: str = "1.0.0",
        params: Optional[dict[str, Any]] = None,
    ):
        """Initialize AdvancedRatios plugin."""
        super().__init__(name, version, params)
        self.threshold = self.params.get("threshold", 0.0)
        self.tail_percentile = self.params.get("tail_percentile", 95)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute advanced ratio metrics.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (unused)
            initial_capital: Initial capital

        Returns:
            Dictionary with advanced ratio metrics
        """
        metrics = {
            "omega_ratio": None,
            "tail_ratio": None,
            "expectancy": 0.0,
            "payoff_ratio": None,
        }

        if trades_df.empty or "pnl" not in trades_df.columns:
            return metrics

        pnl_series = trades_df["pnl"].dropna()
        if len(pnl_series) == 0:
            return metrics

        # Omega ratio: sum of gains above threshold / sum of losses below threshold
        gains = pnl_series[pnl_series > self.threshold] - self.threshold
        losses = self.threshold - pnl_series[pnl_series <= self.threshold]

        if len(losses) > 0 and losses.sum() > 0:
            omega = gains.sum() / losses.sum()
            metrics["omega_ratio"] = round(float(omega), 4)

        # Tail ratio: 95th percentile / abs(5th percentile)
        upper_tail = np.percentile(pnl_series, self.tail_percentile)
        lower_tail = np.percentile(pnl_series, 100 - self.tail_percentile)

        if lower_tail < 0:
            tail_ratio = upper_tail / abs(lower_tail)
            metrics["tail_ratio"] = round(float(tail_ratio), 4)

        # Expectancy: (win_rate * avg_win) - (loss_rate * avg_loss)
        wins = pnl_series[pnl_series > 0]
        losses = pnl_series[pnl_series < 0]

        win_rate = len(wins) / len(pnl_series) if len(pnl_series) > 0 else 0
        loss_rate = len(losses) / len(pnl_series) if len(pnl_series) > 0 else 0
        avg_win = wins.mean() if len(wins) > 0 else 0
        avg_loss = abs(losses.mean()) if len(losses) > 0 else 0

        expectancy = (win_rate * avg_win) - (loss_rate * avg_loss)
        metrics["expectancy"] = round(float(expectancy), 2)

        # Payoff ratio: average win / average loss
        if avg_loss > 0:
            payoff_ratio = avg_win / avg_loss
            metrics["payoff_ratio"] = round(float(payoff_ratio), 4)

        return metrics


# Register plugin
MetricPluginRegistry.register("AdvancedRatios", AdvancedRatios)

