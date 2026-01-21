"""BreakoutAboveHigh SignalPlugin.

Generates ENTER signal when price breaks above prior high.
"""

from typing import Any, Dict, List

from features.time_fence import TimeFenceContext
from signals.base import Signal, SignalPlugin, SignalType


class BreakoutAboveHigh(SignalPlugin):
    """Signal plugin that detects breakout above prior high.

    Generates ENTER signal when:
    - Current high > max(high) over lookback window
    """

    def __init__(
        self, name: str = "BreakoutAboveHigh", version: str = "1.0.0", params: Dict[str, Any] = None
    ):
        """Initialize BreakoutAboveHigh plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - lookback: Lookback window for prior high (default: 20)
                - high_column: Column for high price (default: 'high')
        """
        super().__init__(name, version, params)
        self.lookback = self.params.get("lookback", 20)
        self.high_column = self.params.get("high_column", "high")
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate parameters."""
        if self.lookback <= 0:
            raise ValueError(f"lookback must be > 0, got {self.lookback}")
        if not self.high_column:
            raise ValueError("high_column must be specified")

    def generate(self, context: TimeFenceContext) -> List[Signal]:
        """Generate signals for current timestamp.

        Args:
            context: TimeFenceContext

        Returns:
            List of signals (empty or single ENTER signal)
        """
        # Need at least lookback + 1 rows to detect breakout
        if context.current_index < self.lookback:
            return []

        current_row = context.current_row

        # Get lookback window (excluding current row)
        window_df = context.get_window(self.lookback + 1, columns=[self.high_column])

        if len(window_df) < self.lookback + 1:
            return []

        # Get prior high (excluding current row)
        prior_highs = window_df[self.high_column].iloc[:-1]
        prior_high = prior_highs.max()

        # Get current high
        current_high = window_df[self.high_column].iloc[-1]

        # Check for breakout
        if current_high > prior_high:
            timestamp = context.current_timestamp
            return [
                Signal(
                    signal_type=SignalType.ENTER,
                    timestamp=timestamp,
                    params={
                        "current_high": current_high,
                        "prior_high": prior_high,
                        "breakout_amount": current_high - prior_high,
                        "reason": "breakout_above_prior_high",
                    },
                )
            ]

        return []

