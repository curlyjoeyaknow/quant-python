"""Relative Strength Index (RSI) FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class RSI(FeaturePlugin):
    """Relative Strength Index indicator.

    Computes RSI over a configurable window (default: 14).
    RSI = 100 - (100 / (1 + RS))
    where RS = average gain / average loss over window
    """

    def __init__(self, name: str = "RSI", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize RSI plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - window: Window size for RSI (default: 14)
                - column: Column to compute RSI on (default: 'close')
                - output_column: Output column name (default: 'rsi_{window}')
        """
        super().__init__(name, version, params)
        self.window = self.params.get("window", 14)
        self.column = self.params.get("column", "close")
        self.output_column = self.params.get("output_column", f"rsi_{self.window}")
        # Validate after setting attributes
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate RSI parameters."""
        if self.window <= 1:
            raise ValueError(f"RSI window must be > 1, got {self.window}")
        if not isinstance(self.window, int):
            raise ValueError(f"RSI window must be integer, got {type(self.window)}")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute RSI for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with RSI column
        """
        # Get window + 1 rows (need previous value to compute change)
        window_size = self.window + 1
        window_df = context.get_window(window_size, columns=[self.column])

        # Check if we have enough data
        if len(window_df) < window_size:
            # Not enough data - return NaN
            rsi_value = pd.NA
        else:
            # Compute price changes
            prices = window_df[self.column].values
            changes = pd.Series(prices).diff().dropna()

            # Separate gains and losses
            gains = changes.where(changes > 0, 0.0)
            losses = -changes.where(changes < 0, 0.0)

            # Calculate average gain and loss
            avg_gain = gains.tail(self.window).mean()
            avg_loss = losses.tail(self.window).mean()

            # Avoid division by zero
            if avg_loss == 0:
                rsi_value = 100.0 if avg_gain > 0 else 50.0
            else:
                rs = avg_gain / avg_loss
                rsi_value = 100.0 - (100.0 / (1.0 + rs))

        # Return as DataFrame with single row
        return pd.DataFrame({self.output_column: [rsi_value]}, index=[context.current_index])

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return [self.output_column]

