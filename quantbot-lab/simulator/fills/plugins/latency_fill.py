"""LatencyFill: Fill model with execution latency."""

import logging
from typing import Any, Dict, Optional

import pandas as pd

from simulator.fills.base import FillEvent, FillModelPlugin, OrderIntent

logger = logging.getLogger(__name__)


class LatencyFill(FillModelPlugin):
    """Fill model with execution latency.

    Simulates execution delay by using next candle's price instead of current.
    Models the reality that orders take time to execute.
    
    Note: Latency simulation requires access to future candles, which is not
    available in the standard fill model interface. This implementation
    simulates latency by using the current candle's open price (assuming
    order is executed at next candle open).
    
    Parameters:
    - latency_candles: Number of candles to delay (e.g., 1 = next candle)
    - execution_price: "open" (default for next candle) or "close" or "vwap"
    - slippage_pct: Additional slippage percentage (default: 0)
    """

    def __init__(
        self,
        name: str = "LatencyFill",
        version: str = "1.0.0",
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize LatencyFill.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters
        """
        super().__init__(name, version, params)
        
        self.latency_candles = self.params.get("latency_candles", 1)
        self.execution_price = self.params.get("execution_price", "open")
        self.slippage_pct = self.params.get("slippage_pct", 0.0)
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.latency_candles < 0:
            raise ValueError(f"latency_candles must be non-negative, got {self.latency_candles}")
        
        if self.execution_price not in ["close", "open", "vwap"]:
            raise ValueError(
                f"execution_price must be 'close', 'open', or 'vwap', got {self.execution_price}"
            )
        
        if self.slippage_pct < 0:
            raise ValueError(f"slippage_pct must be non-negative, got {self.slippage_pct}")

    def fill(
        self,
        order_intent: OrderIntent,
        candle: pd.Series,
    ) -> FillEvent:
        """Generate fill event with latency simulation.

        Args:
            order_intent: Order intent to fill
            candle: Current candle data (OHLC)

        Returns:
            FillEvent with execution price from delayed candle
        """
        # For latency simulation, we simulate delay by using open price
        # (assuming order executes at next candle open)
        # In a full implementation, the simulator would need to pass future candles
        
        # Get execution price based on latency simulation
        if self.execution_price == "close":
            base_price = candle["close"]
        elif self.execution_price == "open":
            # Simulate latency: use open price (would be next candle in real scenario)
            base_price = candle.get("open", candle["close"])
        elif self.execution_price == "vwap":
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
            fill_price = base_price * (1 + self.slippage_pct)
        else:  # SELL
            fill_price = base_price * (1 - self.slippage_pct)

        logger.debug(
            f"Latency Fill: {order_intent.side} {order_intent.quantity} @ {fill_price:.6f} "
            f"(latency: {self.latency_candles} candles, price: {self.execution_price})"
        )

        return FillEvent(
            side=order_intent.side,
            quantity=order_intent.quantity,
            fill_price=fill_price,
            timestamp=order_intent.timestamp,
            order_intent=order_intent,
            params={
                "fill_model": "LatencyFill",
                "latency_candles": self.latency_candles,
                "execution_price": self.execution_price,
                "slippage_pct": self.slippage_pct,
            },
        )


# Register plugin
from simulator.fills.base import FillModelPluginRegistry

FillModelPluginRegistry.register("LatencyFill", LatencyFill)

