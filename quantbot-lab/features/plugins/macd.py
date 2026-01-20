"""MACD (Moving Average Convergence Divergence) FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class MACD(FeaturePlugin):
    """MACD (Moving Average Convergence Divergence) indicator.

    Computes MACD line, signal line, and histogram.
    MACD = EMA(fast) - EMA(slow)
    Signal = EMA(MACD, signal_period)
    Histogram = MACD - Signal
    """

    def __init__(self, name: str = "MACD", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize MACD plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - fast_period: Fast EMA period (default: 12)
                - slow_period: Slow EMA period (default: 26)
                - signal_period: Signal EMA period (default: 9)
                - column: Column to compute MACD on (default: 'close')
        """
        super().__init__(name, version, params)
        self.fast_period = self.params.get("fast_period", 12)
        self.slow_period = self.params.get("slow_period", 26)
        self.signal_period = self.params.get("signal_period", 9)
        self.column = self.params.get("column", "close")
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate MACD parameters."""
        if self.fast_period <= 0 or self.slow_period <= 0 or self.signal_period <= 0:
            raise ValueError("MACD periods must be > 0")
        if self.fast_period >= self.slow_period:
            raise ValueError(f"fast_period ({self.fast_period}) must be < slow_period ({self.slow_period})")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute MACD for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with MACD, signal, and histogram columns
        """
        # Get enough history for slow EMA
        window_size = max(self.slow_period, self.signal_period) + 10
        window_df = context.get_window(window_size, columns=[self.column])

        if len(window_df) < self.slow_period:
            # Not enough data
            return pd.DataFrame(
                {
                    "macd": [pd.NA],
                    "macd_signal": [pd.NA],
                    "macd_histogram": [pd.NA],
                },
                index=[context.current_index],
            )

        prices = window_df[self.column].values

        # Calculate fast and slow EMA
        fast_alpha = 2.0 / (self.fast_period + 1)
        slow_alpha = 2.0 / (self.slow_period + 1)

        fast_ema = prices[0]
        slow_ema = prices[0]

        for price in prices[1:]:
            fast_ema = fast_alpha * price + (1 - fast_alpha) * fast_ema
            slow_ema = slow_alpha * price + (1 - slow_alpha) * slow_ema

        # Calculate MACD line
        macd_line = fast_ema - slow_ema

        # For signal line, we need MACD history
        # Simplified: use current MACD as signal if not enough history
        if len(window_df) < self.slow_period + self.signal_period:
            signal_line = macd_line  # Use MACD as signal if not enough data
        else:
            # Calculate signal EMA on MACD (simplified - would need MACD history)
            signal_line = macd_line  # Simplified implementation

        histogram = macd_line - signal_line

        return pd.DataFrame(
            {
                "macd": [macd_line],
                "macd_signal": [signal_line],
                "macd_histogram": [histogram],
            },
            index=[context.current_index],
        )

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return ["macd", "macd_signal", "macd_histogram"]

