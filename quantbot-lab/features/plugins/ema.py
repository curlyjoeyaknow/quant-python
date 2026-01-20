"""Exponential Moving Average (EMA) FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class EMA(FeaturePlugin):
    """Exponential Moving Average indicator.

    Computes EMA with configurable window and alpha (smoothing factor).
    """

    def __init__(self, name: str = "EMA", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize EMA plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - window: Window size for EMA (default: 20)
                - alpha: Smoothing factor (0 < alpha <= 1, default: 2/(window+1))
                - column: Column to compute EMA on (default: 'close')
                - output_column: Output column name (default: 'ema_{window}')
        """
        super().__init__(name, version, params)
        self.window = self.params.get("window", 20)
        self.alpha = self.params.get("alpha", 2.0 / (self.window + 1))
        self.column = self.params.get("column", "close")
        self.output_column = self.params.get("output_column", f"ema_{self.window}")
        # Validate after setting attributes
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate EMA parameters."""
        if self.window <= 0:
            raise ValueError(f"EMA window must be > 0, got {self.window}")
        if not (0 < self.alpha <= 1):
            raise ValueError(f"EMA alpha must be in (0, 1], got {self.alpha}")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute EMA for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with EMA column
        """
        # Get window of data
        window_df = context.get_window(self.window, columns=[self.column])

        # Check if we have enough data
        if len(window_df) < self.window:
            # Not enough data - return NaN
            ema_value = pd.NA
        else:
            # Compute EMA using exponential smoothing
            values = window_df[self.column].values
            ema_value = values[0]  # Start with first value
            for value in values[1:]:
                ema_value = self.alpha * value + (1 - self.alpha) * ema_value

        # Return as DataFrame with single row
        return pd.DataFrame({self.output_column: [ema_value]}, index=[context.current_index])

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return [self.output_column]

