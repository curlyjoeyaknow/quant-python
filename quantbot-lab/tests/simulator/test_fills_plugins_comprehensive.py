"""Comprehensive tests for fill plugins."""

from datetime import datetime, timezone

import pandas as pd
import pytest

from simulator.fills.base import OrderIntent
from simulator.fills.plugins.latency_fill import LatencyFill
from simulator.fills.plugins.volume_slippage_fill import VolumeSlippageFill


class TestLatencyFill:
    """Tests for LatencyFill plugin."""

    def test_init_default(self):
        """Test LatencyFill initialization with defaults."""
        fill_model = LatencyFill()
        assert fill_model.latency_candles == 1
        assert fill_model.execution_price == "open"
        assert fill_model.slippage_pct == 0.0

    def test_init_custom(self):
        """Test LatencyFill initialization with custom params."""
        fill_model = LatencyFill(
            params={"latency_candles": 2, "execution_price": "close", "slippage_pct": 0.001}
        )
        assert fill_model.latency_candles == 2
        assert fill_model.execution_price == "close"
        assert fill_model.slippage_pct == 0.001

    def test_validate_params_negative_latency(self):
        """Test validation rejects negative latency."""
        with pytest.raises(ValueError, match="latency_candles must be non-negative"):
            LatencyFill(params={"latency_candles": -1})

    def test_validate_params_invalid_execution_price(self):
        """Test validation rejects invalid execution price."""
        with pytest.raises(ValueError, match="execution_price must be"):
            LatencyFill(params={"execution_price": "invalid"})

    def test_validate_params_negative_slippage(self):
        """Test validation rejects negative slippage."""
        with pytest.raises(ValueError, match="slippage_pct must be non-negative"):
            LatencyFill(params={"slippage_pct": -0.001})

    def test_fill_with_latency(self):
        """Test fill using future candle with latency."""
        fill_model = LatencyFill(params={"latency_candles": 1, "execution_price": "open"})
        current_candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "open": 101.0,  # Simulates next candle open
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, current_candle)

        assert fill_event.side == "BUY"
        assert fill_event.quantity == 1.0
        assert fill_event.fill_price == 101.0  # Uses open price (simulating next candle)

    def test_fill_no_latency(self):
        """Test fill without latency uses current candle."""
        fill_model = LatencyFill(params={"latency_candles": 0, "execution_price": "close"})
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        assert fill_event.fill_price == 100.0

    def test_fill_with_slippage(self):
        """Test fill applies slippage correctly."""
        fill_model = LatencyFill(params={"slippage_pct": 0.001, "execution_price": "close"})
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        # Buy: price increases
        assert fill_event.fill_price == 100.0 * 1.001

    def test_fill_vwap_price(self):
        """Test fill using VWAP approximation."""
        fill_model = LatencyFill(params={"execution_price": "vwap"})
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "high": 101.0,
            "low": 99.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        vwap = (101.0 + 99.0 + 100.0) / 3
        assert fill_event.fill_price == vwap


class TestVolumeSlippageFill:
    """Tests for VolumeSlippageFill plugin."""

    def test_init_default(self):
        """Test VolumeSlippageFill initialization with defaults."""
        fill_model = VolumeSlippageFill()
        assert fill_model.base_slippage_pct == 0.001
        assert fill_model.volume_impact_factor == 0.1
        assert fill_model.execution_price == "close"

    def test_init_custom(self):
        """Test VolumeSlippageFill initialization with custom params."""
        fill_model = VolumeSlippageFill(
            params={
                "base_slippage_pct": 0.002,
                "volume_impact_factor": 0.2,
                "execution_price": "open",
            }
        )
        assert fill_model.base_slippage_pct == 0.002
        assert fill_model.volume_impact_factor == 0.2
        assert fill_model.execution_price == "open"

    def test_validate_params_negative_base_slippage(self):
        """Test validation rejects negative base slippage."""
        with pytest.raises(ValueError, match="base_slippage_pct must be non-negative"):
            VolumeSlippageFill(params={"base_slippage_pct": -0.001})

    def test_validate_params_negative_volume_impact(self):
        """Test validation rejects negative volume impact."""
        with pytest.raises(ValueError, match="volume_impact_factor must be non-negative"):
            VolumeSlippageFill(params={"volume_impact_factor": -0.1})

    def test_validate_params_invalid_execution_price(self):
        """Test validation rejects invalid execution price."""
        with pytest.raises(ValueError, match="execution_price must be"):
            VolumeSlippageFill(params={"execution_price": "invalid"})

    def test_fill_small_order(self):
        """Test fill for small order (minimal volume impact)."""
        fill_model = VolumeSlippageFill(
            params={"base_slippage_pct": 0.001, "volume_impact_factor": 0.1}
        )
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "volume": 10000.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=10.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        # Should have minimal slippage (base 0.1% = 0.1, plus small volume impact)
        # Expected: 100.0 * (1 + 0.001 + small_volume_impact) ≈ 100.11
        assert fill_event.fill_price > 100.0
        assert fill_event.fill_price < 100.2  # Allow small volume impact

    def test_fill_large_order(self):
        """Test fill for large order (significant volume impact)."""
        fill_model = VolumeSlippageFill(
            params={"base_slippage_pct": 0.001, "volume_impact_factor": 0.1}
        )
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "high": 101.0,
            "low": 99.0,
            "volume": 1000.0,  # Small volume
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=50000.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        # Should have significant slippage
        assert fill_event.fill_price > 100.0

    def test_fill_zero_volume(self):
        """Test fill handles zero volume gracefully."""
        fill_model = VolumeSlippageFill()
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "volume": 0.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        # Should use base slippage only
        assert fill_event.fill_price == 100.0 * 1.001

    def test_fill_sell_order(self):
        """Test fill for sell order (price decreases)."""
        fill_model = VolumeSlippageFill()
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "volume": 10000.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="SELL",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        # Sell: price decreases
        assert fill_event.fill_price < 100.0

    def test_fill_open_price(self):
        """Test fill using open price."""
        fill_model = VolumeSlippageFill(params={"execution_price": "open"})
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "open": 99.0,
            "volume": 10000.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        # Should be based on open price
        assert fill_event.fill_price > 99.0

    def test_fill_vwap_price(self):
        """Test fill using VWAP approximation."""
        fill_model = VolumeSlippageFill(params={"execution_price": "vwap"})
        candle = pd.Series({
            "timestamp": pd.Timestamp(datetime.now(timezone.utc)),
            "close": 100.0,
            "high": 101.0,
            "low": 99.0,
            "volume": 10000.0,
            "mint": "token123",
        })

        order_intent = OrderIntent(
            side="BUY",
            quantity=1.0,
            timestamp=pd.Timestamp(datetime.now(timezone.utc))
        )

        fill_event = fill_model.fill(order_intent, candle)
        vwap = (101.0 + 99.0 + 100.0) / 3
        # Should be based on VWAP with slippage
        assert fill_event.fill_price > vwap

