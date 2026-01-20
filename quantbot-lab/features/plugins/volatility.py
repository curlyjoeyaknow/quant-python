"""Volatility indicators FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class Volatility(FeaturePlugin):
    """Volatility indicators.

    Computes rolling volatility (standard deviation of returns).
    """

    def __init__(self, name: str = "Volatility", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize Volatility plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - window: Rolling window size (default: 20)
                - column: Column to compute volatility on (default: 'close')
                - output_column: Output column name (default: 'volatility_{window}')
        """
        super().__init__(name, version, params)
        self.window = self.params.get("window", 20)
        self.column = self.params.get("column", "close")
        self.output_column = self.params.get("output_column", f"volatility_{self.window}")
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate Volatility parameters."""
        if self.window <= 1:
            raise ValueError(f"Volatility window must be > 1, got {self.window}")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute volatility for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with volatility column
        """
        # Get window + 1 rows (need previous value for returns)
        window_size = self.window + 1
        window_df = context.get_window(window_size, columns=[self.column])

        # Check if we have enough data
        if len(window_df) < window_size:
            # Not enough data - return NaN
            volatility_value = pd.NA
        else:
            # Calculate returns
            prices = window_df[self.column].values
            returns = pd.Series(prices).pct_change().dropna()

            # Calculate rolling volatility (std of returns)
            if len(returns) >= self.window:
                volatility_value = returns.tail(self.window).std()
            else:
                volatility_value = returns.std() if len(returns) > 1 else pd.NA

        return pd.DataFrame({self.output_column: [volatility_value]}, index=[context.current_index])

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return [self.output_column]

