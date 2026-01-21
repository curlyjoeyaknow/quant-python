"""ClosePriceFill plugin - default fill model.

Executes market orders at candle close price with no slippage.
"""

from typing import Any, Dict

import pandas as pd

from simulator.fills.base import FillEvent, FillModelPlugin, OrderIntent


class ClosePriceFill(FillModelPlugin):
    """Default fill model: market orders execute at candle close price.

    Features:
    - No slippage
    - No partial fills
    - Deterministic execution
    - Market orders only (in v1)
    """

    def __init__(
        self, name: str = "ClosePriceFill", version: str = "1.0.0", params: Dict[str, Any] = None
    ):
        """Initialize ClosePriceFill plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters (none required for v1)
        """
        super().__init__(name, version, params)
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate parameters."""
        # No parameters required for v1
        pass

    def fill(self, order_intent: OrderIntent, candle: pd.Series) -> FillEvent:
        """Fill order at candle close price.

        Args:
            order_intent: Order intent to fill
            candle: Current candle (OHLC)

        Returns:
            FillEvent with close price as fill price

        Raises:
            ValueError: If order type is not MARKET
        """
        if order_intent.order_type != "MARKET":
            raise ValueError(
                f"ClosePriceFill only supports MARKET orders, got {order_intent.order_type}"
            )

        # Get close price from candle
        if "close" not in candle.index:
            raise ValueError("Candle must have 'close' price")

        close_price = candle["close"]

        # Create fill event at close price
        fill_event = FillEvent(
            side=order_intent.side,
            quantity=order_intent.quantity,
            fill_price=close_price,
            timestamp=order_intent.timestamp,
            order_intent=order_intent,
            params={"fill_model": "ClosePriceFill", "slippage": 0.0},
        )

        return fill_event

