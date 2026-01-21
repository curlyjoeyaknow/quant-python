"""ReEntryRule ExecutionPolicyPlugin.

Manages re-entry logic after position exits.
"""

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.state import PositionState, PositionStateType
from signals.base import Signal, SignalType

logger = logging.getLogger(__name__)


class ReEntryRule(ExecutionPolicyPlugin):
    """Re-entry rule execution policy.

    Manages re-entry conditions after position exits:
    - Arms re-entry after exit
    - Monitors REENTER_ARM signals
    - Executes re-entry when conditions met
    - Disarms after configurable period
    
    Priority: 20 (lower priority - after stop management)
    
    Parameters:
    - max_reentries: Maximum number of re-entries per session (default: 2)
    - cooldown_candles: Number of candles to wait before re-entry (default: 3)
    - require_signal: Require REENTER_ARM signal (default: True)
    """

    def __init__(
        self,
        name: str = "ReEntryRule",
        version: str = "1.0.0",
        priority: int = 20,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize ReEntryRule plugin.

        Args:
            name: Plugin name
            version: Plugin version
            priority: Execution priority (lower = higher priority)
            params: Plugin parameters
        """
        super().__init__(name, version, priority, params)
        
        # Extract parameters
        self.max_reentries = self.params.get("max_reentries", 2)
        self.cooldown_candles = self.params.get("cooldown_candles", 3)
        self.require_signal = self.params.get("require_signal", True)
        
        # Track re-entry state
        self._reentry_count = 0
        self._cooldown_remaining = 0
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.max_reentries < 0:
            raise ValueError(f"max_reentries must be non-negative, got {self.max_reentries}")
        
        if self.cooldown_candles < 0:
            raise ValueError(
                f"cooldown_candles must be non-negative, got {self.cooldown_candles}"
            )

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: List[Signal],
    ) -> List[TradeEvent]:
        """Execute re-entry rule logic.

        Args:
            state: Current position state
            candle: Current candle (OHLC)
            signals: Active signals from signal layer

        Returns:
            List of TradeEvent objects
        """
        events = []
        
        # Handle cooldown countdown
        if self._cooldown_remaining > 0:
            self._cooldown_remaining -= 1
            logger.debug(f"Re-entry cooldown: {self._cooldown_remaining} candles remaining")
        
        # Check if in position
        if state.state != PositionStateType.NO_POSITION:
            return events
        
        # Check for REENTER_ARM signals
        reenter_signals = [s for s in signals if s.signal_type == SignalType.REENTER_ARM]
        
        if reenter_signals and not state.reentry_armed:
            # Arm re-entry
            signal = reenter_signals[0]
            conditions = signal.params.copy()
            state.arm_reentry(conditions)
            
            events.append(
                TradeEvent(
                    event_type=TradeEventType.POSITION_UPDATE,
                    timestamp=candle.name,
                    params={
                        "reason": "reentry_armed",
                        "conditions": conditions,
                        "reentry_count": self._reentry_count,
                    },
                )
            )
            
            logger.info(f"Armed re-entry (count: {self._reentry_count}/{self.max_reentries})")
        
        # Check if re-entry should execute
        if state.reentry_armed and self._should_execute_reentry(state, candle, signals):
            # Execute re-entry
            enter_signals = [s for s in signals if s.signal_type == SignalType.ENTER]
            
            if enter_signals:
                signal = enter_signals[0]
                entry_price = signal.params.get("price", candle["close"])
                
                events.append(
                    TradeEvent(
                        event_type=TradeEventType.REENTRY_EXECUTE,
                        timestamp=candle.name,
                        price=entry_price,
                        params={
                            "reason": "reentry_executed",
                            "reentry_count": self._reentry_count + 1,
                            "conditions": state.reentry_conditions,
                        },
                    )
                )
                
                # Update state
                self._reentry_count += 1
                self._cooldown_remaining = self.cooldown_candles
                state.disarm_reentry()
                
                logger.info(
                    f"Executed re-entry #{self._reentry_count} at {entry_price:.4f}"
                )
        
        return events

    def _should_execute_reentry(
        self, state: PositionState, candle: pd.Series, signals: List[Signal]
    ) -> bool:
        """Check if re-entry should execute.

        Args:
            state: Current position state
            candle: Current candle
            signals: Active signals

        Returns:
            True if re-entry should execute
        """
        # Check max re-entries
        if self._reentry_count >= self.max_reentries:
            logger.debug(f"Max re-entries reached: {self._reentry_count}/{self.max_reentries}")
            return False
        
        # Check cooldown
        if self._cooldown_remaining > 0:
            logger.debug(f"Re-entry in cooldown: {self._cooldown_remaining} candles")
            return False
        
        # Check for ENTER signal if required
        if self.require_signal:
            enter_signals = [s for s in signals if s.signal_type == SignalType.ENTER]
            if not enter_signals:
                return False
        
        # Check re-entry conditions
        conditions = state.reentry_conditions
        if conditions:
            # Example condition checks (can be extended)
            if "min_price" in conditions:
                if candle["close"] < conditions["min_price"]:
                    return False
            
            if "max_price" in conditions:
                if candle["close"] > conditions["max_price"]:
                    return False
        
        return True

