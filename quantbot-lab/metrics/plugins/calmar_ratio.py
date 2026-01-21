"""CalmarRatio metric plugin.

Computes Calmar ratio (return / max drawdown).
"""

import logging
from typing import Any, Optional

import pandas as pd

from metrics.base import MetricPlugin

logger = logging.getLogger(__name__)


class CalmarRatio(MetricPlugin):
    """Computes Calmar ratio.

    Calmar Ratio = Annualized Return / Maximum Drawdown

    Measures return relative to worst drawdown.

    Metrics computed:
    - calmar_ratio: Calmar ratio
    - annualized_return: Annualized return
    """

    def __init__(
        self, name: str = "CalmarRatio", version: str = "1.0.0", params: dict[str, Any] = None
    ):
        """Initialize CalmarRatio plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - periods_per_year: Number of trading periods per year (default: 252)
        """
        super().__init__(name, version, params)
        self.periods_per_year = self.params.get("periods_per_year", 252)

    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> dict[str, Any]:
        """Compute Calmar ratio.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events (not used)
            initial_capital: Initial capital

        Returns:
            Dictionary of metrics
        """
        if trades_df.empty:
            return {
                "calmar_ratio": None,
                "annualized_return": 0.0,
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
                "calmar_ratio": None,
                "annualized_return": 0.0,
            }

        # Calculate total return
        total_pnl = complete_trades["pnl"].sum()
        total_return = (total_pnl / initial_capital) * 100

        # Calculate time period (in years)
        complete_trades = complete_trades.sort_values("exit_timestamp")
        start_time = complete_trades["entry_timestamp"].min()
        end_time = complete_trades["exit_timestamp"].max()
        duration_days = (end_time - start_time).days

        if duration_days == 0:
            return {
                "calmar_ratio": None,
                "annualized_return": 0.0,
            }

        # Annualize return
        years = duration_days / 365.25
        annualized_return = (total_return / years) if years > 0 else 0.0

        # Calculate maximum drawdown
        equity = initial_capital + complete_trades["pnl"].cumsum()
        equity = pd.concat([pd.Series([initial_capital]), equity]).reset_index(drop=True)
        running_max = equity.expanding().max()
        drawdown = equity - running_max
        max_drawdown_pct = abs((drawdown / running_max).min() * 100)

        # Calculate Calmar ratio
        if max_drawdown_pct == 0:
            calmar_ratio = None
        else:
            calmar_ratio = annualized_return / max_drawdown_pct

        return {
            "calmar_ratio": round(calmar_ratio, 4) if calmar_ratio is not None else None,
            "annualized_return": round(annualized_return, 2),
        }

