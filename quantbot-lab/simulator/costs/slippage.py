"""Market impact slippage model."""

import logging
from typing import Dict

import pandas as pd

logger = logging.getLogger(__name__)


class MarketImpactModel:
    """Market impact slippage calculator.
    
    Models price impact based on order size relative to market liquidity.
    Uses square root model: impact ~ sqrt(order_size / volume)
    """

    def __init__(
        self,
        impact_coefficient: float = 0.1,
        min_slippage_pct: float = 0.0001,  # 0.01% minimum
        max_slippage_pct: float = 0.05,  # 5% maximum
    ):
        """Initialize MarketImpactModel.

        Args:
            impact_coefficient: Coefficient for impact calculation
            min_slippage_pct: Minimum slippage percentage
            max_slippage_pct: Maximum slippage percentage (cap)
        """
        self.impact_coefficient = impact_coefficient
        self.min_slippage_pct = min_slippage_pct
        self.max_slippage_pct = max_slippage_pct

    def calculate_slippage(
        self,
        order_size: float,
        candle_volume: float,
        base_price: float,
    ) -> Dict[str, float]:
        """Calculate market impact slippage.

        Args:
            order_size: Order size in quote currency (USD value)
            candle_volume: Candle volume in base currency (token units)
            base_price: Current price

        Returns:
            Dictionary with slippage_pct and slippage_amount
        """
        if candle_volume <= 0:
            logger.warning("Zero candle volume, using minimum slippage")
            return {
                "slippage_pct": self.min_slippage_pct,
                "slippage_amount": base_price * self.min_slippage_pct,
            }

        # Calculate order size as percentage of volume
        volume_value = candle_volume * base_price
        order_pct = order_size / volume_value if volume_value > 0 else 0

        # Square root model: impact ~ sqrt(order_pct)
        import math
        impact = self.impact_coefficient * math.sqrt(order_pct)

        # Apply bounds
        slippage_pct = max(self.min_slippage_pct, min(impact, self.max_slippage_pct))
        slippage_amount = base_price * slippage_pct

        return {
            "slippage_pct": slippage_pct,
            "slippage_amount": slippage_amount,
            "order_pct": order_pct,
        }

    def apply_slippage(
        self,
        base_price: float,
        side: str,
        order_size: float,
        candle_volume: float,
    ) -> float:
        """Apply slippage to get execution price.

        Args:
            base_price: Base price before slippage
            side: "buy" or "sell"
            order_size: Order size in quote currency
            candle_volume: Candle volume in base currency

        Returns:
            Execution price after slippage
        """
        slippage = self.calculate_slippage(order_size, candle_volume, base_price)
        slippage_pct = slippage["slippage_pct"]

        # Apply slippage (unfavorable)
        if side == "buy":
            return base_price * (1 + slippage_pct)
        else:  # sell
            return base_price * (1 - slippage_pct)

