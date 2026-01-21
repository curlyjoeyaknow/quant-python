"""MaxDrawdown metric plugin.

Computes maximum drawdown from equity curve.
"""

import logging
from typing import Any, Optional

import pandas as pd

from metrics.base import MetricPlugin

logger = logging.getLogger(__name__)


class MaxDrawdown(MetricPlugin):
    """Computes maximum drawdown.

    Maximum drawdown is the largest peak-to-trough decline in equity.

    Metrics computed:
    - max_drawdown: Maximum drawdown (absolute value)
    - max_drawdown_pct: Maximum drawdown as percentage
    - max_drawdown_duration: Duration of maximum drawdown in trades
    - current_drawdown: Current drawdown from peak
    """

    def __init__(
        self, name: str = "MaxDrawdown", version: str = "1.0.0", params: dict[str, Any] = None
    ):
        """Initialize MaxDrawdown plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters (none required)
        """
        super().__init__(name, version, params)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute maximum drawdown.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (not used)
            initial_capital: Initial capital

        Returns:
            Dictionary of metrics
        """
        if trades_df.empty:
            return {
                "max_drawdown": 0.0,
                "max_drawdown_pct": 0.0,
                "max_drawdown_duration": 0,
                "current_drawdown": 0.0,
            }

        # Filter out incomplete trades (support legacy "reason" column)
        reason_col = "exit_reason" if "exit_reason" in trades_df.columns else (
            "reason" if "reason" in trades_df.columns else None
        )
        complete_trades = (
            trades_df[trades_df[reason_col] != "incomplete"].copy()
            if reason_col
            else trades_df.copy()
        )

        if complete_trades.empty:
            return {
                "max_drawdown": 0.0,
                "max_drawdown_pct": 0.0,
                "max_drawdown_duration": 0,
                "current_drawdown": 0.0,
            }

        # Build equity curve
        complete_trades = complete_trades.sort_values("exit_timestamp").reset_index(drop=True)
        equity = initial_capital + complete_trades["pnl"].cumsum()
        equity = pd.concat([pd.Series([initial_capital]), equity]).reset_index(drop=True)

        # Calculate running maximum
        running_max = equity.expanding().max()

        # Calculate drawdown
        drawdown = equity - running_max
        drawdown_pct = (drawdown / running_max) * 100

        # Find maximum drawdown
        max_dd_idx = drawdown.idxmin()
        max_drawdown = abs(drawdown[max_dd_idx])
        max_drawdown_pct = abs(drawdown_pct[max_dd_idx])

        # Calculate drawdown duration (number of trades in drawdown)
        if max_dd_idx > 0:
            # Find the peak before the max drawdown
            peak_idx = running_max[:max_dd_idx].idxmax()
            max_dd_duration = max_dd_idx - peak_idx
        else:
            max_dd_duration = 0

        # Current drawdown
        current_drawdown = abs(drawdown.iloc[-1])

        return {
            "max_drawdown": round(max_drawdown, 2),
            "max_drawdown_pct": round(max_drawdown_pct, 2),
            "max_drawdown_duration": int(max_dd_duration),
            "current_drawdown": round(current_drawdown, 2),
        }

