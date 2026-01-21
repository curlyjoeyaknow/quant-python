"""Scoring functions for optimization."""

import logging
from typing import Any, Dict

import pandas as pd

logger = logging.getLogger(__name__)


class HardContractScorer:
    """Hard contract scoring function for policy optimization.
    
    Implements a scoring function with hard constraints:
    - Must meet minimum trade count
    - Must meet minimum win rate
    - Must not exceed maximum drawdown
    - Score based on risk-adjusted return
    """

    def __init__(
        self,
        min_trades: int = 10,
        min_win_rate: float = 0.40,
        max_drawdown: float = 0.30,
        return_weight: float = 1.0,
        risk_weight: float = 1.0,
    ):
        """Initialize HardContractScorer.

        Args:
            min_trades: Minimum number of trades required
            min_win_rate: Minimum win rate required (0-1)
            max_drawdown: Maximum drawdown allowed (0-1)
            return_weight: Weight for return component
            risk_weight: Weight for risk component
        """
        self.min_trades = min_trades
        self.min_win_rate = min_win_rate
        self.max_drawdown = max_drawdown
        self.return_weight = return_weight
        self.risk_weight = risk_weight

    def score(self, results_df: pd.DataFrame) -> float:
        """Calculate score for results.

        Args:
            results_df: DataFrame with backtest results

        Returns:
            Score (higher is better), -inf if constraints not met
        """
        if results_df.empty:
            return -float("inf")

        # Extract metrics
        num_trades = results_df.get("num_trades", pd.Series([0])).iloc[0]
        win_rate = results_df.get("win_rate", pd.Series([0])).iloc[0]
        total_return = results_df.get("total_return_pct", pd.Series([0])).iloc[0]
        max_dd = abs(results_df.get("max_drawdown", pd.Series([0])).iloc[0])
        sharpe = results_df.get("sharpe_ratio", pd.Series([0])).iloc[0]

        # Check hard constraints
        if num_trades < self.min_trades:
            logger.debug(f"Failed constraint: num_trades {num_trades} < {self.min_trades}")
            return -float("inf")

        if win_rate < self.min_win_rate:
            logger.debug(f"Failed constraint: win_rate {win_rate:.2%} < {self.min_win_rate:.2%}")
            return -float("inf")

        if max_dd > self.max_drawdown:
            logger.debug(f"Failed constraint: max_drawdown {max_dd:.2%} > {self.max_drawdown:.2%}")
            return -float("inf")

        # Calculate score: risk-adjusted return
        # Use Sharpe ratio if available, otherwise return/drawdown ratio
        if sharpe != 0:
            score = sharpe
        else:
            score = total_return / max_dd if max_dd > 0 else total_return

        # Apply weights
        score = score * self.return_weight

        return float(score)

    def get_constraints(self) -> Dict[str, Any]:
        """Get constraints dictionary."""
        return {
            "min_trades": self.min_trades,
            "min_win_rate": self.min_win_rate,
            "max_drawdown": self.max_drawdown,
        }


class SharpeRatioScorer:
    """Simple Sharpe ratio scorer."""

    def score(self, results_df: pd.DataFrame) -> float:
        """Score based on Sharpe ratio."""
        if results_df.empty:
            return -float("inf")

        sharpe = results_df.get("sharpe_ratio", pd.Series([0])).iloc[0]
        return float(sharpe)


class ReturnToDrawdownScorer:
    """Return to drawdown ratio scorer."""

    def score(self, results_df: pd.DataFrame) -> float:
        """Score based on return/drawdown ratio."""
        if results_df.empty:
            return -float("inf")

        total_return = results_df.get("total_return_pct", pd.Series([0])).iloc[0]
        max_dd = abs(results_df.get("max_drawdown", pd.Series([1])).iloc[0])

        if max_dd == 0:
            return total_return if total_return > 0 else -float("inf")

        return total_return / max_dd


class ProfitFactorScorer:
    """Profit factor scorer."""

    def score(self, results_df: pd.DataFrame) -> float:
        """Score based on profit factor."""
        if results_df.empty:
            return -float("inf")

        profit_factor = results_df.get("profit_factor", pd.Series([0])).iloc[0]
        return float(profit_factor)

