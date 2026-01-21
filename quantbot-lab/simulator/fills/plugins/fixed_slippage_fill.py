"""FixedSlippageFill: Fill model with fixed slippage."""

import logging
from typing import Any, Dict, Optional

import pandas as pd

from simulator.fills.base import FillEvent, FillModelPlugin, OrderIntent

logger = logging.getLogger(__name__)


class FixedSlippageFill(FillModelPlugin):
    """Fill model with fixed slippage.

    Applies a fixed slippage percentage to all orders.
    Slippage is always unfavorable (increases buy price, decreases sell price).
    
    Parameters:
    - slippage_pct: Fixed slippage percentage (e.g., 0.001 = 0.1%)
    - execution_price: "close" (default) or "open" or "vwap"
    """

    def __init__(
        self,
        name: str = "FixedSlippageFill",
        version: str = "1.0.0",
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize FixedSlippageFill.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters
        """
        super().__init__(name, version, params)
        
        self.slippage_pct = self.params.get("slippage_pct", 0.001)  # Default 0.1%
        self.execution_price = self.params.get("execution_price", "close")
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.slippage_pct < 0:
            raise ValueError(f"slippage_pct must be non-negative, got {self.slippage_pct}")
        
        if self.execution_price not in ["close", "open", "vwap"]:
            raise ValueError(
                f"execution_price must be 'close', 'open', or 'vwap', got {self.execution_price}"
            )

    def fill(
        self,
        order_intent: OrderIntent,
        candle: pd.Series,
    ) -> FillEvent:
        """Generate fill event with fixed slippage.

        Args:
            order_intent: Order intent to fill
            candle: Current candle data (OHLC)

        Returns:
            FillEvent with execution price including slippage
        """
        # Get base execution price
        if self.execution_price == "close":
            base_price = candle["close"]
        elif self.execution_price == "open":
            base_price = candle.get("open", candle["close"])
        elif self.execution_price == "vwap":
            # Simple VWAP approximation: (high + low + close) / 3
            base_price = (
                candle.get("high", candle["close"])
                + candle.get("low", candle["close"])
                + candle["close"]
            ) / 3
        else:
            base_price = candle["close"]

        if base_price is None or base_price <= 0:
            raise ValueError(f"Invalid base price: {base_price}")

        # Apply slippage (unfavorable)
        if order_intent.side.upper() == "BUY":
            # Buying: price increases (unfavorable)
            fill_price = base_price * (1 + self.slippage_pct)
        else:  # SELL
            # Selling: price decreases (unfavorable)
            fill_price = base_price * (1 - self.slippage_pct)

        logger.debug(
            f"Fill: {order_intent.side} {order_intent.quantity} @ {fill_price:.6f} "
            f"(base: {base_price:.6f}, slippage: {self.slippage_pct*100:.2f}%)"
        )

        return FillEvent(
            side=order_intent.side,
            quantity=order_intent.quantity,
            fill_price=fill_price,
            timestamp=order_intent.timestamp,
            order_intent=order_intent,
            params={
                "fill_model": "FixedSlippageFill",
                "slippage_pct": self.slippage_pct,
                "execution_price": self.execution_price,
            },
        )


# Register plugin
from simulator.fills.base import FillModelPluginRegistry

FillModelPluginRegistry.register("FixedSlippageFill", FixedSlippageFill)

