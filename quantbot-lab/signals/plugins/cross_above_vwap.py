"""CrossAboveVWAP SignalPlugin.

Generates ENTER signal when price crosses above VWAP.
"""

from typing import Any, Dict, List

from features.time_fence import TimeFenceContext
from signals.base import Signal, SignalPlugin, SignalType


class CrossAboveVWAP(SignalPlugin):
    """Signal plugin that detects price crossing above VWAP.

    Generates ENTER signal when:
    - Previous candle: close <= VWAP
    - Current candle: close > VWAP
    """

    def __init__(
        self, name: str = "CrossAboveVWAP", version: str = "1.0.0", params: Dict[str, Any] = None
    ):
        """Initialize CrossAboveVWAP plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - price_column: Column for price (default: 'close')
                - vwap_column: Column for VWAP (default: 'vwap_20')
        """
        super().__init__(name, version, params)
        self.price_column = self.params.get("price_column", "close")
        self.vwap_column = self.params.get("vwap_column", "vwap_20")
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate parameters."""
        if not self.price_column or not self.vwap_column:
            raise ValueError("price_column and vwap_column must be specified")

    def generate(self, context: TimeFenceContext) -> List[Signal]:
        """Generate signals for current timestamp.

        Args:
            context: TimeFenceContext

        Returns:
            List of signals (empty or single ENTER signal)
        """
        # Need at least 2 rows to detect crossover
        if context.current_index < 1:
            return []

        # Get current and previous rows
        current_row = context.current_row
        window_df = context.get_window(2, columns=[self.price_column, self.vwap_column])

        if len(window_df) < 2:
            return []

        # Check if required columns exist
        if self.vwap_column not in window_df.columns:
            # VWAP not computed yet
            return []

        prev_price = window_df[self.price_column].iloc[-2]
        prev_vwap = window_df[self.vwap_column].iloc[-2]
        curr_price = window_df[self.price_column].iloc[-1]
        curr_vwap = window_df[self.vwap_column].iloc[-1]

        # Check for crossover: prev <= VWAP and curr > VWAP
        if prev_price <= prev_vwap and curr_price > curr_vwap:
            timestamp = context.current_timestamp
            return [
                Signal(
                    signal_type=SignalType.ENTER,
                    timestamp=timestamp,
                    params={
                        "price": curr_price,
                        "vwap": curr_vwap,
                        "reason": "price_crossed_above_vwap",
                    },
                )
            ]

        return []

