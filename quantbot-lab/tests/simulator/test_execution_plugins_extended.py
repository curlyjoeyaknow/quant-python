"""Extended tests for execution policy plugins."""

from datetime import datetime, timezone

import pandas as pd
import pytest

from signals.base import Signal, SignalType
from simulator.execution.plugins.fixed_stop import FixedStop
from simulator.state import PositionState, PositionStateType


class TestFixedStop:
    """Tests for FixedStop execution plugin."""

    def test_init_default(self):
        """Test FixedStop initialization with defaults."""
        plugin = FixedStop()
        assert plugin.stop_loss_pct == 0.05
        assert plugin.take_profit_pct == 0.10
        assert plugin.stop_type == "percentage"
        assert plugin.priority == 5

    def test_init_custom(self):
        """Test FixedStop initialization with custom params."""
        plugin = FixedStop(
            params={"stop_loss_pct": 0.03, "take_profit_pct": 0.15, "stop_type": "absolute"}
        )
        assert plugin.stop_loss_pct == 0.03
        assert plugin.take_profit_pct == 0.15
        assert plugin.stop_type == "absolute"

    def test_validate_params_negative_stop_loss(self):
        """Test validation rejects negative stop loss."""
        with pytest.raises(ValueError, match="stop_loss_pct must be positive"):
            FixedStop(params={"stop_loss_pct": -0.05})

    def test_validate_params_negative_take_profit(self):
        """Test validation rejects negative take profit."""
        with pytest.raises(ValueError, match="take_profit_pct must be positive"):
            FixedStop(params={"take_profit_pct": -0.10})

    def test_validate_params_invalid_stop_type(self):
        """Test validation rejects invalid stop type."""
        with pytest.raises(ValueError, match="stop_type must be"):
            FixedStop(params={"stop_type": "invalid"})

    def test_execute_no_position(self):
        """Test execute returns empty when no position."""
        plugin = FixedStop()
        state = PositionState()
        state.state = PositionStateType.NO_POSITION
        candle = pd.Series({
            "timestamp": datetime.now(timezone.utc),
            "close": 100.0,
            "high": 101.0,
            "low": 99.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

    def test_execute_stop_loss_hit_long(self):
        """Test stop loss hit for long position."""
        from simulator.execution.base import TradeEventType

        plugin = FixedStop(params={"stop_loss_pct": 0.05, "take_profit_pct": 0.10})
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0

        # Candle with low below stop loss
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 94.0,  # Below stop loss (95.0)
            "high": 96.0,
            "low": 94.0,
            "mint": "token123",
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 1
        assert events[0].event_type == TradeEventType.FILL
        assert events[0].quantity is not None

    def test_execute_take_profit_hit_long(self):
        """Test take profit hit for long position."""
        from simulator.execution.base import TradeEventType

        plugin = FixedStop(params={"stop_loss_pct": 0.05, "take_profit_pct": 0.10})
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0

        # Candle with high above take profit
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 111.0,  # Above take profit (110.0)
            "high": 111.0,
            "low": 105.0,
            "mint": "token123",
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 1
        assert events[0].event_type == TradeEventType.FILL
        assert events[0].quantity is not None

    def test_execute_no_stop_hit(self):
        """Test no events when stop/target not hit."""
        plugin = FixedStop(params={"stop_loss_pct": 0.05, "take_profit_pct": 0.10})
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0

        # Candle within stop/target range
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 102.0,  # Between stop (95.0) and target (110.0)
            "high": 105.0,
            "low": 98.0,
            "mint": "token123",
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

    def test_execute_missing_entry_price(self):
        """Test execute handles missing entry price."""
        plugin = FixedStop()
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 0.0  # Invalid
        state.size = 1.0

        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "high": 101.0,
            "low": 99.0,
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

    def test_execute_missing_candle_data(self):
        """Test execute handles missing candle data."""
        plugin = FixedStop()
        state = PositionState()
        state.state = PositionStateType.LONG
        state.entry_price = 100.0
        state.size = 1.0

        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            # Missing price data
        })

        events = plugin.execute(state, candle, [])
        assert len(events) == 0

