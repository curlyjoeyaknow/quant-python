"""LadderExits ExecutionPolicyPlugin.

Implements ladder exit strategy (scaling out of positions).
"""

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState, PositionStateType
from signals.base import Signal, SignalType

logger = logging.getLogger(__name__)


class LadderExits(ExecutionPolicyPlugin):
    """Ladder exits execution policy.

    Scales out of position at predefined profit levels:
    - Exits portions of position at each level
    - Moves stop loss after each exit
    - Tracks remaining position size
    
    Priority: 25 (lower priority - profit taking)
    
    Parameters:
    - levels: List of profit levels (e.g., [0.02, 0.05, 0.10] = 2%, 5%, 10%)
    - exit_percentages: Percentage to exit at each level (e.g., [0.33, 0.33, 0.34])
    - move_stop_to_entry: Move stop to entry after first exit (default: True)
    """

    def __init__(
        self,
        name: str = "LadderExits",
        version: str = "1.0.0",
        priority: int = 25,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize LadderExits plugin.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority (lower = higher priority)
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        
        # Extract parameters
        self.levels = self.params.get("levels", [0.02, 0.05, 0.10])
        self.exit_percentages = self.params.get("exit_percentages", [0.33, 0.33, 0.34])
        self.move_stop_to_entry = self.params.get("move_stop_to_entry", True)
        
        # Track which levels have been hit
        self._levels_hit = set()
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if not self.levels:
            raise ValueError("levels must not be empty")
        
        if len(self.levels) != len(self.exit_percentages):
            raise ValueError(
                f"levels and exit_percentages must have same length, "
                f"got {len(self.levels)} and {len(self.exit_percentages)}"
            )
        
        if not all(level > 0 for level in self.levels):
            raise ValueError("all levels must be positive")
        
        if not all(0 < pct <= 1 for pct in self.exit_percentages):
            raise ValueError("all exit_percentages must be in (0, 1]")
        
        if abs(sum(self.exit_percentages) - 1.0) > 0.01:
            raise ValueError(
                f"exit_percentages must sum to ~1.0, got {sum(self.exit_percentages)}"
            )
        
        # Check levels are sorted
        if self.levels != sorted(self.levels):
            raise ValueError("levels must be sorted in ascending order")

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: List[Signal],
    ) -> List[TradeEvent]:
        """Execute ladder exits logic.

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
            # Reset levels when not in position
            self._levels_hit = set()
            return events
        
        current_price = candle["close"]
        
        # Calculate current profit percentage
        unrealized_pnl = state.get_unrealized_pnl(current_price)
        profit_pct = unrealized_pnl / state.allocated_capital
        
        # Check each level
        for i, level in enumerate(self.levels):
            if i in self._levels_hit:
                continue
            
            if profit_pct >= level:
                # Hit this level - execute partial exit
                exit_pct = self.exit_percentages[i]
                exit_quantity = abs(state.size) * exit_pct
                
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.PARTIAL_EXIT,
                        timestamp=candle.name,
                        price=current_price,
                        quantity=exit_quantity,
                        params={
                            "reason": "ladder_exit",
                            "level": level,
                            "level_index": i,
                            "exit_percentage": exit_pct,
                            "profit_pct": profit_pct,
                            "remaining_size": abs(state.size) - exit_quantity,
                        },
                    )
                )
                
                self._levels_hit.add(i)
                
                logger.info(
                    f"Ladder exit level {i+1}/{len(self.levels)}: "
                    f"exiting {exit_pct:.1%} at {current_price:.4f} "
                    f"(profit: {profit_pct:.2%})"
                )
                
                # Move stop to entry after first exit
                if i == 0 and self.move_stop_to_entry:
                    old_stop = state.stop_loss
                    state.set_stop_loss(state.entry_price)
                    
                    events.append(
                        TradeEvent(
                            event_type=TradeEventType.STOP_CHANGE,
                            timestamp=candle.name,
                            price=state.entry_price,
                            params={
                                "reason": "ladder_exit_stop_move",
                                "old_stop": old_stop,
                                "new_stop": state.entry_price,
                            },
                        )
                    )
                    
                    logger.info(f"Moved stop to entry: {state.entry_price:.4f}")
        
        return events

