"""VolumeSlippageFill: Fill model with volume-based slippage."""

import logging
from typing import Any, Dict, Optional

import pandas as pd

from simulator.fills.base import FillEvent, FillModelPlugin, OrderIntent

logger = logging.getLogger(__name__)


class VolumeSlippageFill(FillModelPlugin):
    """Fill model with volume-based slippage.

    Slippage increases with order size relative to candle volume.
    Models market impact based on order size.
    
    Parameters:
    - base_slippage_pct: Base slippage percentage (e.g., 0.001 = 0.1%)
    - volume_impact_factor: Factor for volume impact (e.g., 0.1 = 10% of volume causes 1% additional slippage)
    - execution_price: "close" (default) or "open" or "vwap"
    """

    def __init__(
        self,
        name: str = "VolumeSlippageFill",
        version: str = "1.0.0",
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize VolumeSlippageFill.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters
        """
        super().__init__(name, version, params)
        
        self.base_slippage_pct = self.params.get("base_slippage_pct", 0.001)  # 0.1%
        self.volume_impact_factor = self.params.get("volume_impact_factor", 0.1)
        self.execution_price = self.params.get("execution_price", "close")
        
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.base_slippage_pct < 0:
            raise ValueError(f"base_slippage_pct must be non-negative, got {self.base_slippage_pct}")
        
        if self.volume_impact_factor < 0:
            raise ValueError(
                f"volume_impact_factor must be non-negative, got {self.volume_impact_factor}"
            )
        
        if self.execution_price not in ["close", "open", "vwap"]:
            raise ValueError(
                f"execution_price must be 'close', 'open', or 'vwap', got {self.execution_price}"
            )

    def fill(
        self,
        order_intent: OrderIntent,
        candle: pd.Series,
    ) -> FillEvent:
        """Generate fill event with volume-based slippage.

        Args:
            order_intent: Order intent to fill
            candle: Current candle data (OHLCV)

        Returns:
            FillEvent with execution price including volume-based slippage
        """
        # Get base execution price
        if self.execution_price == "close":
            base_price = candle["close"]
        elif self.execution_price == "open":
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

        # Get candle volume
        volume = candle.get("volume", 0)
        if volume <= 0:
            logger.warning("Candle has zero volume, using base slippage only")
            volume_impact = 0
        else:
            # Calculate volume impact: order size relative to candle volume
            # Order value = quantity * base_price
            order_value = order_intent.quantity * base_price
            volume_value = volume * base_price
            order_volume_pct = order_value / volume_value if volume_value > 0 else 0
            volume_impact = order_volume_pct * self.volume_impact_factor

        # Total slippage = base + volume impact
        total_slippage = self.base_slippage_pct + volume_impact

        # Apply slippage (unfavorable)
        if order_intent.side.upper() == "BUY":
            fill_price = base_price * (1 + total_slippage)
        else:  # SELL
            fill_price = base_price * (1 - total_slippage)

        logger.debug(
            f"Fill: {order_intent.side} {order_intent.quantity} @ {fill_price:.6f} "
            f"(base: {base_price:.6f}, slippage: {total_slippage*100:.3f}%, "
            f"volume impact: {volume_impact*100:.3f}%)"
        )

        return FillEvent(
            side=order_intent.side,
            quantity=order_intent.quantity,
            fill_price=fill_price,
            timestamp=order_intent.timestamp,
            order_intent=order_intent,
            params={
                "fill_model": "VolumeSlippageFill",
                "base_slippage_pct": self.base_slippage_pct,
                "volume_impact": volume_impact,
                "total_slippage_pct": total_slippage,
                "execution_price": self.execution_price,
            },
        )


# Register plugin
from simulator.fills.base import FillModelPluginRegistry

FillModelPluginRegistry.register("VolumeSlippageFill", VolumeSlippageFill)

