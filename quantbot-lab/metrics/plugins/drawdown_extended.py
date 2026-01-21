"""Extended drawdown metrics plugin.

Implements:
- Average drawdown
- Recovery time
- Drawdown count
- Time in drawdown
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from metrics.base import MetricPlugin, MetricPluginRegistry

logger = logging.getLogger(__name__)


class DrawdownExtended(MetricPlugin):
    """Extended drawdown metrics plugin.

    Computes:
    - avg_drawdown: Average drawdown (absolute)
    - avg_drawdown_pct: Average drawdown (percentage)
    - avg_recovery_time: Average time to recover from drawdown (seconds)
    - drawdown_count: Number of drawdown periods
    - time_in_drawdown_pct: Percentage of time in drawdown

    Parameters: None
    """

    def __init__(
        self,
        name: str = "DrawdownExtended",
        version: str = "1.0.0",
        params: Optional[dict[str, Any]] = None,
    ):
        """Initialize DrawdownExtended plugin."""
        super().__init__(name, version, params)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute extended drawdown metrics.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (unused)
            initial_capital: Initial capital

        Returns:
            Dictionary with extended drawdown metrics
        """
        metrics = {
            "avg_drawdown": 0.0,
            "avg_drawdown_pct": 0.0,
            "avg_recovery_time": 0.0,
            "drawdown_count": 0,
            "time_in_drawdown_pct": 0.0,
        }

        if trades_df.empty or "pnl" not in trades_df.columns:
            return metrics

        # Build equity curve from trades
        pnl_series = trades_df["pnl"].fillna(0)
        cumulative_pnl = pnl_series.cumsum()
        equity_curve = initial_capital + cumulative_pnl

        if len(equity_curve) < 2:
            return metrics

        # Calculate running maximum
        running_max = equity_curve.expanding().max()
        drawdowns = equity_curve - running_max

        # Find drawdown periods
        in_drawdown = drawdowns < 0
        drawdown_count = 0
        drawdown_values = []
        recovery_times = []

        # Track drawdown periods
        i = 0
        while i < len(in_drawdown):
            if in_drawdown.iloc[i]:
                # Start of drawdown
                drawdown_count += 1
                start_idx = i
                min_drawdown = drawdowns.iloc[i]

                # Find end of drawdown (recovery)
                while i < len(in_drawdown) and in_drawdown.iloc[i]:
                    if drawdowns.iloc[i] < min_drawdown:
                        min_drawdown = drawdowns.iloc[i]
                    i += 1

                # Record drawdown
                drawdown_values.append(abs(min_drawdown))

                # Calculate recovery time if we have timestamps
                if "exit_timestamp" in trades_df.columns:
                    start_time = pd.to_datetime(trades_df.iloc[start_idx]["exit_timestamp"])
                    if i < len(trades_df):
                        end_time = pd.to_datetime(trades_df.iloc[i - 1]["exit_timestamp"])
                    else:
                        end_time = pd.to_datetime(trades_df.iloc[-1]["exit_timestamp"])
                    
                    if pd.notna(start_time) and pd.notna(end_time):
                        recovery_seconds = (end_time - start_time).total_seconds()
                        recovery_times.append(recovery_seconds)
            else:
                i += 1

        metrics["drawdown_count"] = drawdown_count

        if drawdown_values:
            avg_dd = np.mean(drawdown_values)
            metrics["avg_drawdown"] = round(float(avg_dd), 2)
            metrics["avg_drawdown_pct"] = round(float(avg_dd / initial_capital * 100), 4)

        if recovery_times:
            metrics["avg_recovery_time"] = round(float(np.mean(recovery_times)), 2)

        # Time in drawdown percentage
        time_in_dd = in_drawdown.sum()
        total_time = len(in_drawdown)
        if total_time > 0:
            metrics["time_in_drawdown_pct"] = round(float(time_in_dd / total_time * 100), 2)

        return metrics


# Register plugin
MetricPluginRegistry.register("DrawdownExtended", DrawdownExtended)

