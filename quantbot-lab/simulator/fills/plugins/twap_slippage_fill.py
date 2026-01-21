"""TWAP Slippage Fill: Fill model with time-weighted average price slippage.

This fill model calculates execution price based on TWAP (Time-Weighted Average Price)
with slippage that increases with order size relative to market liquidity over time.
"""

import logging
import math
from typing import Any, Dict, Optional

import pandas as pd

from simulator.fills.base import FillEvent, FillModelPlugin, OrderIntent

logger = logging.getLogger(__name__)


class TWAPSlippageFill(FillModelPlugin):
    """Fill model with TWAP-based slippage.
    
    Calculates execution price using Time-Weighted Average Price (TWAP)
    with slippage that accounts for:
    - Order size relative to time-weighted volume
    - Market impact over execution period
    - Execution price distribution (open/high/low/close)
    
    Parameters:
    - twap_window: Number of candles to use for TWAP calculation (default: 20)
    - base_slippage_pct: Base slippage percentage (default: 0.001 = 0.1%)
    - market_impact_factor: Factor for market impact (default: 0.1)
    - execution_distribution: How to distribute execution ("uniform", "start", "end", "middle")
    """
    
    def __init__(
        self,
        name: str = "TWAPSlippageFill",
        version: str = "1.0.0",
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize TWAPSlippageFill.
        
        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters
        """
        super().__init__(name, version, params)
        
        self.twap_window = self.params.get("twap_window", 20)
        self.base_slippage_pct = self.params.get("base_slippage_pct", 0.001)  # 0.1%
        self.market_impact_factor = self.params.get("market_impact_factor", 0.1)
        self.execution_distribution = self.params.get("execution_distribution", "uniform")
        
        self._validate_params()
    
    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.twap_window < 1:
            raise ValueError(f"twap_window must be >= 1, got {self.twap_window}")
        
        if self.base_slippage_pct < 0:
            raise ValueError(f"base_slippage_pct must be non-negative, got {self.base_slippage_pct}")
        
        if self.market_impact_factor < 0:
            raise ValueError(
                f"market_impact_factor must be non-negative, got {self.market_impact_factor}"
            )
        
        if self.execution_distribution not in ["uniform", "start", "end", "middle"]:
            raise ValueError(
                f"execution_distribution must be 'uniform', 'start', 'end', or 'middle', "
                f"got {self.execution_distribution}"
            )
    
    def _calculate_twap(self, candle: pd.Series, historical_candles: Optional[pd.DataFrame] = None) -> float:
        """Calculate Time-Weighted Average Price.
        
        Args:
            candle: Current candle
            historical_candles: Optional historical candles for TWAP calculation
        
        Returns:
            TWAP price
        """
        # For single candle, use typical price
        typical_price = (
            candle.get("high", candle["close"])
            + candle.get("low", candle["close"])
            + candle["close"]
        ) / 3
        
        # If we have historical candles, calculate rolling TWAP
        # This is simplified - in production would use actual historical window
        if historical_candles is not None and len(historical_candles) >= self.twap_window:
            # Calculate TWAP over window
            typical_prices = []
            for _, hist_candle in historical_candles.tail(self.twap_window).iterrows():
                hist_typical = (
                    hist_candle.get("high", hist_candle["close"])
                    + hist_candle.get("low", hist_candle["close"])
                    + hist_candle["close"]
                ) / 3
                typical_prices.append(hist_typical)
            
            if typical_prices:
                twap = sum(typical_prices) / len(typical_prices)
                return twap
        
        return typical_price
    
    def _calculate_execution_price(
        self,
        twap: float,
        candle: pd.Series,
        order_intent: OrderIntent,
    ) -> float:
        """Calculate execution price based on TWAP and order characteristics.
        
        Args:
            twap: TWAP price
            candle: Current candle
            order_intent: Order intent
        
        Returns:
            Execution price
        """
        # Start with TWAP as base price
        base_price = twap
        
        # Calculate order value
        order_value = order_intent.quantity * base_price
        
        # Calculate time-weighted volume (simplified)
        volume = candle.get("volume", 0)
        if volume <= 0:
            volume = 1.0  # Avoid division by zero
        
        volume_value = volume * base_price
        
        # Calculate order size as percentage of volume
        order_volume_pct = order_value / volume_value if volume_value > 0 else 0
        
        # Market impact: square root model
        market_impact = self.market_impact_factor * math.sqrt(order_volume_pct)
        
        # Total slippage = base + market impact
        total_slippage = self.base_slippage_pct + market_impact
        
        # Apply execution distribution
        # This models where in the candle the order executes
        if self.execution_distribution == "start":
            # Execute at open (less slippage)
            price_mix = candle.get("open", base_price) * 0.7 + base_price * 0.3
        elif self.execution_distribution == "end":
            # Execute at close (more slippage)
            price_mix = candle.get("close", base_price) * 0.7 + base_price * 0.3
        elif self.execution_distribution == "middle":
            # Execute at midpoint
            high = candle.get("high", base_price)
            low = candle.get("low", base_price)
            price_mix = (high + low) / 2
        else:  # uniform
            # Weighted average across candle
            price_mix = base_price
        
        # Apply slippage (unfavorable)
        if order_intent.side.upper() == "BUY":
            # Buying: price increases (unfavorable)
            execution_price = price_mix * (1 + total_slippage)
        else:  # SELL
            # Selling: price decreases (unfavorable)
            execution_price = price_mix * (1 - total_slippage)
        
        return execution_price
    
    def fill(
        self,
        order_intent: OrderIntent,
        candle: pd.Series,
    ) -> FillEvent:
        """Generate fill event with TWAP-based slippage.
        
        Args:
            order_intent: Order intent to fill
            candle: Current candle data (OHLCV)
        
        Returns:
            FillEvent with execution price based on TWAP and slippage
        """
        # Calculate TWAP (simplified - would use historical candles in production)
        twap = self._calculate_twap(candle)
        
        if twap is None or twap <= 0:
            raise ValueError(f"Invalid TWAP: {twap}")
        
        # Calculate execution price
        fill_price = self._calculate_execution_price(twap, candle, order_intent)
        
        logger.debug(
            f"TWAP Fill: {order_intent.side} {order_intent.quantity} @ {fill_price:.6f} "
            f"(TWAP: {twap:.6f}, window: {self.twap_window})"
        )
        
        return FillEvent(
            side=order_intent.side,
            quantity=order_intent.quantity,
            fill_price=fill_price,
            timestamp=order_intent.timestamp,
            order_intent=order_intent,
            params={
                "fill_model": "TWAPSlippageFill",
                "twap": twap,
                "twap_window": self.twap_window,
                "base_slippage_pct": self.base_slippage_pct,
                "market_impact_factor": self.market_impact_factor,
                "execution_distribution": self.execution_distribution,
            },
        )


# Register plugin
from simulator.fills.base import FillModelPluginRegistry

FillModelPluginRegistry.register("TWAPSlippageFill", TWAPSlippageFill)

