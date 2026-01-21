"""Latency Model execution - simulates entry delay.

This execution model simulates execution latency by introducing delays
before orders are executed.
"""

from typing import Any, Dict, Optional

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState
from signals.base import Signal


class LatencyModel(ExecutionPolicyPlugin):
    """Latency execution model - simulates entry delay.

    Simulates the delay between signal generation and order execution.
    In real trading, there's always some latency (network, exchange processing, etc.).

    Parameters:
    - latency_candles: Number of candles to delay execution (e.g., 1 = next candle)
    """

    def __init__(
        self,
        name: str = "LatencyModel",
        version: str = "1.0.0",
        priority: int = 100,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize LatencyModel execution model.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        self.latency_candles = self.params.get("latency_candles", 1)
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate parameters."""
        if self.latency_candles < 0:
            raise ValueError(f"latency_candles must be non-negative, got {self.latency_candles}")

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: list[Signal],
    ) -> list[TradeEvent]:
        """Execute with latency model.

        Args:
            state: Current position state
            candle: Current candle (OHLC)
            signals: Active signals

        Returns:
            List of trade events (latency is typically handled by fill models,
            but this model can track latency events)
        """
        # Latency is typically handled by fill models (e.g., LatencyFill)
        # This execution model exists for documentation/configuration purposes
        return []

