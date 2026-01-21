"""Comprehensive tests for PositionState to increase coverage."""

import pytest
import pandas as pd
from datetime import datetime, timezone

import importlib.util
from pathlib import Path

# Import directly from module to avoid __init__.py import issues
spec = importlib.util.spec_from_file_location(
    "simulator.state",
    Path(__file__).parent.parent.parent / "simulator" / "state.py"
)
state_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(state_module)

PositionState = state_module.PositionState
PositionStateType = state_module.PositionStateType


class TestPositionStateComprehensive:
    """Comprehensive tests for PositionState to increase coverage."""

    def test_enter_position_with_allocated_capital(self):
        """Test entering position with explicit allocated capital."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        
        state.enter_position(
            size=100.0,
            entry_price=50.0,
            entry_timestamp=timestamp,
            allocated_capital=3000.0  # Explicit capital
        )
        
        assert state.allocated_capital == 3000.0

    def test_exit_position_no_position_error(self):
        """Test exiting position when no position exists."""
        state = PositionState()
        
        with pytest.raises(ValueError, match="no active position"):
            state.exit_position(
                exit_price=50.0,
                exit_timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc)
            )

    def test_update_trailing_stop_not_enabled(self):
        """Test updating trailing stop when not enabled."""
        state = PositionState()
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        
        # Should return early without error
        state.update_trailing_stop(current_price=55.0)
        assert state.trailing_stop_price is None

    def test_update_trailing_stop_short_position(self):
        """Test updating trailing stop for short position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.enable_trailing_stop(distance=5.0)
        
        # Price moves lower (good for short)
        state.update_trailing_stop(current_price=40.0)
        assert state.trailing_stop_price == 45.0  # 40 + 5
        assert state.lowest_price_since_entry == 40.0
        
        # Price moves higher (stop doesn't move)
        state.update_trailing_stop(current_price=42.0)
        assert state.trailing_stop_price == 45.0  # Unchanged

    def test_enable_trailing_stop_short(self):
        """Test enabling trailing stop for short position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=timestamp)
        
        state.enable_trailing_stop(distance=5.0)
        assert state.trailing_stop_price == 55.0  # 50 + 5

    def test_check_stop_hit_no_position(self):
        """Test checking stop hit when no position."""
        state = PositionState()
        
        assert state.check_stop_hit(current_price=50.0) is None

    def test_check_stop_hit_short_stop_loss(self):
        """Test checking stop loss hit for short position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.set_stop_loss(55.0)  # Stop loss above entry for short
        
        assert state.check_stop_hit(current_price=56.0) == "stop_loss"
        assert state.check_stop_hit(current_price=54.0) is None

    def test_check_stop_hit_short_take_profit(self):
        """Test checking take profit hit for short position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.set_take_profit(45.0)  # Take profit below entry for short
        
        assert state.check_stop_hit(current_price=44.0) == "take_profit"
        assert state.check_stop_hit(current_price=46.0) is None

    def test_check_stop_hit_short_trailing_stop(self):
        """Test checking trailing stop hit for short position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.enable_trailing_stop(distance=5.0)
        state.update_trailing_stop(current_price=40.0)  # Stop at 45
        
        assert state.check_stop_hit(current_price=46.0) == "trailing_stop"
        assert state.check_stop_hit(current_price=44.0) is None

    def test_get_unrealized_pnl_no_position(self):
        """Test getting unrealized P&L when no position."""
        state = PositionState()
        
        assert state.get_unrealized_pnl(current_price=50.0) == 0.0

    def test_to_dict(self):
        """Test converting state to dictionary."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01", tz=timezone.utc)
        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.set_stop_loss(45.0)
        
        state_dict = state.to_dict()
        assert state_dict["state"] == "LONG"
        assert state_dict["size"] == 100.0
        assert state_dict["entry_price"] == 50.0
        assert state_dict["stop_loss"] == 45.0
        assert state_dict["current_capital"] == 10000.0

