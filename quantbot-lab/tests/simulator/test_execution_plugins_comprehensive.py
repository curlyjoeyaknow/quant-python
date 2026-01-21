"""Comprehensive tests for execution policy plugins."""

from datetime import datetime, timezone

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


class TestBreakEvenRule:
    """Tests for BreakEvenRule plugin."""

    def test_init_default(self):
        """Test BreakEvenRule initialization with defaults."""
        plugin = BreakEvenRule()
        assert plugin.activation_profit_pct == 0.015
        assert plugin.buffer_pct == 0.001
        assert plugin.priority == 15

    def test_init_custom(self):
        """Test BreakEvenRule initialization with custom params."""
        plugin = BreakEvenRule(
            params={"activation_profit_pct": 0.02, "buffer_pct": 0.002}, priority=20
        )
        assert plugin.activation_profit_pct == 0.02
        assert plugin.buffer_pct == 0.002
        assert plugin.priority == 20

    def test_validate_params_negative_activation(self):
        """Test validation rejects negative activation profit."""
        with pytest.raises(ValueError, match="activation_profit_pct must be positive"):
            BreakEvenRule(params={"activation_profit_pct": -0.01})

    def test_validate_params_negative_buffer(self):
        """Test validation rejects negative buffer."""
        with pytest.raises(ValueError, match="buffer_pct must be non-negative"):
            BreakEvenRule(params={"buffer_pct": -0.001})

    def test_execute_no_position(self):
        """Test execute returns empty when no position."""
        plugin = BreakEvenRule()
        state = PositionState()
        state.state = PositionStateType.NO_POSITION
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0
        assert not plugin._break_even_set

    def test_execute_break_even_activation_long(self):
        """Test break-even activation for long position."""
        plugin = BreakEvenRule(params={"activation_profit_pct": 0.01, "buffer_pct": 0.001})
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0
        state.allocated_capital = 100.0
        state.stop_loss = 95.0

        # Price at 1.5% profit (above 1% threshold)
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 101.5,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 1
        assert events[0].event_type == TradeEventType.STOP_CHANGE
        assert plugin._break_even_set

    def test_execute_already_set(self):
        """Test execute returns empty if break-even already set."""
        plugin = BreakEvenRule()
        plugin._break_even_set = True
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0
        state.allocated_capital = 100.0

        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 102.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

    def test_execute_trailing_stop_enabled(self):
        """Test execute returns empty if trailing stop enabled."""
        plugin = BreakEvenRule()
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0
        state.allocated_capital = 100.0
        state.trailing_stop_enabled = True

        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 102.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0


class TestLadderExits:
    """Tests for LadderExits plugin."""

    def test_init_default(self):
        """Test LadderExits initialization with defaults."""
        plugin = LadderExits()
        assert plugin.levels == [0.02, 0.05, 0.10]
        assert plugin.exit_percentages == [0.33, 0.33, 0.34]
        assert plugin.priority == 25

    def test_init_custom(self):
        """Test LadderExits initialization with custom params."""
        plugin = LadderExits(
            params={
                "levels": [0.05, 0.10],
                "exit_percentages": [0.5, 0.5],
                "move_stop_to_entry": False,
            }
        )
        assert plugin.levels == [0.05, 0.10]
        assert plugin.exit_percentages == [0.5, 0.5]
        assert not plugin.move_stop_to_entry

    def test_validate_params_empty_levels(self):
        """Test validation rejects empty levels."""
        with pytest.raises(ValueError, match="levels must not be empty"):
            LadderExits(params={"levels": [], "exit_percentages": []})

    def test_validate_params_mismatched_lengths(self):
        """Test validation rejects mismatched level/exit lengths."""
        with pytest.raises(ValueError, match="must have same length"):
            LadderExits(params={"levels": [0.02, 0.05], "exit_percentages": [0.5]})

    def test_validate_params_invalid_exit_percentages(self):
        """Test validation rejects invalid exit percentages."""
        with pytest.raises(ValueError, match="exit_percentages must sum"):
            LadderExits(params={"levels": [0.02], "exit_percentages": [0.5]})

    def test_execute_no_position(self):
        """Test execute returns empty when no position."""
        plugin = LadderExits()
        state = PositionState()
        state.state = PositionStateType.NO_POSITION
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0
        assert len(plugin._levels_hit) == 0

    def test_execute_level_hit(self):
        """Test execute generates partial exit when level hit."""
        plugin = LadderExits(params={"levels": [0.02], "exit_percentages": [1.0]})
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0
        state.allocated_capital = 100.0

        # Price at 2% profit (hits first level)
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 102.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) >= 1
        assert events[0].event_type == TradeEventType.PARTIAL_EXIT

    def test_execute_multiple_levels(self):
        """Test execute handles multiple levels."""
        plugin = LadderExits(
            params={"levels": [0.02, 0.05], "exit_percentages": [0.5, 0.5]}
        )
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0
        state.allocated_capital = 100.0

        # Price at 5% profit (hits both levels)
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 105.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) >= 2


