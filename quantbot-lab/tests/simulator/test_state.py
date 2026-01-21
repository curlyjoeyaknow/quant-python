"""Tests for position state machine."""

import pandas as pd
import pytest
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


class TestPositionState:
    """Tests for PositionState class."""

    def test_initial_state(self):
        """Test initial state."""
        state = PositionState(initial_capital=10000.0)
        assert state.state == PositionStateType.NO_POSITION
        assert state.size == 0.0
        assert state.current_capital == 10000.0
        assert state.trade_count == 0

    def test_enter_long_position(self):
        """Test entering long position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)

        assert state.state == PositionStateType.LONG
        assert state.size == 100.0
        assert state.entry_price == 50.0
        assert state.entry_timestamp == timestamp
        assert state.allocated_capital == 5000.0

    def test_enter_short_position(self):
        """Test entering short position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=timestamp)

        assert state.state == PositionStateType.SHORT
        assert state.size == -100.0
        assert state.entry_price == 50.0

    def test_cannot_enter_when_in_position(self):
        """Test cannot enter position when already in position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)

        with pytest.raises(ValueError, match="already in state"):
            state.enter_position(size=50.0, entry_price=55.0, entry_timestamp=timestamp)

    def test_exit_long_position_profit(self):
        """Test exiting long position with profit."""
        state = PositionState(initial_capital=10000.0)
        entry_time = pd.Timestamp("2024-01-01 10:00:00")
        exit_time = pd.Timestamp("2024-01-01 11:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=entry_time)
        trade_record = state.exit_position(exit_price=55.0, exit_timestamp=exit_time)

        assert state.state == PositionStateType.NO_POSITION
        assert state.size == 0.0
        assert trade_record["pnl"] == 500.0  # (55 - 50) * 100
        assert trade_record["pnl_pct"] == 0.1  # 10%
        assert state.current_capital == 10500.0
        assert state.trade_count == 1
        assert state.win_count == 1

    def test_exit_long_position_loss(self):
        """Test exiting long position with loss."""
        state = PositionState(initial_capital=10000.0)
        entry_time = pd.Timestamp("2024-01-01 10:00:00")
        exit_time = pd.Timestamp("2024-01-01 11:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=entry_time)
        trade_record = state.exit_position(exit_price=45.0, exit_timestamp=exit_time)

        assert trade_record["pnl"] == -500.0  # (45 - 50) * 100
        assert state.current_capital == 9500.0
        assert state.loss_count == 1

    def test_exit_short_position_profit(self):
        """Test exiting short position with profit."""
        state = PositionState(initial_capital=10000.0)
        entry_time = pd.Timestamp("2024-01-01 10:00:00")
        exit_time = pd.Timestamp("2024-01-01 11:00:00")

        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=entry_time)
        trade_record = state.exit_position(exit_price=45.0, exit_timestamp=exit_time)

        assert trade_record["pnl"] == 500.0  # (50 - 45) * 100
        assert state.current_capital == 10500.0

    def test_set_stop_loss(self):
        """Test setting stop loss."""
        state = PositionState()
        state.set_stop_loss(45.0)
        assert state.stop_loss == 45.0

    def test_set_take_profit(self):
        """Test setting take profit."""
        state = PositionState()
        state.set_take_profit(60.0)
        assert state.take_profit == 60.0

    def test_enable_trailing_stop_long(self):
        """Test enabling trailing stop for long position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.enable_trailing_stop(distance=2.0)

        assert state.trailing_stop_enabled is True
        assert state.trailing_stop_distance == 2.0
        assert state.trailing_stop_price == 48.0  # 50 - 2

    def test_update_trailing_stop_long(self):
        """Test updating trailing stop for long position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.enable_trailing_stop(distance=2.0)

        # Price moves up
        state.update_trailing_stop(current_price=55.0)
        assert state.trailing_stop_price == 53.0  # 55 - 2

        # Price moves down (stop doesn't move)
        state.update_trailing_stop(current_price=52.0)
        assert state.trailing_stop_price == 53.0  # Unchanged

    def test_check_stop_loss_hit_long(self):
        """Test checking stop loss hit for long position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.set_stop_loss(45.0)

        assert state.check_stop_hit(current_price=46.0) is None
        assert state.check_stop_hit(current_price=45.0) == "stop_loss"
        assert state.check_stop_hit(current_price=44.0) == "stop_loss"

    def test_check_take_profit_hit_long(self):
        """Test checking take profit hit for long position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.set_take_profit(60.0)

        assert state.check_stop_hit(current_price=59.0) is None
        assert state.check_stop_hit(current_price=60.0) == "take_profit"
        assert state.check_stop_hit(current_price=61.0) == "take_profit"

    def test_check_trailing_stop_hit_long(self):
        """Test checking trailing stop hit for long position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.enable_trailing_stop(distance=2.0)
        state.update_trailing_stop(current_price=55.0)  # Stop at 53

        assert state.check_stop_hit(current_price=54.0) is None
        assert state.check_stop_hit(current_price=53.0) == "trailing_stop"
        assert state.check_stop_hit(current_price=52.0) == "trailing_stop"

    def test_get_unrealized_pnl_long(self):
        """Test calculating unrealized P&L for long position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)

        assert state.get_unrealized_pnl(current_price=55.0) == 500.0
        assert state.get_unrealized_pnl(current_price=45.0) == -500.0

    def test_get_unrealized_pnl_short(self):
        """Test calculating unrealized P&L for short position."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=-100.0, entry_price=50.0, entry_timestamp=timestamp)

        assert state.get_unrealized_pnl(current_price=45.0) == 500.0
        assert state.get_unrealized_pnl(current_price=55.0) == -500.0

    def test_arm_reentry(self):
        """Test arming re-entry."""
        state = PositionState()
        conditions = {"min_price": 45.0, "max_price": 55.0}

        state.arm_reentry(conditions)

        assert state.reentry_armed is True
        assert state.reentry_conditions == conditions

    def test_disarm_reentry(self):
        """Test disarming re-entry."""
        state = PositionState()
        state.arm_reentry({"min_price": 45.0})

        state.disarm_reentry()

        assert state.reentry_armed is False
        assert state.reentry_conditions == {}

    def test_to_dict(self):
        """Test converting state to dictionary."""
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.set_stop_loss(45.0)

        state_dict = state.to_dict()

        assert state_dict["state"] == "LONG"
        assert state_dict["size"] == 100.0
        assert state_dict["entry_price"] == 50.0
        assert state_dict["stop_loss"] == 45.0
        assert state_dict["current_capital"] == 10000.0
