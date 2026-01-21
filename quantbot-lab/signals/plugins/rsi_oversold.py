"""RSIOversold SignalPlugin.

Generates REENTER_ARM signal when RSI is oversold.
"""

from typing import Any, Dict, List

from features.time_fence import TimeFenceContext
from signals.base import Signal, SignalPlugin, SignalType


class RSIOversold(SignalPlugin):
    """Signal plugin that detects RSI oversold condition.

    Generates REENTER_ARM signal when:
    - RSI < threshold (default: 30)
    """

    def __init__(
        self, name: str = "RSIOversold", version: str = "1.0.0", params: Dict[str, Any] = None
    ):
        """Initialize RSIOversold plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - rsi_column: Column for RSI (default: 'rsi_14')
                - threshold: Oversold threshold (default: 30)
        """
        super().__init__(name, version, params)
        self.rsi_column = self.params.get("rsi_column", "rsi_14")
        self.threshold = self.params.get("threshold", 30)
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate parameters."""
        if not self.rsi_column:
            raise ValueError("rsi_column must be specified")
        if self.threshold <= 0 or self.threshold >= 100:
            raise ValueError(f"threshold must be between 0 and 100, got {self.threshold}")

    def generate(self, context: TimeFenceContext) -> List[Signal]:
        """Generate signals for current timestamp.

        Args:
            context: TimeFenceContext

        Returns:
            List of signals (empty or single REENTER_ARM signal)
        """
        current_row = context.current_row

        # Check if RSI column exists
        if self.rsi_column not in current_row.index:
            # RSI not computed yet
            return []

        rsi_value = current_row[self.rsi_column]

        # Check for oversold condition
        if rsi_value < self.threshold:
            timestamp = context.current_timestamp
            return [
                Signal(
                    signal_type=SignalType.REENTER_ARM,
                    timestamp=timestamp,
                    params={
                        "rsi": rsi_value,
                        "threshold": self.threshold,
                        "reason": "rsi_oversold",
                    },
                )
            ]

        return []

