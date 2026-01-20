"""VWAP (Volume Weighted Average Price) FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class VWAP(FeaturePlugin):
    """VWAP (Volume Weighted Average Price) indicator.

    Computes volume-weighted average price over a rolling window.
    VWAP = sum(price * volume) / sum(volume)
    """

    def __init__(self, name: str = "VWAP", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize VWAP plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - window: Rolling window size (default: 20)
                - price_column: Column for price (default: 'close')
                - volume_column: Column for volume (default: 'volume')
                - output_column: Output column name (default: 'vwap_{window}')
        """
        super().__init__(name, version, params)
        self.window = self.params.get("window", 20)
        self.price_column = self.params.get("price_column", "close")
        self.volume_column = self.params.get("volume_column", "volume")
        self.output_column = self.params.get("output_column", f"vwap_{self.window}")
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate VWAP parameters."""
        if self.window <= 0:
            raise ValueError(f"VWAP window must be > 0, got {self.window}")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute VWAP for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with VWAP column
        """
        # Get window of data
        window_df = context.get_window(self.window, columns=[self.price_column, self.volume_column])

        # Check if we have enough data
        if len(window_df) < self.window:
            # Not enough data - return NaN
            vwap_value = pd.NA
        else:
            # Calculate VWAP: sum(price * volume) / sum(volume)
            prices = window_df[self.price_column].values
            volumes = window_df[self.volume_column].values

            # Avoid division by zero
            total_volume = volumes.sum()
            if total_volume > 0:
                vwap_value = (prices * volumes).sum() / total_volume
            else:
                vwap_value = prices.mean()  # Fallback to simple average

        return pd.DataFrame({self.output_column: [vwap_value]}, index=[context.current_index])

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return [self.output_column]

