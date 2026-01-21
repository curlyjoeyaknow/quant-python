"""Tests for simulator costs modules."""

import pytest

from simulator.costs.fees import TradingFees
from simulator.costs.slippage import MarketImpactModel


class TestTradingFees:
    """Tests for TradingFees class."""

    def test_init_default(self):
        """Test TradingFees initialization with defaults."""
        fees = TradingFees()
        assert fees.maker_fee_pct == 0.0002
        assert fees.taker_fee_pct == 0.0005

    def test_init_custom(self):
        """Test TradingFees initialization with custom fees."""
        fees = TradingFees(maker_fee_pct=0.001, taker_fee_pct=0.002)
        assert fees.maker_fee_pct == 0.001
        assert fees.taker_fee_pct == 0.002

    def test_calculate_fee_maker(self):
        """Test calculating maker fee."""
        fees = TradingFees(maker_fee_pct=0.0002, taker_fee_pct=0.0005)
        fee = fees.calculate_fee(1000.0, is_maker=True)
        assert fee == 1000.0 * 0.0002

    def test_calculate_fee_taker(self):
        """Test calculating taker fee."""
        fees = TradingFees(maker_fee_pct=0.0002, taker_fee_pct=0.0005)
        fee = fees.calculate_fee(1000.0, is_maker=False)
        assert fee == 1000.0 * 0.0005

    def test_calculate_entry_fee(self):
        """Test calculating entry fee."""
        fees = TradingFees()
        entry_fee = fees.calculate_entry_fee(1000.0, is_maker=True)
        assert entry_fee == fees.calculate_fee(1000.0, is_maker=True)

    def test_calculate_exit_fee(self):
        """Test calculating exit fee."""
        fees = TradingFees()
        exit_fee = fees.calculate_exit_fee(1000.0, is_maker=False)
        assert exit_fee == fees.calculate_fee(1000.0, is_maker=False)

    def test_calculate_round_trip_fee(self):
        """Test calculating round-trip fee."""
        fees = TradingFees(maker_fee_pct=0.0002, taker_fee_pct=0.0005)
        round_trip = fees.calculate_round_trip_fee(
            1000.0, entry_is_maker=True, exit_is_maker=False
        )
        expected = fees.calculate_entry_fee(1000.0, is_maker=True) + fees.calculate_exit_fee(
            1000.0, is_maker=False
        )
        assert round_trip == expected

    def test_adjust_pnl_for_fees(self):
        """Test adjusting P&L for fees."""
        fees = TradingFees(maker_fee_pct=0.0002, taker_fee_pct=0.0005)
        result = fees.adjust_pnl_for_fees(
            gross_pnl=100.0,
            entry_value=1000.0,
            exit_value=1100.0,
            entry_is_maker=True,
            exit_is_maker=False,
        )

        assert "gross_pnl" in result
        assert "entry_fee" in result
        assert "exit_fee" in result
        assert "total_fees" in result
        assert "net_pnl" in result

        assert result["gross_pnl"] == 100.0
        assert result["entry_fee"] == fees.calculate_entry_fee(1000.0, is_maker=True)
        assert result["exit_fee"] == fees.calculate_exit_fee(1100.0, is_maker=False)
        assert result["total_fees"] == result["entry_fee"] + result["exit_fee"]
        assert result["net_pnl"] == 100.0 - result["total_fees"]


class TestMarketImpactModel:
    """Tests for MarketImpactModel class."""

    def test_init_default(self):
        """Test MarketImpactModel initialization with defaults."""
        model = MarketImpactModel()
        assert model.impact_coefficient == 0.1
        assert model.min_slippage_pct == 0.0001
        assert model.max_slippage_pct == 0.05

    def test_init_custom(self):
        """Test MarketImpactModel initialization with custom parameters."""
        model = MarketImpactModel(
            impact_coefficient=0.2, min_slippage_pct=0.0002, max_slippage_pct=0.1
        )
        assert model.impact_coefficient == 0.2
        assert model.min_slippage_pct == 0.0002
        assert model.max_slippage_pct == 0.1

    def test_calculate_slippage(self):
        """Test calculating slippage."""
        model = MarketImpactModel(impact_coefficient=0.1)
        result = model.calculate_slippage(
            order_size=1000.0, candle_volume=10000.0, base_price=100.0
        )

        assert "slippage_pct" in result
        assert "slippage_amount" in result
        assert "order_pct" in result
        assert result["slippage_pct"] >= model.min_slippage_pct
        assert result["slippage_pct"] <= model.max_slippage_pct

    def test_calculate_slippage_zero_volume(self):
        """Test calculating slippage with zero volume."""
        model = MarketImpactModel()
        result = model.calculate_slippage(order_size=1000.0, candle_volume=0.0, base_price=100.0)

        assert result["slippage_pct"] == model.min_slippage_pct
        assert result["slippage_amount"] == 100.0 * model.min_slippage_pct

    def test_calculate_slippage_large_order(self):
        """Test calculating slippage for large order."""
        model = MarketImpactModel(impact_coefficient=0.1, max_slippage_pct=0.05)
        # Large order relative to volume
        result = model.calculate_slippage(
            order_size=10000.0, candle_volume=1000.0, base_price=100.0
        )

        # Should be capped at max_slippage_pct
        assert result["slippage_pct"] <= model.max_slippage_pct

    def test_apply_slippage_buy(self):
        """Test applying slippage for buy order."""
        model = MarketImpactModel(impact_coefficient=0.1)
        base_price = 100.0

        execution_price = model.apply_slippage(
            base_price=base_price, side="buy", order_size=1000.0, candle_volume=10000.0
        )

        # Buy orders should have higher execution price (unfavorable)
        assert execution_price >= base_price

    def test_apply_slippage_sell(self):
        """Test applying slippage for sell order."""
        model = MarketImpactModel(impact_coefficient=0.1)
        base_price = 100.0

        execution_price = model.apply_slippage(
            base_price=base_price, side="sell", order_size=1000.0, candle_volume=10000.0
        )

        # Sell orders should have lower execution price (unfavorable)
        assert execution_price <= base_price

    def test_apply_slippage_small_order(self):
        """Test applying slippage for small order."""
        model = MarketImpactModel(impact_coefficient=0.1)
        base_price = 100.0

        # Very small order relative to volume
        execution_price = model.apply_slippage(
            base_price=base_price, side="buy", order_size=10.0, candle_volume=100000.0
        )

        # Should have minimal slippage
        assert abs(execution_price - base_price) / base_price < 0.01

