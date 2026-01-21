"""Tests for fill model plugins."""

import pandas as pd
import pytest

from simulator.fills.base import FillModelPlugin, OrderIntent
from simulator.fills.plugins.close_price_fill import ClosePriceFill


class TestClosePriceFill:
    """Tests for ClosePriceFill plugin."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = ClosePriceFill()
        assert plugin.name == "ClosePriceFill"
        assert plugin.version == "1.0.0"

    def test_fill_market_order(self):
        """Test filling market order at close price."""
        plugin = ClosePriceFill()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        order_intent = OrderIntent(
            side="BUY", quantity=100.0, timestamp=timestamp, order_type="MARKET"
        )

        candle = pd.Series(
            {"open": 49.0, "high": 51.0, "low": 48.0, "close": 50.0},
            name=timestamp,
        )

        fill_event = plugin.fill(order_intent, candle)

        assert fill_event.side == "BUY"
        assert fill_event.quantity == 100.0
        assert fill_event.fill_price == 50.0
        assert fill_event.timestamp == timestamp

    def test_rejects_non_market_orders(self):
        """Test rejection of non-market orders."""
        plugin = ClosePriceFill()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        order_intent = OrderIntent(
            side="BUY",
            quantity=100.0,
            timestamp=timestamp,
            order_type="LIMIT",
            limit_price=49.0,
        )

        candle = pd.Series({"close": 50.0}, name=timestamp)

        with pytest.raises(ValueError, match="only supports MARKET orders"):
            plugin.fill(order_intent, candle)

    def test_requires_close_price(self):
        """Test that close price is required."""
        plugin = ClosePriceFill()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        order_intent = OrderIntent(
            side="BUY", quantity=100.0, timestamp=timestamp, order_type="MARKET"
        )

        candle = pd.Series({"open": 49.0, "high": 51.0}, name=timestamp)

        with pytest.raises(ValueError, match="must have 'close' price"):
            plugin.fill(order_intent, candle)

    def test_fill_metadata(self):
        """Test fill event metadata."""
        plugin = ClosePriceFill()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        order_intent = OrderIntent(
            side="SELL", quantity=50.0, timestamp=timestamp, order_type="MARKET"
        )

        candle = pd.Series({"close": 55.0}, name=timestamp)

        fill_event = plugin.fill(order_intent, candle)

        assert fill_event.params["fill_model"] == "ClosePriceFill"
        assert fill_event.params["slippage"] == 0.0

