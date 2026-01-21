"""Perfect Fill execution model - executes at exact price with no slippage or fees.

This is a simple execution model that represents ideal execution conditions.
"""

from typing import Any, Dict, Optional

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState
from signals.base import Signal


class PerfectFill(ExecutionPolicyPlugin):
    """Perfect execution model - no slippage, no latency, no fees.

    This execution model passes through orders unchanged, assuming perfect
    market conditions. It's useful for baseline comparisons and ideal-case scenarios.
    """

    def __init__(
        self,
        name: str = "PerfectFill",
        version: str = "1.0.0",
        priority: int = 100,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize PerfectFill execution model.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority
            params: Plugin parameters (none required)
        """
        super().__init__(name, version, priority, params)
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate parameters."""
        # No parameters required for perfect fill
        pass

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: list[Signal],
    ) -> list[TradeEvent]:
        """Execute with perfect fill model.

        Args:
            state: Current position state
            candle: Current candle (OHLC)
            signals: Active signals

        Returns:
            List of trade events (empty for perfect fill - just passes through)
        """
        # Perfect fill doesn't generate additional events
        # It's a no-op execution model - orders execute at exact price
        return []

