"""Simple Moving Average (SMA) FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class SMA(FeaturePlugin):
    """Simple Moving Average indicator.

    Computes SMA over a configurable window size.
    """

    def __init__(self, name: str = "SMA", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize SMA plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - window: Window size for SMA (default: 20)
                - column: Column to compute SMA on (default: 'close')
                - output_column: Output column name (default: 'sma_{window}')
        """
        super().__init__(name, version, params)
        self.window = self.params.get("window", 20)
        self.column = self.params.get("column", "close")
        self.output_column = self.params.get("output_column", f"sma_{self.window}")
        # Validate after setting attributes
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate SMA parameters."""
        if self.window <= 0:
            raise ValueError(f"SMA window must be > 0, got {self.window}")
        if not isinstance(self.window, int):
            raise ValueError(f"SMA window must be integer, got {type(self.window)}")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute SMA for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with SMA column
        """
        # Get window of data
        window_df = context.get_window(self.window, columns=[self.column])

        # Check if we have enough data
        if len(window_df) < self.window:
            # Not enough data - return NaN
            sma_value = pd.NA
        else:
            # Compute SMA
            sma_value = window_df[self.column].mean()

        # Return as DataFrame with single row
        return pd.DataFrame({self.output_column: [sma_value]}, index=[context.current_index])

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return [self.output_column]

