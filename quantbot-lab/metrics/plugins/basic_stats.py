"""BasicStats metric plugin.

Computes basic trade statistics: win rate, total P&L, avg P&L, etc.
"""

import logging
from typing import Any, Optional

import pandas as pd

from metrics.base import MetricPlugin

logger = logging.getLogger(__name__)


class BasicStats(MetricPlugin):
    """Computes basic trade statistics.

    Metrics computed:
    - total_trades: Total number of trades
    - winning_trades: Number of winning trades
    - losing_trades: Number of losing trades
    - win_rate: Percentage of winning trades
    - total_pnl: Total profit/loss
    - avg_pnl: Average profit/loss per trade
    - avg_win: Average profit on winning trades
    - avg_loss: Average loss on losing trades
    - largest_win: Largest single win
    - largest_loss: Largest single loss
    - profit_factor: Ratio of gross profits to gross losses
    """

    def __init__(
        self, name: str = "BasicStats", version: str = "1.0.0", params: dict[str, Any] = None
    ):
        """Initialize BasicStats plugin.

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
        """Compute basic trade statistics.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (not used)
            initial_capital: Initial capital (not used)

        Returns:
            Dictionary of metrics
        """
        if trades_df.empty:
            return self._empty_metrics()

        # Filter out incomplete trades (support legacy "reason" column)
        reason_col = "exit_reason" if "exit_reason" in trades_df.columns else (
            "reason" if "reason" in trades_df.columns else None
        )
        complete_trades = (
            trades_df[trades_df[reason_col] != "incomplete"] if reason_col else trades_df
        )

        if complete_trades.empty:
            return self._empty_metrics()

        # Basic counts
        total_trades = len(complete_trades)
        winning_trades = len(complete_trades[complete_trades["pnl"] > 0])
        losing_trades = len(complete_trades[complete_trades["pnl"] < 0])
        breakeven_trades = len(complete_trades[complete_trades["pnl"] == 0])

        # Win rate
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0.0

        # P&L metrics
        total_pnl = complete_trades["pnl"].sum()
        avg_pnl = complete_trades["pnl"].mean()

        # Winning trades metrics
        wins = complete_trades[complete_trades["pnl"] > 0]
        if not wins.empty:
            avg_win = wins["pnl"].mean()
            largest_win = wins["pnl"].max()
            gross_profit = wins["pnl"].sum()
        else:
            avg_win = 0.0
            largest_win = 0.0
            gross_profit = 0.0

        # Losing trades metrics
        losses = complete_trades[complete_trades["pnl"] < 0]
        if not losses.empty:
            avg_loss = losses["pnl"].mean()
            largest_loss = losses["pnl"].min()
            gross_loss = abs(losses["pnl"].sum())
        else:
            avg_loss = 0.0
            largest_loss = 0.0
            gross_loss = 0.0

        # Profit factor
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float("inf")

        # Average trade duration
        if "duration_seconds" in complete_trades.columns:
            avg_duration_seconds = complete_trades["duration_seconds"].mean()
        else:
            avg_duration_seconds = 0.0

        return {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "breakeven_trades": breakeven_trades,
            "win_rate": round(win_rate, 2),
            "total_pnl": round(total_pnl, 2),
            "avg_pnl": round(avg_pnl, 2),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "largest_win": round(largest_win, 2),
            "largest_loss": round(largest_loss, 2),
            "gross_profit": round(gross_profit, 2),
            "gross_loss": round(gross_loss, 2),
            "profit_factor": round(profit_factor, 2) if profit_factor != float("inf") else None,
            "avg_duration_seconds": round(avg_duration_seconds, 2),
        }

    def _empty_metrics(self) -> dict[str, Any]:
        """Return empty metrics for no trades.

        Returns:
            Dictionary with zero/null metrics
        """
        return {
            "total_trades": 0,
            "winning_trades": 0,
            "losing_trades": 0,
            "breakeven_trades": 0,
            "win_rate": 0.0,
            "total_pnl": 0.0,
            "avg_pnl": 0.0,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "largest_win": 0.0,
            "largest_loss": 0.0,
            "gross_profit": 0.0,
            "gross_loss": 0.0,
            "profit_factor": None,
            "avg_duration_seconds": 0.0,
        }

