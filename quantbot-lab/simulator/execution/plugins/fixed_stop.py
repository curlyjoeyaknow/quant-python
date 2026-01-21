"""FixedStop ExecutionPolicyPlugin.

Manages fixed stop loss and take profit levels.
"""

import logging
from typing import Any, Optional

import pandas as pd

from signals.base import Signal
from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState, PositionStateType

logger = logging.getLogger(__name__)


class FixedStop(ExecutionPolicyPlugin):
    """Fixed stop loss and take profit execution policy.

    Manages fixed stop loss and take profit levels that are set at entry
    and do not change unless explicitly updated by signals.
    
    Features:
    - Sets stop loss at entry (percentage or absolute)
    - Sets take profit at entry (percentage or absolute)
    - Checks if stop or target is hit on each candle
    - Generates EXIT events when stop/target is hit
    - Priority: 5 (medium-high priority - risk management)
    
    Parameters:
    - stop_loss_pct: Stop loss distance from entry (percentage, e.g., 0.05 = 5%)
    - take_profit_pct: Take profit distance from entry (percentage, e.g., 0.10 = 10%)
    - stop_type: "percentage" or "absolute"
    """

    def __init__(
        self,
        name: str = "FixedStop",
        version: str = "1.0.0",
        priority: int = 5,
        params: Optional[dict[str, Any]] = None,
    ):
        """Initialize FixedStop plugin.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority (lower = higher priority)
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        
        # Extract parameters
        self.stop_loss_pct = self.params.get("stop_loss_pct", 0.05)  # Default 5%
        self.take_profit_pct = self.params.get("take_profit_pct", 0.10)  # Default 10%
        self.stop_type = self.params.get("stop_type", "percentage")
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.stop_loss_pct <= 0:
            raise ValueError(f"stop_loss_pct must be positive, got {self.stop_loss_pct}")
        
        if self.take_profit_pct <= 0:
            raise ValueError(f"take_profit_pct must be positive, got {self.take_profit_pct}")
        
        if self.stop_type not in ["percentage", "absolute"]:
            raise ValueError(f"stop_type must be 'percentage' or 'absolute', got {self.stop_type}")

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: list[Signal],
    ) -> list[TradeEvent]:
        """Execute fixed stop logic.

        Args:
            state: Current position state
            candle: Current candle data
            signals: Active signals

        Returns:
            List of trade events (exits if stop/target hit)
        """
        events = []

        # Only process if we have a position
        if state.state == PositionStateType.NO_POSITION:
            return events

        # Check if we have entry price
        if state.entry_price is None or state.entry_price <= 0:
            logger.warning("Position has no entry price, cannot apply fixed stop")
            return events

        # Get current price from candle
        current_low = candle.get("low")
        current_high = candle.get("high")
        current_close = candle.get("close")
        timestamp = candle.get("timestamp")

        if current_low is None or current_high is None or current_close is None:
            logger.warning("Candle missing price data")
            return events

        # Calculate stop loss and take profit levels
        if self.stop_type == "percentage":
            if state.state == PositionStateType.LONG:
                stop_loss_price = state.entry_price * (1 - self.stop_loss_pct)
                take_profit_price = state.entry_price * (1 + self.take_profit_pct)
            else:  # SHORT
                stop_loss_price = state.entry_price * (1 + self.stop_loss_pct)
                take_profit_price = state.entry_price * (1 - self.take_profit_pct)
        else:  # absolute
            if state.state == PositionStateType.LONG:
                stop_loss_price = state.entry_price - self.stop_loss_pct
                take_profit_price = state.entry_price + self.take_profit_pct
            else:  # SHORT
                stop_loss_price = state.entry_price + self.stop_loss_pct
                take_profit_price = state.entry_price - self.take_profit_pct

        # Check if stop loss is hit
        if state.state == PositionStateType.LONG:
            if current_low <= stop_loss_price:
                # Stop loss hit
                logger.info(f"Fixed stop loss hit at {stop_loss_price:.6f}")
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=timestamp,
                        price=stop_loss_price,
                        quantity=abs(state.size),
                        params={"side": "sell", "reason": "fixed_stop_loss"},
                    )
                )
                return events  # Exit immediately

            # Check if take profit is hit
            if current_high >= take_profit_price:
                # Take profit hit
                logger.info(f"Fixed take profit hit at {take_profit_price:.6f}")
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=timestamp,
                        price=take_profit_price,
                        quantity=abs(state.size),
                        params={"side": "sell", "reason": "fixed_take_profit"},
                    )
                )
                return events  # Exit immediately

        else:  # SHORT position
            if current_high >= stop_loss_price:
                # Stop loss hit
                logger.info(f"Fixed stop loss hit at {stop_loss_price:.6f}")
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=timestamp,
                        price=stop_loss_price,
                        quantity=abs(state.size),
                        params={"side": "buy", "reason": "fixed_stop_loss"},
                    )
                )
                return events

            # Check if take profit is hit
            if current_low <= take_profit_price:
                # Take profit hit
                logger.info(f"Fixed take profit hit at {take_profit_price:.6f}")
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=timestamp,
                        price=take_profit_price,
                        quantity=abs(state.size),
                        params={"side": "buy", "reason": "fixed_take_profit"},
                    )
                )
                return events

        return events


# Register plugin
from simulator.execution.base import ExecutionPolicyPluginRegistry

ExecutionPolicyPluginRegistry.register("FixedStop", FixedStop)

