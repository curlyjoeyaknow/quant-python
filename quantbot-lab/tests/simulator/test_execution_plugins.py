"""Tests for execution policy plugins."""

import pandas as pd
import pytest

from signals.base import Signal, SignalType
from simulator.execution.base import TradeEventType
from simulator.execution.plugins.break_even_rule import BreakEvenRule
from simulator.execution.plugins.ladder_exits import LadderExits
from simulator.execution.plugins.position_sizing import PositionSizing
from simulator.execution.plugins.reentry_rule import ReEntryRule
from simulator.execution.plugins.trailing_stop import TrailingStop
from simulator.state import PositionState, PositionStateType


class TestTrailingStop:
    """Tests for TrailingStop plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = TrailingStop(params={"distance": 0.02, "distance_type": "percentage"})
        assert plugin.name == "TrailingStop"
        assert plugin.priority == 10
        assert plugin.distance == 0.02

    def test_activates_after_profit_threshold(self):
        """Test trailing stop activates after profit threshold."""
        plugin = TrailingStop(params={"distance": 0.02, "activation_profit_pct": 0.01})

        # Create state in position
        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")
        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)

        # Create candle with 2% profit (above threshold)
        candle = pd.Series({"close": 51.0}, name=timestamp)

        events = plugin.execute(state, candle, [])

        assert len(events) == 1
        assert events[0].event_type == TradeEventType.STOP_CHANGE
        assert state.trailing_stop_enabled is True

    def test_updates_trailing_stop(self):
        """Test trailing stop updates as price moves."""
        plugin = TrailingStop(params={"distance": 2.0, "distance_type": "absolute"})

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")
        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.enable_trailing_stop(distance=2.0)

        # Price moves up
        candle = pd.Series({"close": 55.0}, name=timestamp)
        events = plugin.execute(state, candle, [])

        assert len(events) == 1
        assert state.trailing_stop_price == 53.0


class TestPositionSizing:
    """Tests for PositionSizing plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = PositionSizing(params={"risk_per_trade_pct": 0.02})
        assert plugin.name == "PositionSizing"
        assert plugin.priority == 5
        assert plugin.risk_per_trade_pct == 0.02

    def test_calculates_risk_based_size(self):
        """Test risk-based position sizing."""
        plugin = PositionSizing(
            params={"risk_per_trade_pct": 0.02, "sizing_method": "risk_based"}
        )

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        # Create ENTER signal with stop loss
        signal = Signal(
            signal_type=SignalType.ENTER,
            timestamp=timestamp,
            params={"price": 50.0, "stop_loss": 45.0},
        )

        candle = pd.Series({"close": 50.0}, name=timestamp)
        events = plugin.execute(state, candle, [signal])

        assert len(events) == 1
        assert events[0].event_type == TradeEventType.POSITION_UPDATE
        # Risk: 10000 * 0.02 = 200
        # Risk per unit: 50 - 45 = 5
        # Size: 200 / 5 = 40
        assert events[0].quantity == 40.0

    def test_calculates_fixed_percentage_size(self):
        """Test fixed percentage position sizing."""
        plugin = PositionSizing(
            params={"max_position_pct": 0.25, "sizing_method": "fixed_percentage"}
        )

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        signal = Signal(
            signal_type=SignalType.ENTER, timestamp=timestamp, params={"price": 50.0}
        )

        candle = pd.Series({"close": 50.0}, name=timestamp)
        events = plugin.execute(state, candle, [signal])

        assert len(events) == 1
        # Position value: 10000 * 0.25 = 2500
        # Size: 2500 / 50 = 50
        assert events[0].quantity == 50.0


