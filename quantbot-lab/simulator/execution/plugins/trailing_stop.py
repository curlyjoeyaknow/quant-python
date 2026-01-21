"""TrailingStop ExecutionPolicyPlugin.

Manages trailing stop loss logic based on price movement.
"""

import logging
from typing import Any, Optional

import pandas as pd

from signals.base import Signal
from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState, PositionStateType

logger = logging.getLogger(__name__)


class TrailingStop(ExecutionPolicyPlugin):
    """Trailing stop execution policy.

    Manages trailing stop loss that moves with favorable price action.
    
    Features:
    - Activates trailing stop after minimum profit threshold
    - Updates stop price as position moves in favor
    - Generates STOP_CHANGE events when stop is updated
    - Priority: 10 (high priority - risk management)
    
    Parameters:
    - distance: Distance from current price (in price units or percentage)
    - distance_type: "absolute" or "percentage"
    - activation_profit_pct: Minimum profit % before activating trailing stop
    """

    def __init__(
        self,
        name: str = "TrailingStop",
        version: str = "1.0.0",
        priority: int = 10,
        params: Optional[dict[str, Any]] = None,
    ):
        """Initialize TrailingStop plugin.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority (lower = higher priority)
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        
        # Extract parameters
        self.distance = self.params.get("distance", 0.02)  # Default 2% or 2 units
        self.distance_type = self.params.get("distance_type", "percentage")
        self.activation_profit_pct = self.params.get("activation_profit_pct", 0.01)  # 1%
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.distance <= 0:
            raise ValueError(f"distance must be positive, got {self.distance}")
        
        if self.distance_type not in ["absolute", "percentage"]:
            raise ValueError(
                f"distance_type must be 'absolute' or 'percentage', got {self.distance_type}"
            )
        
        if self.activation_profit_pct < 0:
            raise ValueError(
                f"activation_profit_pct must be non-negative, got {self.activation_profit_pct}"
            )

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: list[Signal],
    ) -> list[TradeEvent]:
        """Execute trailing stop logic.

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
            return events
        
        current_price = candle["close"]
        
        # Check if we should activate trailing stop
        if not state.trailing_stop_enabled:
            # Calculate current profit percentage
            unrealized_pnl = state.get_unrealized_pnl(current_price)
            profit_pct = unrealized_pnl / state.allocated_capital
            
            if profit_pct >= self.activation_profit_pct:
                # Activate trailing stop
                distance = self._calculate_distance(current_price)
                state.enable_trailing_stop(distance)
                
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.STOP_CHANGE,
                        timestamp=candle.name,
                        price=state.trailing_stop_price,
                        params={
                            "reason": "trailing_stop_activated",
                            "distance": distance,
                            "profit_pct": profit_pct,
                        },
                    )
                )
                
                logger.info(
                    f"Activated trailing stop at {state.trailing_stop_price:.4f} "
                    f"(profit: {profit_pct:.2%})"
                )
        else:
            # Update trailing stop if enabled
            old_stop_price = state.trailing_stop_price
            state.update_trailing_stop(current_price)
            
            # Generate event if stop moved
            if state.trailing_stop_price != old_stop_price:
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.STOP_CHANGE,
                        timestamp=candle.name,
                        price=state.trailing_stop_price,
                        params={
                            "reason": "trailing_stop_updated",
                            "old_price": old_stop_price,
                            "new_price": state.trailing_stop_price,
                            "current_price": current_price,
                        },
                    )
                )
                
                logger.debug(
                    f"Updated trailing stop: {old_stop_price:.4f} -> {state.trailing_stop_price:.4f}"
                )
        
        return events

    def _calculate_distance(self, current_price: float) -> float:
        """Calculate trailing stop distance.

        Args:
            current_price: Current market price

        Returns:
            Trailing stop distance in price units
        """
        if self.distance_type == "percentage":
            return current_price * self.distance
        else:
            return self.distance