class TestReEntryRule:
    """Tests for ReEntryRule plugin."""

    def test_init_default(self):
        """Test ReEntryRule initialization with defaults."""
        plugin = ReEntryRule()
        assert plugin.max_reentries == 2
        assert plugin.cooldown_candles == 3
        assert plugin.require_signal is True
        assert plugin.priority == 20

    def test_init_custom(self):
        """Test ReEntryRule initialization with custom params."""
        plugin = ReEntryRule(
            params={"max_reentries": 5, "cooldown_candles": 5, "require_signal": False}
        )
        assert plugin.max_reentries == 5
        assert plugin.cooldown_candles == 5
        assert not plugin.require_signal

    def test_validate_params_negative_max_reentries(self):
        """Test validation rejects negative max_reentries."""
        with pytest.raises(ValueError, match="max_reentries must be non-negative"):
            ReEntryRule(params={"max_reentries": -1})

    def test_validate_params_negative_cooldown(self):
        """Test validation rejects negative cooldown."""
        with pytest.raises(ValueError, match="cooldown_candles must be non-negative"):
            ReEntryRule(params={"cooldown_candles": -1})

    def test_execute_no_position_no_signal(self):
        """Test execute returns empty when no position and no signal."""
        plugin = ReEntryRule()
        state = PositionState()
        state.state = PositionStateType.NO_POSITION
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

    def test_execute_in_position(self):
        """Test execute returns empty when in position."""
        plugin = ReEntryRule()
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 102.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0


class TestTrailingStop:
    """Tests for TrailingStop plugin."""

    def test_init_default(self):
        """Test TrailingStop initialization with defaults."""
        plugin = TrailingStop()
        assert plugin.distance == 0.02
        assert plugin.distance_type == "percentage"
        assert plugin.activation_profit_pct == 0.01
        assert plugin.priority == 10

    def test_init_custom(self):
        """Test TrailingStop initialization with custom params."""
        plugin = TrailingStop(
            params={"distance": 0.03, "distance_type": "absolute", "activation_profit_pct": 0.02}
        )
        assert plugin.distance == 0.03
        assert plugin.distance_type == "absolute"
        assert plugin.activation_profit_pct == 0.02

    def test_validate_params_negative_distance(self):
        """Test validation rejects negative distance."""
        with pytest.raises(ValueError, match="distance must be positive"):
            TrailingStop(params={"distance": -0.01})

    def test_validate_params_invalid_distance_type(self):
        """Test validation rejects invalid distance type."""
        with pytest.raises(ValueError, match="distance_type must be"):
            TrailingStop(params={"distance_type": "invalid"})

    def test_execute_no_position(self):
        """Test execute returns empty when no position."""
        plugin = TrailingStop()
        state = PositionState()
        state.state = PositionStateType.NO_POSITION
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "high": 101.0,
            "low": 99.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

    def test_execute_not_activated(self):
        """Test execute returns empty if profit threshold not met."""
        plugin = TrailingStop(params={"activation_profit_pct": 0.05})
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0
        state.allocated_capital = 100.0

        # Price at 2% profit (below 5% threshold)
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 102.0,
            "high": 102.5,
            "low": 101.5,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0


class TestPositionSizing:
    """Tests for PositionSizing plugin."""

    def test_init_default(self):
        """Test PositionSizing initialization with defaults."""
        plugin = PositionSizing()
        assert plugin.risk_per_trade_pct == 0.02
        assert plugin.max_position_pct == 0.25
        assert plugin.sizing_method == "risk_based"
        assert plugin.priority == 5

    def test_init_custom(self):
        """Test PositionSizing initialization with custom params."""
        plugin = PositionSizing(
            params={
                "risk_per_trade_pct": 0.01,
                "max_position_pct": 0.5,
                "sizing_method": "fixed_percentage",
            }
        )
        assert plugin.risk_per_trade_pct == 0.01
        assert plugin.max_position_pct == 0.5
        assert plugin.sizing_method == "fixed_percentage"

    def test_validate_params_invalid_risk(self):
        """Test validation rejects invalid risk percentage."""
        with pytest.raises(ValueError, match="risk_per_trade_pct must be in"):
            PositionSizing(params={"risk_per_trade_pct": 1.5})

    def test_validate_params_invalid_max_position(self):
        """Test validation rejects invalid max position percentage."""
        with pytest.raises(ValueError, match="max_position_pct must be in"):
            PositionSizing(params={"max_position_pct": 1.5})

    def test_validate_params_invalid_method(self):
        """Test validation rejects invalid sizing method."""
        with pytest.raises(ValueError, match="sizing_method must be"):
            PositionSizing(params={"sizing_method": "invalid"})

    def test_execute_no_position(self):
        """Test execute returns empty when no position."""
        plugin = PositionSizing()
        state = PositionState()
        state.state = PositionStateType.NO_POSITION
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

