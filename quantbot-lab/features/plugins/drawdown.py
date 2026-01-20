"""Drawdown-from-peak FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class DrawdownFromPeak(FeaturePlugin):
    """Drawdown-from-peak indicator.

    Computes current drawdown from the running peak price.
    Drawdown = (current_price - peak_price) / peak_price
    """

    def __init__(self, name: str = "DrawdownFromPeak", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize DrawdownFromPeak plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - lookback: Lookback window for peak (default: None = all history)
                - column: Column to compute drawdown on (default: 'close')
                - output_column: Output column name (default: 'drawdown_from_peak')
        """
        super().__init__(name, version, params)
        self.lookback = self.params.get("lookback", None)
        self.column = self.params.get("column", "close")
        self.output_column = self.params.get("output_column", "drawdown_from_peak")
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate DrawdownFromPeak parameters."""
        if self.lookback is not None and self.lookback <= 0:
            raise ValueError(f"lookback must be > 0, got {self.lookback}")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute drawdown from peak for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with drawdown column
        """
        # Get history (all available or lookback window)
        # Get maximum available history by requesting a large window
        max_history = context.current_index + 1
        if self.lookback is None:
            # Use all available history
            history_df = context.get_history(max_history, columns=[self.column])
        else:
            history_df = context.get_history(min(self.lookback, max_history), columns=[self.column])

        if len(history_df) == 0:
            return pd.DataFrame({self.output_column: [pd.NA]}, index=[context.current_index])

        prices = history_df[self.column].values
        current_price = prices[-1]

        # Find peak price in history
        peak_price = prices.max()

        # Calculate drawdown
        if peak_price > 0:
            drawdown = (current_price - peak_price) / peak_price
        else:
            drawdown = 0.0

        return pd.DataFrame({self.output_column: [drawdown]}, index=[context.current_index])

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return [self.output_column]

