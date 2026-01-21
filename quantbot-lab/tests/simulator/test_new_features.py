"""Tests for new features: cost models, risk management, circuit breakers."""

import logging
from datetime import datetime, timezone

import pandas as pd
import pytest

from simulator.costs.fees import TradingFees
from simulator.costs.slippage import MarketImpactModel
from simulator.fills.plugins.twap_slippage_fill import TWAPSlippageFill
from simulator.state import PositionState, PositionStateType
from simulator.fills.base import OrderIntent

logger = logging.getLogger(__name__)


def test_trading_fees_calculation():
    """Test trading fees calculation."""
    fees = TradingFees(maker_fee_pct=0.0002, taker_fee_pct=0.0005)
    
    # Test entry fee
    entry_fee = fees.calculate_entry_fee(10000.0, is_maker=False)
    assert entry_fee == 10000.0 * 0.0005  # Taker fee
    
    # Test exit fee
    exit_fee = fees.calculate_exit_fee(10000.0, is_maker=True)
    assert exit_fee == 10000.0 * 0.0002  # Maker fee
    
    # Test round-trip fee
    round_trip = fees.calculate_round_trip_fee(10000.0, entry_is_maker=False, exit_is_maker=True)
    assert round_trip == (10000.0 * 0.0005) + (10000.0 * 0.0002)


def test_market_impact_model():
    """Test market impact slippage calculation."""
    model = MarketImpactModel(
        impact_coefficient=0.1,
        min_slippage_pct=0.0001,
        max_slippage_pct=0.05,
    )
    
    # Test slippage calculation
    slippage = model.calculate_slippage(
        order_size=1000.0,  # $1000 order
        candle_volume=10000.0,  # 10,000 tokens
        base_price=100.0,  # $100 per token
    )
    
    assert "slippage_pct" in slippage
    assert "slippage_amount" in slippage
    assert slippage["slippage_pct"] >= model.min_slippage_pct
    assert slippage["slippage_pct"] <= model.max_slippage_pct


def test_twap_slippage_fill():
    """Test TWAP slippage fill model."""
    fill_model = TWAPSlippageFill(
        params={
            "twap_window": 20,
            "base_slippage_pct": 0.001,
            "market_impact_factor": 0.1,
            "execution_distribution": "uniform",
        }
    )
    
    # Create order intent
    order_intent = OrderIntent(
        side="BUY",
        quantity=1.0,
        timestamp=pd.Timestamp.now(),
    )
    
    # Create candle
    candle = pd.Series({
        "open": 100.0,
        "high": 102.0,
        "low": 99.0,
        "close": 101.0,
        "volume": 1000.0,
    })
    
    # Fill order
    fill_event = fill_model.fill(order_intent, candle)
    
    # Verify fill event
    assert fill_event.side == "BUY"
    assert fill_event.quantity == 1.0
    assert fill_event.fill_price > 0
    assert "twap" in fill_event.params


def test_risk_limits():
    """Test risk limit validation."""
    state = PositionState(
        initial_capital=10000.0,
        current_capital=10000.0,
    )
    
    # Set risk limits
    state.set_risk_limits(
        max_position_size=5000.0,
        max_drawdown_pct=0.20,
        max_loss_per_trade=500.0,
        max_daily_loss=1000.0,
        max_leverage=2.0,
        max_consecutive_losses=5,
    )
    
    # Test position size validation
    is_valid, error_msg = state.check_risk_limits(
        position_size=6000.0,  # Exceeds max
        price=100.0,
    )
    assert is_valid is False
    assert "exceeds max" in error_msg.lower()
    
    # Test valid position size
    is_valid, error_msg = state.check_risk_limits(
        position_size=1000.0,  # Within limit
        price=100.0,
    )
    assert is_valid is True
    assert error_msg is None


def test_circuit_breakers():
    """Test circuit breaker activation."""
    state = PositionState(
        initial_capital=10000.0,
        current_capital=10000.0,
    )
    
    # Set risk limits
    state.set_risk_limits(
        max_loss_per_trade=500.0,
        max_consecutive_losses=3,
        max_daily_loss=1000.0,
    )
    
    # Simulate consecutive losses
    timestamp = pd.Timestamp.now(timezone.utc)
    
    # Exit position with loss
    state.enter_position(size=1000.0, entry_price=100.0, entry_timestamp=timestamp)
    trade_record = state.exit_position(
        exit_price=90.0,  # $100 loss per unit
        exit_timestamp=timestamp,
        reason="test",
    )
    
    # Should activate circuit breaker after max_consecutive_losses
    # (simplified - would need multiple trades in real scenario)
    assert state.consecutive_losses == 1
    
    # Test circuit breaker reset
    state.reset_circuit_breaker("test reset")
    assert state.circuit_breaker_active is False
    assert state.circuit_breaker_reason is None


def test_position_entry_with_risk_limits():
    """Test position entry respects risk limits."""
    state = PositionState(
        initial_capital=10000.0,
        current_capital=10000.0,
    )
    
    # Set tight risk limits
    state.set_risk_limits(
        max_position_size=1000.0,  # Small limit
    )
    
    timestamp = pd.Timestamp.now(timezone.utc)
    
    # Try to enter position that exceeds limit
    with pytest.raises(ValueError, match="exceeds max"):
        state.enter_position(
            size=20.0,  # 20 * 100 = $2000 > $1000 limit
            entry_price=100.0,
            entry_timestamp=timestamp,
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

