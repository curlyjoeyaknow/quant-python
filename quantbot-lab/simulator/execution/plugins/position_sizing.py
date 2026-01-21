"""PositionSizing ExecutionPolicyPlugin.

Determines position size based on risk management rules.
"""

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState, PositionStateType
from signals.base import Signal, SignalType

logger = logging.getLogger(__name__)


class PositionSizing(ExecutionPolicyPlugin):
    """Position sizing execution policy.

    Calculates position size based on:
    - Available capital
    - Risk percentage
    - Stop loss distance
    - Maximum position size
    
    Priority: 5 (highest priority - executes before entry)
    
    Parameters:
    - risk_per_trade_pct: Percentage of capital to risk per trade (default: 0.02 = 2%)
    - max_position_pct: Maximum position size as % of capital (default: 0.25 = 25%)
    - sizing_method: "risk_based" or "fixed_percentage"
    """

    def __init__(
        self,
        name: str = "PositionSizing",
        version: str = "1.0.0",
        priority: int = 5,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize PositionSizing plugin.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority (lower = higher priority)
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        
        # Extract parameters
        self.risk_per_trade_pct = self.params.get("risk_per_trade_pct", 0.02)
        self.max_position_pct = self.params.get("max_position_pct", 0.25)
        self.sizing_method = self.params.get("sizing_method", "risk_based")
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.risk_per_trade_pct <= 0 or self.risk_per_trade_pct > 1:
            raise ValueError(
                f"risk_per_trade_pct must be in (0, 1], got {self.risk_per_trade_pct}"
            )
        
        if self.max_position_pct <= 0 or self.max_position_pct > 1:
            raise ValueError(
                f"max_position_pct must be in (0, 1], got {self.max_position_pct}"
            )
        
        if self.sizing_method not in ["risk_based", "fixed_percentage"]:
            raise ValueError(
                f"sizing_method must be 'risk_based' or 'fixed_percentage', "
                f"got {self.sizing_method}"
            )

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: List[Signal],
    ) -> List[TradeEvent]:
        """Calculate position size for ENTER signals.

        Args:
            state: Current position state
            candle: Current candle (OHLC)
            signals: Active signals from signal layer

        Returns:
            List of TradeEvent objects with position sizing
        """
        events = []
        
        # Only process ENTER signals when not in position
        if state.state != PositionStateType.NO_POSITION:
            return events
        
        # Look for ENTER signals
        enter_signals = [s for s in signals if s.signal_type == SignalType.ENTER]
        if not enter_signals:
            return events
        
        # Process first ENTER signal
        signal = enter_signals[0]
        entry_price = signal.params.get("price", candle["close"])
        stop_loss = signal.params.get("stop_loss")
        
        # Calculate position size
        if self.sizing_method == "risk_based" and stop_loss is not None:
            position_size = self._calculate_risk_based_size(
                state.current_capital, entry_price, stop_loss
            )
        else:
            position_size = self._calculate_fixed_percentage_size(
                state.current_capital, entry_price
            )
        
        # Generate position update event
        events.append(
            TradeEvent(
                event_type=TradeEventType.POSITION_UPDATE,
                timestamp=candle.name,
                price=entry_price,
                quantity=position_size,
                params={
                    "reason": "position_sizing",
                    "sizing_method": self.sizing_method,
                    "capital": state.current_capital,
                    "stop_loss": stop_loss,
                },
            )
        )
        
        logger.info(
            f"Calculated position size: {position_size:.4f} units "
            f"(method: {self.sizing_method}, capital: {state.current_capital:.2f})"
        )
        
        return events

    def _calculate_risk_based_size(
        self, capital: float, entry_price: float, stop_loss: float
    ) -> float:
        """Calculate position size based on risk.

        Args:
            capital: Available capital
            entry_price: Entry price
            stop_loss: Stop loss price

        Returns:
            Position size (number of units)
        """
        # Calculate risk per unit
        risk_per_unit = abs(entry_price - stop_loss)
        
        if risk_per_unit == 0:
            # Fallback to fixed percentage if no stop
            return self._calculate_fixed_percentage_size(capital, entry_price)
        
        # Calculate position size based on risk
        risk_amount = capital * self.risk_per_trade_pct
        position_size = risk_amount / risk_per_unit
        
        # Apply maximum position size constraint
        max_position_value = capital * self.max_position_pct
        max_position_size = max_position_value / entry_price
        
        return min(position_size, max_position_size)

    def _calculate_fixed_percentage_size(self, capital: float, entry_price: float) -> float:
        """Calculate position size as fixed percentage of capital.

        Args:
            capital: Available capital
            entry_price: Entry price

        Returns:
            Position size (number of units)
        """
        position_value = capital * self.max_position_pct
        return position_value / entry_price

