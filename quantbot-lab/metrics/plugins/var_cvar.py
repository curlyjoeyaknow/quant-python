"""Value at Risk (VaR) and Conditional VaR (CVaR) metric plugins.

Implements:
- VaR at configurable confidence level (default 95%)
- CVaR (Expected Shortfall) at configurable confidence level
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from metrics.base import MetricPlugin, MetricPluginRegistry

logger = logging.getLogger(__name__)


class VaRCVaR(MetricPlugin):
    """Value at Risk and Conditional VaR metric plugin.

    Computes:
    - var_95: Value at Risk at 95% confidence (5th percentile of returns)
    - var_99: Value at Risk at 99% confidence (1st percentile of returns)
    - cvar_95: Conditional VaR at 95% (Expected Shortfall)
    - cvar_99: Conditional VaR at 99% (Expected Shortfall)

    Parameters:
    - confidence_levels: List of confidence levels (default: [0.95, 0.99])
    """

    def __init__(
        self,
        name: str = "VaRCVaR",
        version: str = "1.0.0",
        params: Optional[dict[str, Any]] = None,
    ):
        """Initialize VaRCVaR plugin."""
        super().__init__(name, version, params)
        self.confidence_levels = self.params.get("confidence_levels", [0.95, 0.99])

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute VaR and CVaR metrics.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (unused)
            initial_capital: Initial capital

        Returns:
            Dictionary with VaR and CVaR metrics
        """
        metrics = {}

        if trades_df.empty or "pnl" not in trades_df.columns:
            # Return None for all metrics if no trades
            for level in self.confidence_levels:
                pct = int(level * 100)
                metrics[f"var_{pct}"] = None
                metrics[f"cvar_{pct}"] = None
            return metrics

        # Get returns (P&L as percentage of capital)
        pnl_series = trades_df["pnl"].dropna()

        if len(pnl_series) < 2:
            for level in self.confidence_levels:
                pct = int(level * 100)
                metrics[f"var_{pct}"] = None
                metrics[f"cvar_{pct}"] = None
            return metrics

        # Convert to returns
        returns = pnl_series / initial_capital

        for level in self.confidence_levels:
            pct = int(level * 100)
            alpha = 1 - level  # e.g., 0.05 for 95% confidence

            # VaR: percentile of returns (negative values indicate losses)
            var = np.percentile(returns, alpha * 100)
            metrics[f"var_{pct}"] = round(float(var), 6)

            # CVaR: mean of returns below VaR (Expected Shortfall)
            cvar_returns = returns[returns <= var]
            if len(cvar_returns) > 0:
                cvar = float(np.mean(cvar_returns))
            else:
                cvar = var  # If no returns below VaR, use VaR
            metrics[f"cvar_{pct}"] = round(cvar, 6)

        return metrics


# Register plugin
MetricPluginRegistry.register("VaRCVaR", VaRCVaR)

