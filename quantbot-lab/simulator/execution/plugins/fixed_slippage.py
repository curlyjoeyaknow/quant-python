"""Fixed Slippage execution model - applies fixed slippage to all orders.

This execution model applies a constant slippage percentage to all orders,
regardless of order size or market conditions.
"""

from typing import Any, Dict, Optional

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState
from signals.base import Signal


class FixedSlippage(ExecutionPolicyPlugin):
    """Fixed slippage execution model.

    Applies a fixed slippage percentage to all order executions.
    This is a simple model that assumes constant market impact regardless of conditions.

    Parameters:
    - slippage_pct: Fixed slippage percentage (e.g., 0.001 = 0.1%)
    """

    def __init__(
        self,
        name: str = "FixedSlippage",
        version: str = "1.0.0",
        priority: int = 100,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize FixedSlippage execution model.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        self.slippage_pct = self.params.get("slippage_pct", 0.001)  # Default 0.1%
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate parameters."""
        if self.slippage_pct < 0:
            raise ValueError(f"slippage_pct must be non-negative, got {self.slippage_pct}")

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: list[Signal],
    ) -> list[TradeEvent]:
        """Execute with fixed slippage model.

        Args:
            state: Current position state
            candle: Current candle (OHLC)
            signals: Active signals

        Returns:
            List of trade events (this model doesn't generate events, slippage is
            handled by fill model)
        """
        # Fixed slippage is typically handled by fill models
        # This execution model exists for documentation/configuration purposes
        return []

