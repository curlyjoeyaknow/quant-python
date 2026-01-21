"""Position state machine for simulator.

This module provides the PositionState class which tracks position states,
stops, trailing stops, and capital allocation.
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class PositionStateType(Enum):
    """Enumeration of position states."""

    NO_POSITION = "NO_POSITION"  # No active position
    LONG = "LONG"  # Long position
    SHORT = "SHORT"  # Short position
    PENDING_ENTRY = "PENDING_ENTRY"  # Entry order pending
    PENDING_EXIT = "PENDING_EXIT"  # Exit order pending


@dataclass
class PositionState:
    """Represents the current position state.

    This is the core state machine for position tracking during simulation.
    All position-related information is stored here.
    """

    # Position state
    state: PositionStateType = PositionStateType.NO_POSITION
    
    # Position details
    size: float = 0.0  # Position size (positive for long, negative for short)
    entry_price: float = 0.0  # Average entry price
    entry_timestamp: Optional[pd.Timestamp] = None  # Entry timestamp
    
    # Stops
    stop_loss: Optional[float] = None  # Stop loss price
    take_profit: Optional[float] = None  # Take profit price
    
    # Trailing stop
    trailing_stop_enabled: bool = False
    trailing_stop_distance: Optional[float] = None  # Distance from current price
    trailing_stop_price: Optional[float] = None  # Current trailing stop price
    highest_price_since_entry: Optional[float] = None  # For long positions
    lowest_price_since_entry: Optional[float] = None  # For short positions
    
    # Re-entry
    reentry_armed: bool = False  # Whether re-entry is armed
    reentry_conditions: Dict[str, Any] = field(default_factory=dict)  # Re-entry conditions
    
    # Capital
    initial_capital: float = 10000.0  # Initial capital
    current_capital: float = 10000.0  # Current capital (after P&L)
    allocated_capital: float = 0.0  # Capital allocated to current position
    
    # Trade tracking
    trade_count: int = 0  # Number of trades executed
    win_count: int = 0  # Number of winning trades
    loss_count: int = 0  # Number of losing trades
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)  # Additional metadata
    
    # Risk management
    max_position_size: Optional[float] = None  # Maximum position size (in quote currency)
    max_drawdown_pct: Optional[float] = None  # Maximum drawdown percentage
    max_loss_per_trade: Optional[float] = None  # Maximum loss per trade
    max_daily_loss: Optional[float] = None  # Maximum daily loss
    max_leverage: Optional[float] = None  # Maximum leverage (for margin trading)
    
    # Circuit breakers
    circuit_breaker_active: bool = False  # Whether circuit breaker is active
    circuit_breaker_reason: Optional[str] = None  # Reason for circuit breaker
    daily_loss_tracking: Dict[str, float] = field(default_factory=dict)  # Track daily losses
    consecutive_losses: int = 0  # Track consecutive losses
    max_consecutive_losses: Optional[int] = None  # Maximum consecutive losses before circuit breaker

    def enter_position(
        self,
        size: float,
        entry_price: float,
        entry_timestamp: pd.Timestamp,
        allocated_capital: Optional[float] = None,
    ) -> None:
        """Enter a new position.

        Args:
            size: Position size (positive for long, negative for short)
            entry_price: Entry price
            entry_timestamp: Entry timestamp
            allocated_capital: Capital allocated to position (default: based on size)
        
        Raises:
            ValueError: If position violates risk limits or circuit breaker is active
        """
        if self.state != PositionStateType.NO_POSITION:
            raise ValueError(f"Cannot enter position: already in state {self.state}")

        # Check risk limits
        is_valid, error_msg = self.check_risk_limits(size, entry_price)
        if not is_valid:
            raise ValueError(f"Cannot enter position: {error_msg}")

        self.state = PositionStateType.LONG if size > 0 else PositionStateType.SHORT
        self.size = size
        self.entry_price = entry_price
        self.entry_timestamp = entry_timestamp
        
        # Calculate allocated capital
        if allocated_capital is None:
            self.allocated_capital = abs(size * entry_price)
        else:
            self.allocated_capital = allocated_capital
        
        # Initialize tracking
        self.highest_price_since_entry = entry_price
        self.lowest_price_since_entry = entry_price
        
        logger.info(
            f"Entered {self.state.value} position: size={size}, price={entry_price}, "
            f"capital={self.allocated_capital}"
        )

    def exit_position(
        self,
        exit_price: float,
        exit_timestamp: pd.Timestamp,
        reason: str = "manual",
    ) -> Dict[str, Any]:
        """Exit current position.

        Args:
            exit_price: Exit price
            exit_timestamp: Exit timestamp
            reason: Reason for exit

        Returns:
            Dictionary with trade details (P&L, return, etc.)
        """
        if self.state == PositionStateType.NO_POSITION:
            raise ValueError("Cannot exit position: no active position")

        # Calculate P&L
        if self.state == PositionStateType.LONG:
            pnl = (exit_price - self.entry_price) * self.size
            pnl_pct = (exit_price - self.entry_price) / self.entry_price
        else:  # SHORT
            pnl = (self.entry_price - exit_price) * abs(self.size)
            pnl_pct = (self.entry_price - exit_price) / self.entry_price

        # Update capital
        self.current_capital += pnl

        # Update trade counts
        self.trade_count += 1
        if pnl > 0:
            self.win_count += 1
        else:
            self.loss_count += 1

        # Create trade record
        trade_record = {
            "entry_price": self.entry_price,
            "exit_price": exit_price,
            "entry_timestamp": self.entry_timestamp,
            "exit_timestamp": exit_timestamp,
            "size": self.size,
            "pnl": pnl,
            "pnl_pct": pnl_pct,
            "allocated_capital": self.allocated_capital,
            "reason": reason,
            "state": self.state.value,
        }

        logger.info(
            f"Exited {self.state.value} position: price={exit_price}, pnl={pnl:.2f} "
            f"({pnl_pct:.2%}), reason={reason}"
        )

        # Track consecutive losses for circuit breaker
        if pnl < 0:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0
        
        # Track daily losses
        if exit_timestamp:
            date_key = str(exit_timestamp.date())
            if date_key not in self.daily_loss_tracking:
                self.daily_loss_tracking[date_key] = 0.0
            if pnl < 0:
                self.daily_loss_tracking[date_key] += abs(pnl)
        
        # Check circuit breakers
        self._check_circuit_breakers(pnl, exit_timestamp)

        # Reset position state
        self.state = PositionStateType.NO_POSITION
        self.size = 0.0
        self.entry_price = 0.0
        self.entry_timestamp = None
        self.allocated_capital = 0.0
        self.stop_loss = None
        self.take_profit = None
        self.trailing_stop_enabled = False
        self.trailing_stop_distance = None
        self.trailing_stop_price = None
        self.highest_price_since_entry = None
        self.lowest_price_since_entry = None

        return trade_record

    def update_trailing_stop(self, current_price: float) -> None:
        """Update trailing stop based on current price.

        Args:
            current_price: Current market price
        """
        if not self.trailing_stop_enabled or self.trailing_stop_distance is None:
            return

        if self.state == PositionStateType.LONG:
            # Update highest price
            if current_price > self.highest_price_since_entry:
                self.highest_price_since_entry = current_price
                # Update trailing stop
                self.trailing_stop_price = current_price - self.trailing_stop_distance
                logger.debug(f"Updated trailing stop (LONG): {self.trailing_stop_price}")

        elif self.state == PositionStateType.SHORT:
            # Update lowest price
            if current_price < self.lowest_price_since_entry:
                self.lowest_price_since_entry = current_price
                # Update trailing stop
                self.trailing_stop_price = current_price + self.trailing_stop_distance
                logger.debug(f"Updated trailing stop (SHORT): {self.trailing_stop_price}")

    def set_stop_loss(self, stop_price: float) -> None:
        """Set stop loss price.

        Args:
            stop_price: Stop loss price
        """
        self.stop_loss = stop_price
        logger.debug(f"Set stop loss: {stop_price}")

    def set_take_profit(self, take_profit_price: float) -> None:
        """Set take profit price.

        Args:
            take_profit_price: Take profit price
        """
        self.take_profit = take_profit_price
        logger.debug(f"Set take profit: {take_profit_price}")

    def enable_trailing_stop(self, distance: float) -> None:
        """Enable trailing stop with specified distance.

        Args:
            distance: Distance from current price
        """
        self.trailing_stop_enabled = True
        self.trailing_stop_distance = distance
        
        # Initialize trailing stop price
        if self.state == PositionStateType.LONG:
            self.trailing_stop_price = self.highest_price_since_entry - distance
        elif self.state == PositionStateType.SHORT:
            self.trailing_stop_price = self.lowest_price_since_entry + distance
        
        logger.debug(f"Enabled trailing stop: distance={distance}, price={self.trailing_stop_price}")

    def arm_reentry(self, conditions: Optional[Dict[str, Any]] = None) -> None:
        """Arm re-entry condition.

        Args:
            conditions: Optional re-entry conditions
        """
        self.reentry_armed = True
        self.reentry_conditions = conditions or {}
        logger.debug(f"Armed re-entry with conditions: {self.reentry_conditions}")

    def disarm_reentry(self) -> None:
        """Disarm re-entry condition."""
        self.reentry_armed = False
        self.reentry_conditions = {}
        logger.debug("Disarmed re-entry")

    def check_stop_hit(self, current_price: float) -> Optional[str]:
        """Check if any stop is hit.

        Args:
            current_price: Current market price

        Returns:
            Stop type if hit ("stop_loss", "take_profit", "trailing_stop"), None otherwise
        """
        if self.state == PositionStateType.NO_POSITION:
            return None

        if self.state == PositionStateType.LONG:
            # Check stop loss
            if self.stop_loss is not None and current_price <= self.stop_loss:
                return "stop_loss"
            
            # Check take profit
            if self.take_profit is not None and current_price >= self.take_profit:
                return "take_profit"
            
            # Check trailing stop
            if self.trailing_stop_price is not None and current_price <= self.trailing_stop_price:
                return "trailing_stop"

        elif self.state == PositionStateType.SHORT:
            # Check stop loss
            if self.stop_loss is not None and current_price >= self.stop_loss:
                return "stop_loss"
            
            # Check take profit
            if self.take_profit is not None and current_price <= self.take_profit:
                return "take_profit"
            
            # Check trailing stop
            if self.trailing_stop_price is not None and current_price >= self.trailing_stop_price:
                return "trailing_stop"

        return None

    def get_unrealized_pnl(self, current_price: float) -> float:
        """Calculate unrealized P&L.

        Args:
            current_price: Current market price

        Returns:
            Unrealized P&L
        """
        if self.state == PositionStateType.NO_POSITION:
            return 0.0

        if self.state == PositionStateType.LONG:
            return (current_price - self.entry_price) * self.size
        else:  # SHORT
            return (self.entry_price - current_price) * abs(self.size)

    def _check_circuit_breakers(self, pnl: float, timestamp: Optional[pd.Timestamp] = None) -> None:
        """Check circuit breakers and activate if necessary.

        Args:
            pnl: Profit/loss from trade
            timestamp: Trade timestamp
        """
        # Check max loss per trade
        if self.max_loss_per_trade is not None and pnl < -self.max_loss_per_trade:
            self.circuit_breaker_active = True
            self.circuit_breaker_reason = f"max_loss_per_trade exceeded: {pnl:.2f} < -{self.max_loss_per_trade:.2f}"
            logger.warning(f"Circuit breaker activated: {self.circuit_breaker_reason}")
        
        # Check consecutive losses
        if self.max_consecutive_losses is not None and self.consecutive_losses >= self.max_consecutive_losses:
            self.circuit_breaker_active = True
            self.circuit_breaker_reason = f"max_consecutive_losses exceeded: {self.consecutive_losses} >= {self.max_consecutive_losses}"
            logger.warning(f"Circuit breaker activated: {self.circuit_breaker_reason}")
        
        # Check daily loss
        if self.max_daily_loss is not None and timestamp:
            date_key = str(timestamp.date())
            daily_loss = self.daily_loss_tracking.get(date_key, 0.0)
            if daily_loss >= self.max_daily_loss:
                self.circuit_breaker_active = True
                self.circuit_breaker_reason = f"max_daily_loss exceeded: {daily_loss:.2f} >= {self.max_daily_loss:.2f}"
                logger.warning(f"Circuit breaker activated: {self.circuit_breaker_reason}")
        
        # Check max drawdown
        if self.max_drawdown_pct is not None:
            drawdown_pct = self._calculate_drawdown_pct()
            if drawdown_pct >= self.max_drawdown_pct:
                self.circuit_breaker_active = True
                self.circuit_breaker_reason = f"max_drawdown_pct exceeded: {drawdown_pct:.2%} >= {self.max_drawdown_pct:.2%}"
                logger.warning(f"Circuit breaker activated: {self.circuit_breaker_reason}")

    def _calculate_drawdown_pct(self) -> float:
        """Calculate current drawdown percentage.

        Returns:
            Drawdown percentage (0.0 to 1.0)
        """
        if self.current_capital >= self.initial_capital:
            return 0.0
        return (self.initial_capital - self.current_capital) / self.initial_capital

    def check_risk_limits(self, position_size: float, price: float) -> tuple[bool, Optional[str]]:
        """Check if position size violates risk limits.

        Args:
            position_size: Position size to check
            price: Entry price

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check max position size
        position_value = abs(position_size * price)
        if self.max_position_size is not None and position_value > self.max_position_size:
            return False, f"Position size {position_value:.2f} exceeds max {self.max_position_size:.2f}"
        
        # Check leverage (if applicable)
        if self.max_leverage is not None:
            leverage = position_value / self.current_capital
            if leverage > self.max_leverage:
                return False, f"Leverage {leverage:.2f}x exceeds max {self.max_leverage:.2f}x"
        
        # Check circuit breaker
        if self.circuit_breaker_active:
            return False, f"Circuit breaker active: {self.circuit_breaker_reason}"
        
        return True, None

    def reset_circuit_breaker(self, reason: Optional[str] = None) -> None:
        """Reset circuit breaker.

        Args:
            reason: Optional reason for reset
        """
        self.circuit_breaker_active = False
        self.circuit_breaker_reason = None
        if reason:
            logger.info(f"Circuit breaker reset: {reason}")

    def set_risk_limits(
        self,
        max_position_size: Optional[float] = None,
        max_drawdown_pct: Optional[float] = None,
        max_loss_per_trade: Optional[float] = None,
        max_daily_loss: Optional[float] = None,
        max_leverage: Optional[float] = None,
        max_consecutive_losses: Optional[int] = None,
    ) -> None:
        """Set risk management limits.

        Args:
            max_position_size: Maximum position size in quote currency
            max_drawdown_pct: Maximum drawdown percentage (0.0 to 1.0)
            max_loss_per_trade: Maximum loss per trade
            max_daily_loss: Maximum daily loss
            max_leverage: Maximum leverage (for margin trading)
            max_consecutive_losses: Maximum consecutive losses before circuit breaker
        """
        self.max_position_size = max_position_size
        self.max_drawdown_pct = max_drawdown_pct
        self.max_loss_per_trade = max_loss_per_trade
        self.max_daily_loss = max_daily_loss
        self.max_leverage = max_leverage
        self.max_consecutive_losses = max_consecutive_losses
        
        logger.info(
            f"Risk limits set: "
            f"max_position_size={max_position_size}, "
            f"max_drawdown_pct={max_drawdown_pct}, "
            f"max_loss_per_trade={max_loss_per_trade}, "
            f"max_daily_loss={max_daily_loss}, "
            f"max_leverage={max_leverage}, "
            f"max_consecutive_losses={max_consecutive_losses}"
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary.

        Returns:
            Dictionary representation of state
        """
        result = {
            "state": self.state.value,
            "size": self.size,
            "entry_price": self.entry_price,
            "entry_timestamp": self.entry_timestamp,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "trailing_stop_enabled": self.trailing_stop_enabled,
            "trailing_stop_price": self.trailing_stop_price,
            "reentry_armed": self.reentry_armed,
            "current_capital": self.current_capital,
            "allocated_capital": self.allocated_capital,
            "trade_count": self.trade_count,
            "win_count": self.win_count,
            "loss_count": self.loss_count,
            "circuit_breaker_active": self.circuit_breaker_active,
            "circuit_breaker_reason": self.circuit_breaker_reason,
            "consecutive_losses": self.consecutive_losses,
            "drawdown_pct": self._calculate_drawdown_pct(),
        }
        return result