class TestBreakEvenRule:
    """Tests for BreakEvenRule plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = BreakEvenRule(params={"activation_profit_pct": 0.015})
        assert plugin.name == "BreakEvenRule"
        assert plugin.priority == 15

    def test_moves_stop_to_break_even(self):
        """Test moving stop to break-even after profit threshold."""
        plugin = BreakEvenRule(
            params={"activation_profit_pct": 0.01, "buffer_pct": 0.001}
        )

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")
        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)
        state.set_stop_loss(45.0)

        # Price moves up 2% (above threshold)
        candle = pd.Series({"close": 51.0}, name=timestamp)
        events = plugin.execute(state, candle, [])

        assert len(events) == 1
        assert events[0].event_type == TradeEventType.STOP_CHANGE
        # Break-even with buffer: 50 * 1.001 = 50.05
        assert state.stop_loss == pytest.approx(50.05, rel=0.01)

    def test_only_executes_once(self):
        """Test break-even rule only executes once per position."""
        plugin = BreakEvenRule(params={"activation_profit_pct": 0.01})

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")
        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)

        # First execution
        candle = pd.Series({"close": 51.0}, name=timestamp)
        events1 = plugin.execute(state, candle, [])
        assert len(events1) == 1

        # Second execution (should not trigger)
        candle = pd.Series({"close": 52.0}, name=timestamp)
        events2 = plugin.execute(state, candle, [])
        assert len(events2) == 0


class TestLadderExits:
    """Tests for LadderExits plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = LadderExits(
            params={"levels": [0.02, 0.05], "exit_percentages": [0.5, 0.5]}
        )
        assert plugin.name == "LadderExits"
        assert plugin.priority == 25

    def test_exits_at_profit_levels(self):
        """Test ladder exits at profit levels."""
        plugin = LadderExits(
            params={"levels": [0.02, 0.05], "exit_percentages": [0.5, 0.5]}
        )

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")
        state.enter_position(size=100.0, entry_price=50.0, entry_timestamp=timestamp)

        # Hit first level (2% profit)
        candle = pd.Series({"close": 51.0}, name=timestamp)
        events1 = plugin.execute(state, candle, [])

        assert len(events1) >= 1
        partial_exits = [e for e in events1 if e.event_type == TradeEventType.PARTIAL_EXIT]
        assert len(partial_exits) == 1
        assert partial_exits[0].quantity == 50.0  # 50% of 100

        # Hit second level (5% profit)
        candle = pd.Series({"close": 52.5}, name=timestamp)
        events2 = plugin.execute(state, candle, [])

        partial_exits = [e for e in events2 if e.event_type == TradeEventType.PARTIAL_EXIT]
        assert len(partial_exits) == 1
        assert partial_exits[0].quantity == 50.0  # 50% of 100


class TestReEntryRule:
    """Tests for ReEntryRule plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = ReEntryRule(params={"max_reentries": 2})
        assert plugin.name == "ReEntryRule"
        assert plugin.priority == 20

    def test_arms_reentry(self):
        """Test arming re-entry."""
        plugin = ReEntryRule(params={"max_reentries": 2})

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        # Create REENTER_ARM signal
        signal = Signal(
            signal_type=SignalType.REENTER_ARM,
            timestamp=timestamp,
            params={"min_price": 45.0},
        )

        candle = pd.Series({"close": 50.0}, name=timestamp)
        events = plugin.execute(state, candle, [signal])

        assert len(events) == 1
        assert state.reentry_armed is True

    def test_respects_max_reentries(self):
        """Test respecting maximum re-entries."""
        plugin = ReEntryRule(params={"max_reentries": 1, "cooldown_candles": 0})

        state = PositionState(initial_capital=10000.0)
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        # Arm re-entry
        signal_arm = Signal(
            signal_type=SignalType.REENTER_ARM, timestamp=timestamp, params={}
        )
        plugin.execute(state, pd.Series({"close": 50.0}, name=timestamp), [signal_arm])

        # First re-entry (should work)
        signal_enter = Signal(
            signal_type=SignalType.ENTER, timestamp=timestamp, params={"price": 50.0}
        )
        events1 = plugin.execute(state, pd.Series({"close": 50.0}, name=timestamp), [signal_enter])
        reentry_events = [e for e in events1 if e.event_type == TradeEventType.REENTRY_EXECUTE]
        assert len(reentry_events) == 1

        # Arm again
        plugin.execute(state, pd.Series({"close": 50.0}, name=timestamp), [signal_arm])

        # Second re-entry (should be blocked)
        events2 = plugin.execute(state, pd.Series({"close": 50.0}, name=timestamp), [signal_enter])
        reentry_events = [e for e in events2 if e.event_type == TradeEventType.REENTRY_EXECUTE]
        assert len(reentry_events) == 0

