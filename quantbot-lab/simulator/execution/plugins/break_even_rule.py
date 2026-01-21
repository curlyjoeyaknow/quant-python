"""BreakEvenRule ExecutionPolicyPlugin.

Moves stop loss to break-even after reaching profit threshold.
"""

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState, PositionStateType
from signals.base import Signal

logger = logging.getLogger(__name__)


class BreakEvenRule(ExecutionPolicyPlugin):
    """Break-even rule execution policy.

    Moves stop loss to entry price (break-even) after position reaches
    a minimum profit threshold.
    
    Features:
    - Activates after minimum profit threshold
    - Moves stop to entry price (or entry + buffer)
    - Only executes once per position
    - Priority: 15 (after trailing stop)
    
    Parameters:
    - activation_profit_pct: Minimum profit % before moving to break-even (default: 0.015 = 1.5%)
    - buffer_pct: Buffer above/below entry price (default: 0.001 = 0.1%)
    """

    def __init__(
        self,
        name: str = "BreakEvenRule",
        version: str = "1.0.0",
        priority: int = 15,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize BreakEvenRule plugin.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority (lower = higher priority)
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        
        # Extract parameters
        self.activation_profit_pct = self.params.get("activation_profit_pct", 0.015)
        self.buffer_pct = self.params.get("buffer_pct", 0.001)
        
        # Track if break-even has been set (per-position)
        self._break_even_set = False
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.activation_profit_pct <= 0:
            raise ValueError(
                f"activation_profit_pct must be positive, got {self.activation_profit_pct}"
            )
        
        if self.buffer_pct < 0:
            raise ValueError(f"buffer_pct must be non-negative, got {self.buffer_pct}")

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: List[Signal],
    ) -> List[TradeEvent]:
        """Execute break-even rule logic.

        Args:
            state: Current position state
            candle: Current candle (OHLC)
            signals: Active signals from signal layer

        Returns:
            List of TradeEvent objects
        """
        events = []
        
        # Only process if in position
        if state.state == PositionStateType.NO_POSITION:
            # Reset flag when not in position
            self._break_even_set = False
            return events
        
        # Skip if break-even already set for this position
        if self._break_even_set:
            return events
        
        # Skip if trailing stop is enabled (trailing stop takes precedence)
        if state.trailing_stop_enabled:
            return events
        
        current_price = candle["close"]
        
        # Calculate current profit percentage
        unrealized_pnl = state.get_unrealized_pnl(current_price)
        profit_pct = unrealized_pnl / state.allocated_capital
        
        # Check if profit threshold reached
        if profit_pct >= self.activation_profit_pct:
            # Calculate break-even price with buffer
            if state.state == PositionStateType.LONG:
                break_even_price = state.entry_price * (1 + self.buffer_pct)
            else:  # SHORT
                break_even_price = state.entry_price * (1 - self.buffer_pct)
            
            # Only move stop if it improves the position
            should_update = False
            if state.state == PositionStateType.LONG:
                should_update = (
                    state.stop_loss is None or break_even_price > state.stop_loss
                )
            else:  # SHORT
                should_update = (
                    state.stop_loss is None or break_even_price < state.stop_loss
                )
            
            if should_update:
                old_stop = state.stop_loss
                state.set_stop_loss(break_even_price)
                self._break_even_set = True
                
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.STOP_CHANGE,
                        timestamp=candle.name,
                        price=break_even_price,
                        params={
                            "reason": "break_even_rule",
                            "old_stop": old_stop,
                            "entry_price": state.entry_price,
                            "profit_pct": profit_pct,
                            "buffer_pct": self.buffer_pct,
                        },
                    )
                )
                
                logger.info(
                    f"Moved stop to break-even: {break_even_price:.4f} "
                    f"(profit: {profit_pct:.2%})"
                )
        
        return events

